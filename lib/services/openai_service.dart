import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';
import '../models/chat_model.dart';
import '../models/rag_result.dart';

/// ============================================================================
/// [클라이언트 AI 서비스] OpenAIService
/// ============================================================================
///
/// 역할:
/// - Flutter 앱 클라이언트에서 백엔드 AI 프록시 서버(/ai/*)와 통신을 담당하는 서비스 클래스
/// - OpenAI API Key를 클라이언트에 노출하지 않고 백엔드 API를 경유하여 AI 기능을 호출함
///
/// 주요 기능:
/// 1. sendMessage(): 실시간 아르바이트 응대 상황극 대화 메시지 송수신 (/ai/chat)
/// 2. evaluateSession(): 상황극 종료 후 응대 결과 및 수칙 준수 여부 AI 최종 평가 (/ai/evaluate)
/// 3. generateScenarioFromText(): OpenAI Function Call 기반 보고 상황 분석 및 시나리오/내부 매뉴얼 자동 세팅 (/ai/generate-scenario)
/// 4. searchAssistant(): 매장 매뉴얼 기반 RAG 질의응답 검색 어시스턴트 (/ai/search)
/// ============================================================================
class OpenAIService {

  /// 1. 실시간 상황극 대화 메시지 전송 (/ai/chat)
  Future<Map<String, dynamic>> sendMessage(
    List<ChatMessage> messages,
    String baseUrl,
    String? token,
  ) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/ai/chat'),
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
        },
        body: jsonEncode({
          'messages': messages.map((m) => m.toJson()).toList(),
          'temperature': 0.7,
        }),
      ).timeout(const Duration(seconds: 15));

      if (response.statusCode == 200) {
        return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
      } else {
        debugPrint('AI Chat Error: ${response.statusCode} - ${response.body}');
        throw Exception('AI 대화 응답 생성 실패');
      }
    } catch (e) {
      debugPrint('AI 대화 통신 오류: $e');
      rethrow;
    }
  }

  /// 2. 상황극 세션 최종 평가 요청 (/ai/evaluate)
  Future<EvaluationResult> evaluateSession(
    List<ChatMessage> messages,
    String criteria,
    String baseUrl,
    String? token,
  ) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/ai/evaluate'),
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
        },
        body: jsonEncode({
          'messages': messages.map((m) => m.toJson()).toList(),
          'criteria': criteria,
        }),
      ).timeout(const Duration(seconds: 20));

      if (response.statusCode == 200) {
        final resultJson = jsonDecode(utf8.decode(response.bodyBytes));
        return EvaluationResult.fromJson(resultJson);
      } else {
        debugPrint('AI Evaluate Error: ${response.statusCode} - ${response.body}');
        throw Exception('AI 평가 실패');
      }
    } catch (e) {
      debugPrint('AI 평가 통신 오류: $e');
      rethrow;
    }
  }

  /// 3. OpenAI Function Call 기반 보고 상황 분석 및 시나리오/내부 매뉴얼 문서 추천 (/ai/generate-scenario)
  Future<Map<String, dynamic>> generateScenarioFromText(
    String text,
    String baseUrl,
    String? token,
  ) async {
    // 1차 시도: /ai/generate-scenario (신규 OpenAI Function Calling 전용 엔드포인트)
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/ai/generate-scenario'),
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
        },
        body: jsonEncode({
          'text': text,
        }),
      ).timeout(const Duration(seconds: 20));

      if (response.statusCode == 200) {
        return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
      }
      debugPrint('/ai/generate-scenario 호출 반환 코드 (${response.statusCode}), /ai/chat 호환 폴백으로 전환합니다.');
    } catch (e) {
      debugPrint('/ai/generate-scenario 호출 예외 발생 ($e), /ai/chat 호환 폴백으로 전환합니다.');
    }

    // 2차 시도 (클라우드 배포 서버 호환 폴백): /ai/chat 엔드포인트를 통한 정형 JSON 시나리오 생성
    try {
      const systemPrompt = """너는 매장 수습 아르바이트생 교육용 상황극 시나리오를 설계하는 전문 컨설턴트야. 사용자가 전달한 보고된 현장 사례나 발생 상황 텍스트를 정밀 분석하여 아래 JSON 포맷으로 시나리오 초안 및 연관 매장 내부 매뉴얼 문서를 구성해줘.

반드시 아래 JSON 형식으로 반환해야 해:
{
  "category": "음료/메뉴 | 고객 서비스 | 안전/비상대응 | 위생/식품안전 | POS/금전정산 | 시설/장비관리 중 하나",
  "title": "명확하고 간결한 상황극 훈련 제목 (예: '주문 재료 품절 및 변경 안내')",
  "situation": "수습 알바생과 고객이 처한 구체적이고 현실적인 발생 상황 상세 설명",
  "action_items": [
    "필수 대응 조치 1",
    "필수 대응 조치 2",
    "필수 대응 조치 3"
  ],
  "recommended_docs": [
    "01_운영총칙 | 02_근무_및_인사규정 | 03_개점_및_마감_절차 | 04_고객응대_및_서비스 | 05_음료_및_메뉴_제조기준 | 06_위생_및_식품안전 | 07_재고_발주_검수 | 08_금전_pos_정산 | 09_시설_장비_관리 | 10_안전_및_비상대응 중 연관된 문서 ID (맞는 문서가 없으면 빈 배열 [])"
  ]
}""";

      final response = await http.post(
        Uri.parse('$baseUrl/ai/chat'),
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
        },
        body: jsonEncode({
          'messages': [
            {'role': 'system', 'content': systemPrompt},
            {'role': 'user', 'content': '다음 보고된 현장 사례/상황을 바탕으로 훈련 시나리오 초안을 구성해줘:\n\n$text'},
          ],
          'temperature': 0.3,
        }),
      ).timeout(const Duration(seconds: 20));

      if (response.statusCode == 200) {
        return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
      } else {
        debugPrint('AI Chat Fallback Error: ${response.statusCode} - ${response.body}');
        throw Exception('AI 시나리오 자동 생성 실패');
      }
    } catch (e) {
      debugPrint('AI 시나리오 자동 생성 최종 통신 오류: $e');
      rethrow;
    }
  }

  /// 4. RAG 매뉴얼 검색어 기반 어시스턴트 질의응답 요청 (/ai/search)
  Future<RagResult> searchAssistant(
    String query,
    String baseUrl,
    String? token,
  ) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/ai/search'),
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
        },
        body: jsonEncode({
          'query': query,
        }),
      ).timeout(const Duration(seconds: 20));

      if (response.statusCode == 200) {
        final resultJson = jsonDecode(utf8.decode(response.bodyBytes));
        return RagResult.fromJson(resultJson);
      } else {
        debugPrint('AI Search Error: ${response.statusCode} - ${response.body}');
        throw Exception('AI 어시스턴트 검색 실패');
      }
    } catch (e) {
      debugPrint('AI 검색 통신 오류: $e');
      rethrow;
    }
  }
}
