import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../core/models.dart';
import '../services/openai_service.dart';
import '../services/auth_service.dart';
import '../services/data_service.dart';
import 'document_preview_view.dart';
import 'session_setup_view.dart';

class RagChatMessage {
  final String role; // 'user' or 'ai'
  final String text;
  final List<RagReference> references;
  final List<String> relatedScenarioIds;
  final bool isError;

  RagChatMessage({
    required this.role,
    required this.text,
    this.references = const [],
    this.relatedScenarioIds = const [],
    this.isError = false,
  });
}

class RagChatViewModel extends ChangeNotifier {
  final OpenAIService _openAIService = OpenAIService();
  
  List<RagChatMessage> currentMessages = [];
  List<RagChatMessage> previousMessages = [];
  bool isLoading = false;

  bool get hasPreviousResult => previousMessages.isNotEmpty;

  /// 1. 신규 RAG 검색 시작
  Future<void> startNewSearch(String query, String baseUrl, String? token) async {
    if (query.trim().isEmpty) return;

    if (currentMessages.isNotEmpty) {
      previousMessages = List.from(currentMessages);
    }

    currentMessages = [RagChatMessage(role: 'user', text: query.trim())];
    isLoading = true;
    notifyListeners();

    try {
      final res = await _openAIService.searchAssistant(query, baseUrl, token);
      currentMessages.add(RagChatMessage(
        role: 'ai',
        text: res.answer,
        references: res.references,
        relatedScenarioIds: res.relatedScenarioIds,
      ));
      previousMessages = List.from(currentMessages);
    } catch (e) {
      currentMessages.add(RagChatMessage(role: 'ai', text: '검색 중 오류가 발생했습니다.', isError: true));
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }

  /// 2. 직전 검색 결과 화면 복원
  void restorePreviousSearch() {
    if (previousMessages.isNotEmpty) {
      currentMessages = List.from(previousMessages);
      notifyListeners();
    }
  }

  /// 3. 연이어 추가 질문하기
  Future<void> sendFollowUpQuery(String query, String baseUrl, String? token) async {
    if (query.trim().isEmpty) return;

    currentMessages.add(RagChatMessage(role: 'user', text: query.trim()));
    isLoading = true;
    notifyListeners();

    try {
      final res = await _openAIService.searchAssistant(query, baseUrl, token);
      currentMessages.add(RagChatMessage(
        role: 'ai',
        text: res.answer,
        references: res.references,
        relatedScenarioIds: res.relatedScenarioIds,
      ));
      previousMessages = List.from(currentMessages);
    } catch (e) {
      currentMessages.add(RagChatMessage(role: 'ai', text: '검색 중 오류가 발생했습니다.', isError: true));
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }
  
  void clear() {
    currentMessages.clear();
    previousMessages.clear();
    notifyListeners();
  }
}

final ragChatViewModelProvider = ChangeNotifierProvider((ref) => RagChatViewModel());

class RagChatBottomSheet extends ConsumerStatefulWidget {
  const RagChatBottomSheet({super.key});

  @override
  ConsumerState<RagChatBottomSheet> createState() => _RagChatBottomSheetState();
}

class _RagChatBottomSheetState extends ConsumerState<RagChatBottomSheet> {
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  @override
  void dispose() {
    _controller.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _submit() {
    final text = _controller.text.trim();
    if (text.isEmpty) return;
    
    _controller.clear();
    FocusScope.of(context).unfocus();
    
    final authService = ref.read(authServiceProvider);
    ref.read(ragChatViewModelProvider).sendFollowUpQuery(text, authService.baseUrl, authService.accessToken);
    
    _scrollToBottom();
  }

  void _scrollToBottom() {
    Future.delayed(const Duration(milliseconds: 100), () {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final viewModel = ref.watch(ragChatViewModelProvider);
    final dataService = ref.watch(dataServiceProvider);

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (viewModel.currentMessages.isNotEmpty || viewModel.isLoading) {
        _scrollToBottom();
      }
    });

    return Container(
      height: MediaQuery.of(context).size.height * 0.85,
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        top: 20,
        bottom: MediaQuery.of(context).viewInsets.bottom + 16,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const SizedBox(width: 10),
              const Expanded(
                child: Text(
                  "AI 매장 규정 어시스턴트",
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                ),
              ),
              IconButton(
                icon: const Icon(Icons.close),
                onPressed: () => Navigator.pop(context),
              )
            ],
          ),
          const Divider(),
          Expanded(
            child: ListView.builder(
              controller: _scrollController,
              itemCount: viewModel.currentMessages.length + (viewModel.isLoading ? 1 : 0),
              itemBuilder: (ctx, index) {
                if (index == viewModel.currentMessages.length && viewModel.isLoading) {
                  return const Padding(
                    padding: EdgeInsets.symmetric(vertical: 20.0),
                    child: Center(
                      child: Column(
                        children: [
                          CircularProgressIndicator(color: Color(0xff146b59)),
                          SizedBox(height: 12),
                          Text('문서를 검색하고 답변을 생성하는 중...', style: TextStyle(color: Colors.grey, fontSize: 12)),
                        ],
                      ),
                    ),
                  );
                }
                
                final msg = viewModel.currentMessages[index];
                final isUser = msg.role == 'user';

                // 💡 AI RAG 벡터 검색 및 시맨틱 정밀 조합 기반 연관 상황극 바인딩
                final List<RoleplayScenario> relatedScenarios = [];
                if (!isUser) {
                  final lowerAnswer = msg.text.toLowerCase();
                  final lowerQuery = viewModel.currentMessages.isNotEmpty
                      ? viewModel.currentMessages.first.text.toLowerCase()
                      : '';

                  for (final s in dataService.scenarioStore) {
                    if (!s.isPublished) continue;

                    final sId = s.id.trim().toLowerCase();

                    // 1. AI RAG 수신 ID 매칭
                    final bool isIdMatched = msg.relatedScenarioIds.any((relId) {
                      final cleanRelId = relId.trim().toLowerCase().replaceAll('scenario_', '');
                      return cleanRelId == sId || sId == cleanRelId;
                    });

                    // 2. 질문 또는 답변에 시나리오 제목 핵심 단어(알레르기, 품절, 환불 등) 명시적 포함 매칭
                    final lowerTitle = s.title.toLowerCase();
                    final titleWords = lowerTitle.split(RegExp(r'[\s,._/]+')).where((w) => w.length >= 2);
                    bool isTitleMatched = false;
                    for (final word in titleWords) {
                      if (word == '안내' || word == '대응' || word == '수칙' || word == '상황' || word == '관련' || word == '처리') continue;
                      if (lowerQuery.contains(word) || lowerAnswer.contains(word)) {
                        isTitleMatched = true;
                        break;
                      }
                    }

                    if (isIdMatched || isTitleMatched) {
                      if (!relatedScenarios.contains(s)) {
                        relatedScenarios.add(s);
                      }
                    }
                  }
                }

                return Align(
                  alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                  child: Container(
                    margin: const EdgeInsets.symmetric(vertical: 8),
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: isUser ? const Color(0xff146b59) : Colors.grey.shade100,
                      borderRadius: BorderRadius.circular(16).copyWith(
                        bottomRight: isUser ? const Radius.circular(0) : const Radius.circular(16),
                        bottomLeft: isUser ? const Radius.circular(16) : const Radius.circular(0),
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          msg.text,
                          style: TextStyle(
                            fontSize: 14, 
                            color: isUser ? Colors.white : (msg.isError ? Colors.red : Colors.black87),
                            height: 1.4,
                          ),
                        ),

                        // 1. 📖 참고 매뉴얼 문서 칩
                        if (msg.references.isNotEmpty) ...[
                          const SizedBox(height: 12),
                          const Text('참고 매뉴얼 문서', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.grey)),
                          const SizedBox(height: 6),
                          Wrap(
                            spacing: 6,
                            runSpacing: 6,
                            children: msg.references.map((ref) => ActionChip(
                              padding: EdgeInsets.zero,
                              avatar: const Icon(Icons.menu_book, size: 14, color: Colors.indigo),
                              label: Text(ref.title, style: const TextStyle(fontSize: 11, color: Colors.indigo)),
                              backgroundColor: Colors.indigo.shade50,
                              side: BorderSide(color: Colors.indigo.shade200),
                              onPressed: () {
                                String rawSegment = ref.url.split('/').last;
                                if (rawSegment.isEmpty) {
                                  rawSegment = ref.id;
                                }

                                String docId = rawSegment;
                                try {
                                  docId = Uri.decodeComponent(rawSegment);
                                } catch (_) {
                                  try {
                                    docId = Uri.decodeFull(rawSegment);
                                  } catch (_) {
                                    docId = rawSegment;
                                  }
                                }

                                docId = docId.replaceAll('.docx', '').replaceAll('.pdf', '').trim();
                                if (docId.isEmpty) {
                                  docId = 'manual';
                                }

                                Navigator.push(
                                  context,
                                  PageRouteBuilder<void>(
                                    transitionDuration: Duration.zero,
                                    reverseTransitionDuration: Duration.zero,
                                    pageBuilder: (context, animation, secondaryAnimation) => DocumentPreviewScreen(
                                      docId: docId,
                                      title: ref.title,
                                    ),
                                  ),
                                );
                              },
                            )).toList(),
                          ),
                        ],

                        // 2. 🎬 AI 추천 연관 상황극 바로 실습하기 칩
                        if (relatedScenarios.isNotEmpty) ...[
                          const SizedBox(height: 12),
                          const Row(
                            children: [
                              Icon(Icons.play_circle_fill_rounded, size: 16, color: Color(0xff146b59)),
                              SizedBox(width: 4),
                              Text('AI 추천 연관 상황극 바로 실습하기', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Color(0xff146b59))),
                            ],
                          ),
                          const SizedBox(height: 6),
                          Wrap(
                            spacing: 6,
                            runSpacing: 6,
                            children: relatedScenarios.map((scenario) => ActionChip(
                              padding: const EdgeInsets.symmetric(horizontal: 4),
                              avatar: const Icon(Icons.sports_esports_rounded, size: 15, color: Color(0xff146b59)),
                              label: Text('실습: ${scenario.title}', style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.bold, color: Color(0xff146b59))),
                              backgroundColor: Colors.teal.shade50,
                              side: BorderSide(color: Colors.teal.shade200),
                              onPressed: () {
                                Navigator.pop(context); // 바텀시트 닫기
                                Navigator.push(
                                  context,
                                  MaterialPageRoute(
                                    builder: (_) => SessionSetupView(scenario: scenario),
                                  ),
                                );
                              },
                            )).toList(),
                          ),
                        ],
                      ],
                    ),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: 8),

          Container(
            constraints: const BoxConstraints(minHeight: 48, maxHeight: 120),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(28),
              border: Border.all(color: const Color(0xff146b59).withValues(alpha: 0.35), width: 1.5),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withValues(alpha: 0.05),
                  blurRadius: 8,
                  offset: const Offset(0, 2),
                ),
              ],
            ),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _controller,
                    minLines: 1,
                    maxLines: null,
                    keyboardType: TextInputType.multiline,
                    style: const TextStyle(color: Colors.black87, fontSize: 13.5),
                    cursorColor: const Color(0xff146b59),
                    decoration: InputDecoration(
                      hintText: '추가 질문 입력하기...',
                      hintStyle: TextStyle(color: Colors.grey.shade500, fontSize: 13),
                      border: InputBorder.none,
                      enabledBorder: InputBorder.none,
                      focusedBorder: InputBorder.none,
                      isDense: true,
                      contentPadding: const EdgeInsets.symmetric(vertical: 6),
                    ),
                    onChanged: (val) {
                      if (val.endsWith('\n')) {
                        _controller.text = val.substring(0, val.length - 1);
                        _submit();
                      }
                    },
                    onSubmitted: (_) => _submit(),
                  ),
                ),
                const SizedBox(width: 6),
                Material(
                  color: const Color(0xff146b59),
                  shape: const CircleBorder(),
                  child: InkWell(
                    customBorder: const CircleBorder(),
                    onTap: _submit,
                    child: const Padding(
                      padding: EdgeInsets.all(7.0),
                      child: Icon(Icons.arrow_upward_rounded, color: Colors.white, size: 18),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
