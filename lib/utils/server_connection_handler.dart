import 'package:flutter/material.dart';
import '../views/login_view.dart';

/// 전역 내비게이터 상태 관리를 위한 GlobalKey
final GlobalKey<NavigatorState> navigatorKey = GlobalKey<NavigatorState>();

/// ============================================================================
/// [서버 연결 및 세션 관리자] ServerConnectionHandler
/// ============================================================================
///
/// 주요 역할:
/// - 동일 계정으로 다른 기기에서 로그인하거나 세션이 만료된 경우 전역 다이얼로그 팝업 표시
/// - 사용자의 뒤로가기 제스처를 차단(PopScope)하고 로그인 화면으로 리다이렉트 처리
/// ============================================================================
class ServerConnectionHandler {
  static bool _isShowingDialog = false;

  /// 다른 기기 중복 로그인 또는 세션 끊김 발생 시 전역 알림 다이얼로그 출력 및 이동
  static void handleDisconnection([String? customMessage, bool isSessionRevoked = false]) {
    if (_isShowingDialog) return;

    final context = navigatorKey.currentContext;
    if (context == null) return;

    _isShowingDialog = true;

    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => PopScope(
        canPop: false, // 뒤로가기 제스처 차단
        child: AlertDialog(
          title: const Row(
            children: [
              Icon(Icons.lock_reset_rounded, color: Colors.orange, size: 24),
              SizedBox(width: 8),
              Text('접속 세션 해제 안내', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 18)),
            ],
          ),
          content: Text(
            customMessage ?? '다른 기기에서 동일한 계정으로 새로 로그인되었습니다.\n현재 기기에서의 접속이 해제됩니다.',
            style: const TextStyle(fontSize: 14, height: 1.4),
          ),
          actions: [
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: const Color(0xff146b59)),
              onPressed: () {
                _isShowingDialog = false;
                Navigator.pop(ctx);
                navigatorKey.currentState?.pushAndRemoveUntil(
                  MaterialPageRoute(builder: (_) => const LoginView(skipAutoLogin: true)),
                  (route) => false,
                );
              },
              child: const Text('확인 (로그인 화면으로 이동)'),
            ),
          ],
        ),
      ),
    );
  }
}
