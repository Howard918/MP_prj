import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../viewmodels/chat_viewmodel.dart';

class ResultView extends ConsumerWidget {
  const ResultView({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final result = ref.read(chatViewModelProvider).evaluationResult;

    Color scoreColor = Colors.orange;
    if (result != null) {
      if (result.score >= 90) {
        scoreColor = const Color(0xff146b59);
      } else if (result.score < 70) {
        scoreColor = Colors.redAccent;
      }
    }

    return Scaffold(
      appBar: AppBar(title: const Text('상황극 최종 평가 결과'), automaticallyImplyLeading: false),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(24.0),
        child: Column(
          children: [
            const Text('상황극 대처 점수', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            const SizedBox(height: 12),
            Text(
              '${result?.score ?? 0} 점',
              style: TextStyle(fontSize: 56, fontWeight: FontWeight.bold, color: scoreColor),
            ),
            const SizedBox(height: 24),

            // AI 종합 피드백 카드
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.grey[100],
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: Colors.grey[300]!),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Row(
                    children: [
                      Icon(Icons.chat_bubble_outline, size: 20, color: Color(0xff146b59)),
                      SizedBox(width: 8),
                      Text('AI 종합 총평', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                    ],
                  ),
                  const Divider(height: 20),
                  Text(
                    result?.feedback ?? '',
                    style: const TextStyle(fontSize: 15, height: 1.5),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),

            // 필수 대응 조치 항목별 완수 여부 리스트
            if (result != null && result.actionItems.isNotEmpty) ...[
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: Colors.grey[300]!),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.fact_check_outlined, size: 20, color: Color(0xff146b59)),
                        SizedBox(width: 8),
                        Text('필수 대응 조치 완수 여부', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                      ],
                    ),
                    const Divider(height: 20),
                    for (final itemEval in result.actionItems) ...[
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 6.0),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Icon(
                              itemEval.completed ? Icons.check_circle_rounded : Icons.cancel_rounded,
                              color: itemEval.completed ? const Color(0xff146b59) : Colors.redAccent,
                              size: 22,
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      Expanded(
                                        child: Text(
                                          itemEval.item,
                                          style: const TextStyle(fontSize: 15, fontWeight: FontWeight.bold),
                                        ),
                                      ),
                                      Container(
                                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                        decoration: BoxDecoration(
                                          color: itemEval.completed ? Colors.teal.shade50 : Colors.red.shade50,
                                          borderRadius: BorderRadius.circular(6),
                                        ),
                                        child: Text(
                                          itemEval.completed ? '완료' : '미완료',
                                          style: TextStyle(
                                            fontSize: 12,
                                            fontWeight: FontWeight.bold,
                                            color: itemEval.completed ? const Color(0xff146b59) : Colors.red,
                                          ),
                                        ),
                                      ),
                                    ],
                                  ),
                                  if (itemEval.reason.isNotEmpty) ...[
                                    const SizedBox(height: 2),
                                    Text(
                                      itemEval.reason,
                                      style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      const Divider(height: 12),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 30),
            ],

            Row(
              mainAxisAlignment: MainAxisAlignment.spaceEvenly,
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: () => Navigator.of(context).popUntil((route) => route.isFirst),
                    style: OutlinedButton.styleFrom(minimumSize: const Size(0, 50)),
                    child: const Text('홈으로 돌아가기'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: FilledButton(
                    onPressed: () => Navigator.pop(context),
                    style: FilledButton.styleFrom(
                      backgroundColor: const Color(0xff146b59),
                      minimumSize: const Size(0, 50),
                    ),
                    child: const Text('다시 연습하기'),
                  ),
                ),
              ],
            )
          ],
        ),
      ),
    );
  }
}
