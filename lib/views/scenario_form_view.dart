import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../core/models.dart';
import '../services/auth_service.dart';
import '../services/data_service.dart';
import '../services/openai_service.dart';

class ScenarioForm extends ConsumerStatefulWidget {
  final RoleplayScenario? existing;
  final FieldCase? fromCase;

  const ScenarioForm({super.key, this.existing, this.fromCase});

  @override
  ConsumerState<ScenarioForm> createState() => _ScenarioFormState();
}

class _ScenarioFormState extends ConsumerState<ScenarioForm> {
  final formKey = GlobalKey<FormState>();
  final OpenAIService _openAIService = OpenAIService();

  late TextEditingController title;
  late TextEditingController situation;
  late List<TextEditingController> actionControllers;
  late String category;
  late bool published;
  Set<String> selectedReferences = {};

  bool _isAiGenerating = false;

  final categories = [
    '음료/메뉴',
    '고객 서비스',
    '안전/비상대응',
    '위생/식품안전',
    'POS/금전정산',
    '시설/장비관리',
  ];

  @override
  void initState() {
    super.initState();
    final s = widget.existing;
    final c = widget.fromCase;

    title = TextEditingController(text: s?.title ?? c?.title ?? '');
    situation = TextEditingController(text: s?.situation ?? c?.situation ?? '');
    category = s?.category ?? c?.category ?? categories.first;
    published = s?.isPublished ?? true;
    selectedReferences = {...?s?.referenceCodes};

    actionControllers = [];
    if (s != null && s.actionItems.isNotEmpty) {
      for (final item in s.actionItems) {
        actionControllers.add(TextEditingController(text: item));
      }
    } else if (c != null && c.responseDetails.isNotEmpty) {
      actionControllers.add(TextEditingController(text: c.responseDetails));
    }

    while (actionControllers.length < 3) {
      actionControllers.add(TextEditingController());
    }

    // 💡 현장 사례 기반 시나리오 변환 진입 시, 즉시 AI 분석을 실행하여 입력란 자동 채우기
    if (widget.fromCase != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _generateScenarioWithAi();
      });
    }
  }

  @override
  void dispose() {
    title.dispose();
    situation.dispose();
    for (final controller in actionControllers) {
      controller.dispose();
    }
    super.dispose();
  }

  String? requiredText(String? value) => value == null || value.trim().isEmpty ? '필수 입력 항목입니다.' : null;

  /// 💡 AI Function Call 기반 보고 상황 분석 및 시나리오/내부 매뉴얼 자동 추천 함수
  Future<void> _generateScenarioWithAi() async {
    String promptText = '';

    if (widget.fromCase != null) {
      final cTitle = widget.fromCase!.title.trim();
      final cSituation = widget.fromCase!.situation.trim();
      final cDetails = widget.fromCase!.responseDetails.trim();
      promptText = '제목: $cTitle\n상황 상세 설명: $cSituation\n수습생 응대 조치: $cDetails';
    } else {
      final currentTitle = title.text.trim();
      final currentSituation = situation.text.trim();

      if (currentTitle.isEmpty || currentSituation.isEmpty) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('AI 분석을 위해 상황극 제목과 상황 상세 설명을 모두 입력해 주세요.')),
        );
        return;
      }

      promptText = '제목: $currentTitle\n상황 상세 설명: $currentSituation';
    }

    setState(() {
      _isAiGenerating = true;
    });

    try {
      final authService = ref.read(authServiceProvider);
      final aiResult = await _openAIService.generateScenarioFromText(
        promptText,
        authService.baseUrl,
        authService.accessToken,
      );

      // AI Function Call 추천 데이터 파싱 및 입력란 자동 채우기
      if (aiResult.containsKey('title') && (aiResult['title'] as String).isNotEmpty) {
        title.text = aiResult['title'];
      }
      if (aiResult.containsKey('situation') && (aiResult['situation'] as String).isNotEmpty) {
        situation.text = aiResult['situation'];
      }
      if (aiResult.containsKey('category') && categories.contains(aiResult['category'])) {
        category = aiResult['category'];
      }

      var rawActionItems = aiResult['action_items'] ?? aiResult['actionItems'];
      if (rawActionItems is List && rawActionItems.isNotEmpty) {
        for (final c in actionControllers) {
          c.dispose();
        }
        actionControllers.clear();

        for (final item in rawActionItems) {
          actionControllers.add(TextEditingController(text: item.toString()));
        }

        while (actionControllers.length < 3) {
          actionControllers.add(TextEditingController());
        }
      }

      // 💡 AI가 분석 추천한 매장 내부 매뉴얼 문서 자동 연동
      var rawRecommendedDocs = aiResult['recommended_docs'] ?? aiResult['recommendedDocs'] ?? aiResult['reference_codes'];
      selectedReferences.clear();
      if (rawRecommendedDocs is List) {
        for (final docId in rawRecommendedDocs) {
          if (docId != null && docId.toString().isNotEmpty) {
            selectedReferences.add(docId.toString().trim());
          }
        }
      }

      if (mounted) {
        final docMsg = selectedReferences.isNotEmpty
            ? '연관 내부 매뉴얼 (${selectedReferences.length}개)'
            : '연관 매뉴얼 선택 없음 (선택사항)';
        final msgText = widget.fromCase != null
            ? '✨ 보고된 현장 사례를 바탕으로 AI가 시나리오 입력란 및 $docMsg을 즉시 구성하였습니다!'
            : '✨ AI Function Call 분석 완료: 시나리오 입력란 및 $docMsg 세팅 완료!';
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(msgText)),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('AI 시나리오 분석 중 오류가 발생했습니다: $e')),
        );
      }
    } finally {
      if (mounted) {
        setState(() {
          _isAiGenerating = false;
        });
      }
    }
  }

  void save(DataService dataService, {required bool publish}) {
    if (!formKey.currentState!.validate()) return;
    
    final items = actionControllers
        .map((c) => c.text.trim())
        .where((text) => text.isNotEmpty)
        .toList();

    if (items.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('최소 1개 이상의 필수 대응 조치 항목을 입력해야 합니다.')),
      );
      return;
    }

    if (widget.existing != null) {
      final updatedScenario = RoleplayScenario(
        id: widget.existing!.id,
        category: category,
        title: title.text.trim(),
        situation: situation.text.trim(),
        actionItems: items,
        referenceCodes: selectedReferences.toList(),
        isPublished: publish,
      );

      dataService.updateScenario(updatedScenario);
    } else {
      final scenario = RoleplayScenario(
        id: DateTime.now().microsecondsSinceEpoch.toString(),
        category: category,
        title: title.text.trim(),
        situation: situation.text.trim(),
        actionItems: items,
        referenceCodes: selectedReferences.toList(),
        isPublished: publish,
      );

      dataService.addScenario(scenario);
    }

    if (widget.fromCase != null) {
      dataService.markCaseAsConverted(widget.fromCase!.id);
    }

    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(publish ? '시나리오가 저장 및 공개되었습니다.' : '초안으로 저장되었습니다.')),
    );
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final dataService = ref.watch(dataServiceProvider);

    return Scaffold(
      appBar: AppBar(
        title: Text(
          widget.existing != null
              ? '시나리오 수정'
              : (widget.fromCase != null ? '현장 사례 ➔ 시나리오 변환' : '신규 시나리오 작성'),
        ),
      ),
      body: Form(
        key: formKey,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            // 💡 AI Function Call 시나리오 및 연관 매뉴얼 자동 분석 세션 카드
            Card(
              color: Colors.teal.shade50,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(14),
                side: BorderSide(color: Colors.teal.shade200),
              ),
              child: Padding(
                padding: const EdgeInsets.all(14.0),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.auto_awesome, color: Color(0xff146b59), size: 22),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            widget.fromCase != null
                                ? '보고 사례 바탕 AI 자동 즉시 분석 진행 중'
                                : 'AI 분석 기반 시나리오 초안 자동 생성',
                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14, color: Color(0xff146b59)),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      widget.fromCase != null
                          ? '수습생 [${widget.fromCase!.authorName}]의 현장 보고 내용을 바탕으로 AI가 시나리오 입력란(제목, 카테고리, 상황, 필수 대응 조치)과 연관 매뉴얼을 즉시 자동 채워줍니다.'
                          : '작성하신 [상황극 제목]과 [상황 상세 설명]을 바탕으로 AI Function Call이 업무 카테고리, 필수 대응 조치 및 연관 매장 매뉴얼을 자동 분석합니다.',
                      style: const TextStyle(fontSize: 12.5, color: Colors.black87, height: 1.35),
                    ),
                    const SizedBox(height: 12),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        onPressed: _isAiGenerating ? null : _generateScenarioWithAi,
                        style: FilledButton.styleFrom(
                          backgroundColor: const Color(0xff146b59),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                        icon: _isAiGenerating
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Icon(Icons.auto_awesome, size: 18),
                        label: Text(_isAiGenerating ? 'AI 분석 진행 중...' : '✨ AI 분석으로 입력란 재구성하기'),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),

            DropdownButtonFormField<String>(
              initialValue: dataService.categories.contains(category) ? category : (dataService.categories.isNotEmpty ? dataService.categories.first : '고객 서비스'),
              decoration: const InputDecoration(labelText: '업무 카테고리 선택', border: OutlineInputBorder()),
              items: dataService.categories.map((c) => DropdownMenuItem(value: c, child: Text(c))).toList(),
              onChanged: (val) {
                if (val != null) {
                  setState(() {
                    category = val;
                  });
                }
              },
            ),
            const SizedBox(height: 12),

            TextFormField(
              controller: title,
              validator: requiredText,
              decoration: const InputDecoration(
                labelText: '상황극 제목',
                hintText: '예: 주문 재료 품절 및 변경 안내',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 12),

            TextFormField(
              controller: situation,
              validator: requiredText,
              minLines: 2,
              maxLines: 4,
              decoration: const InputDecoration(
                labelText: '상황 상세 설명',
                hintText: '고객과 아르바이트생이 처한 구체적 상황을 서술합니다.',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 20),

            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  '필수 대응 조치 항목 (100점 평가 항목)',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Color(0xff146b59)),
                ),
                Text(
                  '${actionControllers.length}개 항목',
                  style: const TextStyle(fontSize: 13, color: Colors.grey),
                ),
              ],
            ),
            const SizedBox(height: 4),
            const Text(
              '상황극 평가 시 각 대응 조치 항목별로 완성 여부(완료/미완료)를 체크합니다.',
              style: TextStyle(fontSize: 12, color: Colors.grey),
            ),
            const SizedBox(height: 12),

            for (int i = 0; i < actionControllers.length; i++) ...[
              Padding(
                padding: const EdgeInsets.only(bottom: 8.0),
                child: Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: actionControllers[i],
                        validator: (val) {
                          if (i == 0 && (val == null || val.trim().isEmpty)) {
                            return '최소 1개 이상의 필수 대응 조치를 입력해 주세요.';
                          }
                          return null;
                        },
                        decoration: InputDecoration(
                          labelText: '필수 대응 조치 #${i + 1}',
                          hintText: i == 0
                              ? '예: 정중한 사과 및 사유 안내'
                              : (i == 1 ? '예: 대체 메뉴 또는 해결책 제안' : '예: 소요 시간 미리 안내 및 인사'),
                          border: const OutlineInputBorder(),
                        ),
                      ),
                    ),
                    if (actionControllers.length > 1) ...[
                      const SizedBox(width: 8),
                      IconButton(
                        icon: const Icon(Icons.remove_circle_outline, color: Colors.redAccent),
                        tooltip: '항목 삭제',
                        onPressed: () {
                          setState(() {
                            actionControllers[i].dispose();
                            actionControllers.removeAt(i);
                          });
                        },
                      ),
                    ],
                  ],
                ),
              ),
            ],

            OutlinedButton.icon(
              onPressed: () {
                setState(() {
                  actionControllers.add(TextEditingController());
                });
              },
              icon: const Icon(Icons.add_circle_outline, color: Color(0xff146b59)),
              label: const Text('필수 대응 조치 항목 추가', style: TextStyle(color: Color(0xff146b59))),
            ),
            const SizedBox(height: 20),

            // 💡 [근거 자료 연결 파트] 외부 법령 대신 매장 내부 매뉴얼 문서 목록 연결 (맞는 문서 없으면 미선택 가능)
            ExpansionTile(
              title: Text('연관 매장 내부 매뉴얼 문서 연결 (${selectedReferences.length}개 선택)'),
              subtitle: const Text('상황극과 관련된 내부 운영 매뉴얼 (선택사항, 맞는 문서가 없을 경우 미선택 가능)'),
              children: [
                if (dataService.manualDocs.isEmpty)
                  const Padding(
                    padding: EdgeInsets.all(16.0),
                    child: Text('등록된 내부 매뉴얼 문서가 없습니다.', style: TextStyle(color: Colors.grey)),
                  )
                else
                  for (final doc in dataService.manualDocs) ...[
                    Builder(
                      builder: (context) {
                        final docId = (doc['doc_id'] ?? '').toString().trim();
                        final docTitle = (doc['title'] ?? '매장 매뉴얼 문서').toString();
                        final docFilename = (doc['filename'] ?? '').toString();

                        final isChecked = selectedReferences.any((r) =>
                            r.toLowerCase() == docId.toLowerCase() ||
                            docId.toLowerCase().contains(r.toLowerCase()) ||
                            r.toLowerCase().contains(docId.toLowerCase()));

                        return CheckboxListTile(
                          dense: true,
                          activeColor: const Color(0xff146b59),
                          title: Text(docTitle, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
                          subtitle: Text('문서 ID: $docId · 파일: $docFilename', style: const TextStyle(fontSize: 12)),
                          value: isChecked,
                          onChanged: (checked) => setState(() {
                            if (checked == true) {
                              selectedReferences.add(docId);
                            } else {
                              selectedReferences.removeWhere((r) =>
                                  r.toLowerCase() == docId.toLowerCase() ||
                                  docId.toLowerCase().contains(r.toLowerCase()) ||
                                  r.toLowerCase().contains(docId.toLowerCase()));
                            }
                          }),
                        );
                      },
                    ),
                  ],
              ],
            ),
            const SizedBox(height: 20),

            Row(
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: () => save(dataService, publish: false),
                    style: OutlinedButton.styleFrom(minimumSize: const Size(0, 48)),
                    child: const Text('초안으로 저장'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: FilledButton(
                    onPressed: () => save(dataService, publish: true),
                    style: FilledButton.styleFrom(
                      backgroundColor: const Color(0xff146b59),
                      minimumSize: const Size(0, 48),
                    ),
                    child: const Text('저장 및 즉시 공개'),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
