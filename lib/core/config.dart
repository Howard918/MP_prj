/// ============================================================================
/// [앱 코어 구성 및 네트워크 세팅 모듈] config.dart
/// ============================================================================
///
/// 주요 역할:
/// - 서버 접속 베이스 URL 관리 (로컬 개발용 / 원격 Render 클라우드)
/// - 실기기 접속을 위한 서버 IP 자동 감지 및 접속 핸들러 (ServerConnectionHandler)
/// ============================================================================

import 'package:http/http.dart' as http;

class ApiConfig {
  static const String appTitle = 'KNOW-HOW';
  static const String defaultLocalBaseUrl = 'http://10.0.2.2:8000';
  static const String remoteBaseUrl = 'https://mp-app-backend-8g05.onrender.com';

  static String get backendUrl => remoteBaseUrl;
}

class ServerConnectionHandler {
  static String? _cachedBaseUrl;

  /// 서버 연결 가능한 최적의 Base URL 자동 감지 및 반환
  static Future<String> detectBaseUrl({String? userConfiguredUrl}) async {
    if (userConfiguredUrl != null && userConfiguredUrl.trim().isNotEmpty) {
      return userConfiguredUrl.trim();
    }

    if (_cachedBaseUrl != null) {
      return _cachedBaseUrl!;
    }

    final List<String> candidateUrls = [
      ApiConfig.defaultLocalBaseUrl,
      'http://localhost:8000',
      'http://127.0.0.1:8000',
      ApiConfig.remoteBaseUrl,
    ];

    for (final url in candidateUrls) {
      if (await checkServerHealth(url)) {
        _cachedBaseUrl = url;
        return url;
      }
    }

    _cachedBaseUrl = ApiConfig.defaultLocalBaseUrl;
    return _cachedBaseUrl!;
  }

  /// 서버 헬스체크 (GET /)
  static Future<bool> checkServerHealth(String baseUrl) async {
    try {
      final cleanUrl = baseUrl.endsWith('/') ? baseUrl.substring(0, baseUrl.length - 1) : baseUrl;
      final uri = Uri.parse('$cleanUrl/');
      final res = await http.get(uri).timeout(const Duration(seconds: 2));
      return res.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  static void resetCache() {
    _cachedBaseUrl = null;
  }

  static void handleDisconnection(String message, bool showDialog) {
    // 서버 연결 해제 시 처리 헬퍼
  }
}
