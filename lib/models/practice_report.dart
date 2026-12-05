import 'dart:convert';
import 'chat_model.dart';

class PracticeReport {
  final String id;
  final String userId;
  final String scenarioId;
  final String scenarioTitle;
  final String category;
  final String industry;
  final DateTime dateTime;
  final int score;
  final String feedback;
  String? adminComment;
  final List<ChatMessage> dialogueHistory;
  final List<ActionItemEvaluation> actionItems; // 필수 대응 조치별 완수 여부 평가 리스트

  PracticeReport({
    required this.id,
    this.userId = '',
    required this.scenarioId,
    required this.scenarioTitle,
    this.category = '고객 서비스',
    this.industry = '매장 운영',
    required this.dateTime,
    required this.score,
    required this.feedback,
    this.adminComment,
    required this.dialogueHistory,
    this.actionItems = const [],
  });

  static DateTime _parseDateTime(dynamic value) {
    if (value == null) return DateTime.now();
    if (value is DateTime) return value;
    final str = value.toString().trim();
    if (str.isEmpty) return DateTime.now();

    try {
      return DateTime.parse(str);
    } catch (_) {
      try {
        final formatted = str.replaceAll(' ', 'T');
        return DateTime.parse(formatted);
      } catch (_) {
        return DateTime.now();
      }
    }
  }

  static List<ChatMessage> _parseDialogueHistory(dynamic raw) {
    if (raw == null) return [];
    if (raw is List) {
      return raw
          .map((e) {
            if (e is Map) {
              return ChatMessage(
                role: (e['role'] ?? 'user').toString(),
                content: (e['content'] ?? '').toString(),
              );
            }
            return null;
          })
          .whereType<ChatMessage>()
          .toList();
    }
    if (raw is String && raw.trim().isNotEmpty) {
      try {
        final decoded = jsonDecode(raw);
        return _parseDialogueHistory(decoded);
      } catch (_) {}
    }
    return [];
  }

  static List<ActionItemEvaluation> _parseActionItems(dynamic raw) {
    if (raw == null) return [];
    if (raw is List) {
      return raw
          .map((e) {
            if (e is Map) {
              return ActionItemEvaluation.fromJson(Map<String, dynamic>.from(e));
            }
            return null;
          })
          .whereType<ActionItemEvaluation>()
          .toList();
    }
    if (raw is String && raw.trim().isNotEmpty) {
      try {
        final decoded = jsonDecode(raw);
        return _parseActionItems(decoded);
      } catch (_) {}
    }
    return [];
  }

  factory PracticeReport.fromJson(Map<String, dynamic> json) {
    return PracticeReport(
      id: (json['id'] ?? '').toString().trim(),
      userId: (json['user_id'] ?? json['userId'] ?? '').toString().trim(),
      scenarioId: (json['scenario_id'] ?? json['scenarioId'] ?? '').toString().trim(),
      scenarioTitle: (json['scenario_title'] ?? json['scenarioTitle'] ?? '').toString().trim(),
      category: (json['category'] ?? '고객 서비스').toString().trim(),
      industry: (json['industry'] ?? '매장 운영').toString().trim(),
      dateTime: _parseDateTime(json['date_time'] ?? json['dateTime']),
      score: (json['score'] as num?)?.toInt() ?? 0,
      feedback: (json['feedback'] ?? '').toString(),
      adminComment: (json['admin_comment'] ?? json['adminComment']) as String?,
      dialogueHistory: _parseDialogueHistory(json['dialogue_history'] ?? json['dialogueHistory']),
      actionItems: _parseActionItems(json['action_items'] ?? json['actionItems']),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'userId': userId,
      'scenarioId': scenarioId,
      'scenarioTitle': scenarioTitle,
      'category': category,
      'industry': industry,
      'dateTime': dateTime.toIso8601String(),
      'score': score,
      'feedback': feedback,
      'adminComment': adminComment,
      'dialogueHistory': dialogueHistory.map((m) => m.toJson()).toList(),
      'actionItems': actionItems.map((a) => a.toJson()).toList(),
    };
  }

  Map<String, dynamic> toBackendJson() {
    return {
      'scenario_id': scenarioId,
      'scenario_title': scenarioTitle,
      'category': category,
      'industry': industry,
      'date_time': dateTime.toIso8601String(),
      'score': score,
      'feedback': feedback,
      'admin_comment': adminComment,
      'dialogue_history': dialogueHistory.map((m) => m.toJson()).toList(),
      'action_items': actionItems.map((a) => a.toJson()).toList(),
    };
  }
}
