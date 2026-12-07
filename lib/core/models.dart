/// ============================================================================
/// [앱 코어 도메인 모델 모듈] models.dart
/// ============================================================================
///
/// 주요 역할:
/// - 앱 전반에서 사용되는 모든 데이터 엔티티 및 DTO 스키마 클래스들을 한곳에 통합 관리합니다.
/// ============================================================================

import 'dart:convert';

// =============================================================================
// 1. 유저 모델 (UserModel)
// =============================================================================

class UserModel {
  final int id;
  final String email;
  final String name;
  final String role; // 'user' or 'admin'
  final String? password;
  final int totalSessions;
  final List<String> weaknessCategories;
  final double averageScore;

  UserModel({
    required this.id,
    required this.email,
    required this.name,
    required this.role,
    this.password,
    this.totalSessions = 0,
    this.weaknessCategories = const [],
    this.averageScore = 0.0,
  });

  bool get isAdmin => role == 'admin';
  int get dbId => id;

  factory UserModel.fromJson(Map<String, dynamic> json) {
    return UserModel(
      id: (json['id'] as num?)?.toInt() ?? 0,
      email: (json['email'] ?? '').toString(),
      name: (json['name'] ?? '').toString(),
      role: (json['role'] ?? 'user').toString(),
      password: json['password']?.toString(),
      totalSessions: (json['total_sessions'] as num?)?.toInt() ?? 0,
      weaknessCategories: (json['weakness_categories'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
      averageScore: (json['average_score'] as num?)?.toDouble() ?? 0.0,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'email': email,
      'name': name,
      'role': role,
      'total_sessions': totalSessions,
      'weakness_categories': weaknessCategories,
      'average_score': averageScore,
    };
  }
}


// =============================================================================
// 2. 훈련 시나리오 모델 (RoleplayScenario)
// =============================================================================

class RoleplayScenario {
  final String id;
  final String category;
  final String industry;
  final String title;
  final String situation;
  final List<String> actionItems;
  final List<String> referenceCodes;
  bool isPublished;

  RoleplayScenario({
    required this.id,
    required this.category,
    this.industry = '매장 운영',
    required this.title,
    required this.situation,
    required this.actionItems,
    this.referenceCodes = const [],
    this.isPublished = true,
  });

  String get expectedActions => actionItems.join('\n');

  factory RoleplayScenario.fromJson(Map<String, dynamic> json) {
    List<String> parsedItems = [];

    var rawActionItems = json['action_items'] ?? json['actionItems'];
    if (rawActionItems is List && rawActionItems.isNotEmpty) {
      parsedItems = rawActionItems.map((e) => e.toString().trim()).where((e) => e.isNotEmpty).toList();
    } else {
      final rawActions = (json['expected_actions'] ?? json['expectedActions'] ?? '').toString();
      if (rawActions.isNotEmpty) {
        parsedItems = rawActions
            .replaceAll('[필수]', '')
            .replaceAll('[선택]', '')
            .split('\n')
            .map((s) => s.trim())
            .where((s) => s.isNotEmpty)
            .toList();
      }
    }

    if (parsedItems.isEmpty) {
      parsedItems = ['정중한 사과 및 원인 설명', '고객 요구사항 확인', '대체 조치 및 서비스 안내'];
    }

    return RoleplayScenario(
      id: (json['id'] ?? '').toString(),
      category: (json['category'] ?? '고객 서비스').toString(),
      industry: (json['industry'] ?? '매장 운영').toString(),
      title: (json['title'] ?? '').toString(),
      situation: (json['situation'] ?? '').toString(),
      actionItems: parsedItems,
      referenceCodes: (json['reference_codes'] as List<dynamic>? ?? json['referenceCodes'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          [],
      isPublished: (json['is_published'] ?? json['isPublished']) as bool? ?? true,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'category': category,
      'industry': industry,
      'title': title,
      'situation': situation,
      'action_items': actionItems,
      'expected_actions': expectedActions,
      'reference_codes': referenceCodes,
      'is_published': isPublished,
    };
  }
}


// =============================================================================
// 3. 대화 메시지 및 평가 모델 (ChatMessage, ActionItemEvaluation, EvaluationResult)
// =============================================================================

class ChatMessage {
  final String role; // 'user' or 'assistant'
  final String content;

  ChatMessage({required this.role, required this.content});

  factory ChatMessage.fromJson(Map<String, dynamic> json) {
    return ChatMessage(
      role: (json['role'] ?? 'user').toString(),
      content: (json['content'] ?? '').toString(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'role': role,
      'content': content,
    };
  }
}

class ActionItemEvaluation {
  final String item;
  final bool completed;
  final String reason;

  ActionItemEvaluation({
    required this.item,
    required this.completed,
    required this.reason,
  });

  factory ActionItemEvaluation.fromJson(Map<String, dynamic> json) {
    return ActionItemEvaluation(
      item: (json['item'] ?? '대응 조치 항목').toString(),
      completed: json['completed'] as bool? ?? false,
      reason: (json['reason'] ?? '').toString(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'item': item,
      'completed': completed,
      'reason': reason,
    };
  }
}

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
    List<ActionItemEvaluation> items = [];
    if (json.containsKey('action_items') && json['action_items'] is List) {
      items = (json['action_items'] as List)
          .map((e) => ActionItemEvaluation.fromJson(e as Map<String, dynamic>))
          .toList();
    } else if (json.containsKey('actionItems') && json['actionItems'] is List) {
      items = (json['actionItems'] as List)
          .map((e) => ActionItemEvaluation.fromJson(e as Map<String, dynamic>))
          .toList();
    }

    return EvaluationResult(
      score: (json['score'] as num?)?.toInt() ?? 70,
      feedback: (json['feedback'] ?? '평가 피드백이 생성되었습니다.').toString(),
      actionItems: items,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'score': score,
      'feedback': feedback,
      'action_items': actionItems.map((e) => e.toJson()).toList(),
    };
  }
}


// =============================================================================
// 4. 훈련 결과 리포트 모델 (PracticeReport)
// =============================================================================

class PracticeReport {
  final int id;
  final int userId;
  final String scenarioId;
  final String scenarioTitle;
  final String category;
  final String industry;
  final DateTime dateTime;
  final int score;
  final String feedback;
  String? adminComment;
  final List<ChatMessage> dialogueHistory;
  final List<ActionItemEvaluation> actionItems;

  PracticeReport({
    required this.id,
    required this.userId,
    required this.scenarioId,
    required this.scenarioTitle,
    required this.category,
    this.industry = '매장 운영',
    required this.dateTime,
    required this.score,
    required this.feedback,
    this.adminComment,
    required this.dialogueHistory,
    this.actionItems = const [],
  });

  factory PracticeReport.fromJson(Map<String, dynamic> json) {
    var rawDialogue = json['dialogue_history'] ?? json['dialogueHistory'];
    List<ChatMessage> parsedDialogue = [];

    if (rawDialogue is List) {
      parsedDialogue = rawDialogue.map((e) {
        if (e is Map<String, dynamic>) {
          return ChatMessage.fromJson(e);
        } else if (e is String) {
          try {
            return ChatMessage.fromJson(jsonDecode(e));
          } catch (_) {
            return ChatMessage(role: 'user', content: e);
          }
        }
        return ChatMessage(role: 'user', content: e.toString());
      }).toList();
    }

    var rawActionItems = json['action_items'] ?? json['actionItems'];
    List<ActionItemEvaluation> parsedActionItems = [];

    if (rawActionItems is List) {
      parsedActionItems = rawActionItems.map((e) {
        if (e is Map<String, dynamic>) {
          return ActionItemEvaluation.fromJson(e);
        }
        return ActionItemEvaluation(item: e.toString(), completed: true, reason: '이행 완료');
      }).toList();
    }

    DateTime parsedDate;
    try {
      parsedDate = DateTime.parse(json['date_time'] ?? json['dateTime'] ?? DateTime.now().toIso8601String());
    } catch (_) {
      parsedDate = DateTime.now();
    }

    return PracticeReport(
      id: (json['id'] as num?)?.toInt() ?? DateTime.now().millisecondsSinceEpoch,
      userId: (json['user_id'] as num? ?? json['userId'] as num?)?.toInt() ?? 0,
      scenarioId: (json['scenario_id'] ?? json['scenarioId'] ?? '').toString(),
      scenarioTitle: (json['scenario_title'] ?? json['scenarioTitle'] ?? '상황극 훈련').toString(),
      category: (json['category'] ?? '고객 서비스').toString(),
      industry: (json['industry'] ?? '매장 운영').toString(),
      dateTime: parsedDate,
      score: (json['score'] as num?)?.toInt() ?? 0,
      feedback: (json['feedback'] ?? '').toString(),
      adminComment: json['admin_comment'] ?? json['adminComment'],
      dialogueHistory: parsedDialogue,
      actionItems: parsedActionItems,
    );
  }

  Map<String, dynamic> toJson() => toBackendJson();

  Map<String, dynamic> toBackendJson() {
    return {
      'id': id,
      'user_id': userId,
      'scenario_id': scenarioId,
      'scenario_title': scenarioTitle,
      'category': category,
      'industry': industry,
      'date_time': dateTime.toIso8601String(),
      'score': score,
      'feedback': feedback,
      'admin_comment': adminComment,
      'dialogue_history': dialogueHistory.map((e) => e.toJson()).toList(),
      'action_items': actionItems.map((e) => e.toJson()).toList(),
    };
  }
}


// =============================================================================
// 5. 현장 사례 모델 (FieldCase)
// =============================================================================

class FieldCase {
  final String id;
  final String authorId;
  final String authorName;
  final String category;
  final String industry;
  final String title;
  final String situation;
  final String responseDetails;
  String status;
  bool isConvertedToScenario;
  final DateTime createdAt;

  FieldCase({
    required this.id,
    required this.authorId,
    required this.authorName,
    required this.category,
    this.industry = '매장 운영',
    required this.title,
    required this.situation,
    required this.responseDetails,
    this.status = 'pending',
    this.isConvertedToScenario = false,
    DateTime? createdAt,
  }) : createdAt = createdAt ?? DateTime.now();

  factory FieldCase.fromJson(Map<String, dynamic> json) {
    DateTime parsedDate;
    try {
      parsedDate = DateTime.parse(json['created_at'] ?? json['createdAt'] ?? DateTime.now().toIso8601String());
    } catch (_) {
      parsedDate = DateTime.now();
    }

    return FieldCase(
      id: (json['id'] ?? '').toString(),
      authorId: (json['author_id'] ?? json['authorId'] ?? '').toString(),
      authorName: (json['author_name'] ?? json['authorName'] ?? '수습 알바생').toString(),
      category: (json['category'] ?? '고객 서비스').toString(),
      industry: (json['industry'] ?? '매장 운영').toString(),
      title: (json['title'] ?? '').toString(),
      situation: (json['situation'] ?? '').toString(),
      responseDetails: (json['response_details'] ?? json['responseDetails'] ?? '').toString(),
      status: (json['status'] ?? 'pending').toString(),
      isConvertedToScenario: json['is_converted_to_scenario'] as bool? ?? json['isConvertedToScenario'] as bool? ?? false,
      createdAt: parsedDate,
    );
  }

  Map<String, dynamic> toJson() => toBackendJson();

  Map<String, dynamic> toBackendJson() {
    return {
      'id': id,
      'author_id': authorId,
      'author_name': authorName,
      'category': category,
      'industry': industry,
      'title': title,
      'situation': situation,
      'response_details': responseDetails,
      'status': status,
      'is_converted_to_scenario': isConvertedToScenario,
      'created_at': createdAt.toIso8601String(),
    };
  }
}


// =============================================================================
// 6. 근거 법령 및 RAG 검색 모델 (OfficialReference, RagReference, RagResult)
// =============================================================================

class OfficialReference {
  final String code;
  final String name;
  final String kind;
  final String scope;
  final String url;

  const OfficialReference({
    required this.code,
    required this.name,
    required this.kind,
    required this.scope,
    this.url = '',
  });

  factory OfficialReference.fromJson(Map<String, dynamic> json) {
    return OfficialReference(
      code: (json['code'] ?? '').toString(),
      name: (json['name'] ?? '').toString(),
      kind: (json['kind'] ?? '').toString(),
      scope: (json['scope'] ?? '').toString(),
      url: (json['url'] ?? '').toString(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'code': code,
      'name': name,
      'kind': kind,
      'scope': scope,
      'url': url,
    };
  }
}

class RagReference {
  final String id;
  final String title;
  final String url;
  final String matchText;

  RagReference({
    required this.id,
    required this.title,
    required this.url,
    required this.matchText,
  });

  factory RagReference.fromJson(Map<String, dynamic> json) {
    return RagReference(
      id: (json['id'] ?? '').toString(),
      title: (json['title'] ?? '').toString(),
      url: (json['url'] ?? '').toString(),
      matchText: (json['match_text'] ?? json['matchText'] ?? '').toString(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'title': title,
      'url': url,
      'match_text': matchText,
    };
  }
}

class RagResult {
  final String answer;
  final List<RagReference> references;
  final List<String> relatedScenarioIds;

  RagResult({
    required this.answer,
    this.references = const [],
    this.relatedScenarioIds = const [],
  });

  factory RagResult.fromJson(Map<String, dynamic> json) {
    List<RagReference> refs = [];
    if (json.containsKey('references') && json['references'] is List) {
      refs = (json['references'] as List)
          .map((e) => RagReference.fromJson(e as Map<String, dynamic>))
          .toList();
    }

    List<String> scenarioIds = [];
    if (json.containsKey('related_scenario_ids') && json['related_scenario_ids'] is List) {
      scenarioIds = (json['related_scenario_ids'] as List).map((e) => e.toString()).toList();
    } else if (json.containsKey('relatedScenarioIds') && json['relatedScenarioIds'] is List) {
      scenarioIds = (json['relatedScenarioIds'] as List).map((e) => e.toString()).toList();
    }

    return RagResult(
      answer: (json['answer'] ?? '답변을 생성할 수 없습니다.').toString(),
      references: refs,
      relatedScenarioIds: scenarioIds,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'answer': answer,
      'references': references.map((e) => e.toJson()).toList(),
      'related_scenario_ids': relatedScenarioIds,
    };
  }
}
