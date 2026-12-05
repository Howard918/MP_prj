class ChatMessage {
  final String role; // 'system', 'user', 'assistant'
  final String content;

  ChatMessage({required this.role, required this.content});

  Map<String, dynamic> toJson() => {'role': role, 'content': content};
}

/// 개별 필수 대응 조치 항목 완수 여부 평가 결과 모델
class ActionItemEvaluation {
  final String item;
  final bool completed;
  final String reason;

  ActionItemEvaluation({
    required this.item,
    required this.completed,
    this.reason = '',
  });

  factory ActionItemEvaluation.fromJson(Map<String, dynamic> json) {
    return ActionItemEvaluation(
      item: (json['item'] ?? '').toString(),
      completed: (json['completed'] ?? false) as bool,
      reason: (json['reason'] ?? '').toString(),
    );
  }

  Map<String, dynamic> toJson() => {
    'item': item,
    'completed': completed,
    'reason': reason,
  };
}

/// AI 세션 종합 평가 결과 모델
class EvaluationResult {
  final int score;
  final String feedback;
  final List<ActionItemEvaluation> actionItems;

  EvaluationResult({
    required this.score,
    required this.feedback,
    this.actionItems = const [],
  });

  factory EvaluationResult.fromJson(Map<String, dynamic> json) {
    var rawItems = json['action_items'] ?? json['actionItems'];
    List<ActionItemEvaluation> parsedItems = [];
    if (rawItems is List) {
      parsedItems = rawItems
          .map((e) => ActionItemEvaluation.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList();
    }

    return EvaluationResult(
      score: (json['score'] as num?)?.toInt() ?? 0,
      feedback: (json['feedback'] ?? '피드백을 불러올 수 없습니다.').toString(),
      actionItems: parsedItems,
    );
  }

  Map<String, dynamic> toJson() => {
    'score': score,
    'feedback': feedback,
    'action_items': actionItems.map((e) => e.toJson()).toList(),
  };
}
