class RoleplayScenario {
  RoleplayScenario({
    required this.id,
    this.category = '고객 서비스',
    this.industry = '매장 운영',
    required this.title,
    required this.situation,
    required this.actionItems,
    this.referenceCodes = const [],
    this.isPublished = false,
  });

  factory RoleplayScenario.fromJson(Map<String, dynamic> json) {
    List<String> parsedItems = [];
    final rawActions = (json['expected_actions'] ?? json['expectedActions'] ?? json['actionItems'] ?? '').toString();

    if (rawActions.isNotEmpty) {
      parsedItems = rawActions
          .replaceAll('[필수]', '')
          .replaceAll('[선택]', '')
          .split('\n')
          .map((s) => s.trim())
          .where((s) => s.isNotEmpty)
          .toList();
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
      isPublished: (json['is_published'] ?? json['isPublished']) as bool? ?? false,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'category': category,
      'industry': industry,
      'title': title,
      'situation': situation,
      'expected_actions': expectedActions,
      'reference_codes': referenceCodes,
      'is_published': isPublished,
    };
  }

  /// 백엔드 DB 연동 및 호환을 위한 줄바꿈 문자열 반환
  String get expectedActions => actionItems.join('\n');

  /// 필수 대응 조치 텍스트
  String get mandatoryActions => actionItems.map((item) => '• $item').join('\n');

  final String id;
  String category;
  String industry;
  String title;
  String situation;
  List<String> actionItems;
  List<String> referenceCodes;
  bool isPublished;
}
