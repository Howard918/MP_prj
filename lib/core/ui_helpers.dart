/// ============================================================================
/// [앱 코어 UI 헬퍼 모듈] ui_helpers.dart
/// ============================================================================
///
/// 주요 역할:
/// - 스낵바 표출, 대화상자(Dialog), 테마 색상 및 공통 마크업 스타일 제공
/// ============================================================================

import 'package:flutter/material.dart';

class UIHelpers {
  static const Color primaryColor = Color(0xff146b59);
  static const Color secondaryColor = Color(0xff0d4b3e);
  static const Color backgroundColor = Color(0xfff8f9fa);

  static void showSnackBar(BuildContext context, String message, {bool isError = false}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message, style: const TextStyle(fontSize: 13.5)),
        backgroundColor: isError ? Colors.red.shade700 : primaryColor,
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        duration: const Duration(seconds: 3),
      ),
    );
  }

  static Future<bool?> showConfirmDialog({
    required BuildContext context,
    required String title,
    required String content,
    String confirmText = '확인',
    String cancelText = '취소',
  }) {
    return showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
        content: Text(content, style: const TextStyle(fontSize: 14)),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: Text(cancelText, style: const TextStyle(color: Colors.grey)),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            style: FilledButton.styleFrom(backgroundColor: primaryColor),
            child: Text(confirmText),
          ),
        ],
      ),
    );
  }
}
