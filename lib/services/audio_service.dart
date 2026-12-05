import 'package:flutter_tts/flutter_tts.dart';

/// ============================================================================
/// [음성 합성 TTS 서비스] AudioService
/// ============================================================================
///
/// 주요 역할:
/// - 상황극 AI 고객의 답변 텍스트를 음성(Text-to-Speech)으로 출력합니다.
/// - 한국어(ko-KR) 언어 설정 및 음성 출력 재생/정지 제어를 수행합니다.
/// ============================================================================
class AudioService {
  final FlutterTts _tts = FlutterTts();

  /// TTS 엔진 초기화 (한국어 설정 및 출력 완료 콜백 핸들러 바인딩)
  Future<void> init({Function()? onTtsComplete}) async {
    await _tts.setLanguage("ko-KR");
    await _tts.setSpeechRate(0.5);
    _tts.setCompletionHandler(() {
      onTtsComplete?.call();
    });
  }

  /// 텍스트 음성 읽기 시작
  Future<void> speak(String text) async {
    await _tts.speak(text);
  }

  /// 음성 읽기 정지
  Future<void> stopSpeaking() async {
    await _tts.stop();
  }
}
