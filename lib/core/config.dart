/// ============================================================================
/// [앱 코어 구성 및 네트워크 세팅 모듈] config.dart
/// ============================================================================
///
/// 주요 역할:
/// - 서버 접속 베이스 URL 관리 (로컬 개발용 / 원격 Render 클라우드)
/// - 실기기 접속을 위한 서버 IP 자동 감지 및 접속/해제 핸들러 (ServerConnectionHandler)
/// ============================================================================

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import '../views/login_view.dart';
import 'navigation.dart';

class ApiConfig {
  static const String appTitle = 'KNOW-HOW';
  static const String defaultLocalBaseUrl = 'http://10.0.2.2:8000';
  static const String remoteBaseUrl = 'https://mp-app-backend-8g05.onrender.com';

  static String get backendUrl => remoteBaseUrl;
}

class ServerConnectionHandler {
  static String? _cachedBaseUrl;
  static bool _isHandlingDisconnection = false;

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

  /// 🔒 세션 해제(401/409) 시 중복 팝업 방지 가드를 가동하여 안내 다이얼로그 후 로그인 화면으로 이동
  static void handleDisconnection(String message, bool triggerDialog) {
    if (_isHandlingDisconnection) return;
    _isHandlingDisconnection = true;

    final context = navigatorKey.currentContext;

    void navigateToLogin() {
      _isHandlingDisconnection = false;
      navigatorKey.currentState?.pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => const LoginView(skipAutoLogin: true)),
        (route) => false,
      );
    }

    if (triggerDialog && context != null) {
      showDialog<void>(
        context: context,
        barrierDismissible: false,
        builder: (ctx) => PopScope(
          canPop: false,
          child: AlertDialog(
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
            title: const Row(
              children: [
                Icon(Icons.warning_amber_rounded, color: Colors.orange, size: 26),
                SizedBox(width: 8),
                Text('세션 해제 안내', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 17)),
              ],
            ),
            content: Text(
              message,
              style: const TextStyle(fontSize: 14, height: 1.4),
            ),
            actions: [
              FilledButton(
                style: FilledButton.styleFrom(backgroundColor: const Color(0xff146b59)),
                onPressed: () {
                  Navigator.pop(ctx);
                  navigateToLogin();
                },
                child: const Text('확인'),
              ),
            ],
          ),
        ),
      );
    } else {
      navigateToLogin();
    }
  }
}
