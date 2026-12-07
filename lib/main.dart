import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'core/config.dart';
import 'views/login_view.dart';

final GlobalKey<NavigatorState> navigatorKey = GlobalKey<NavigatorState>();

/// ============================================================================
/// [앱 메인 엔트리포인트] main.dart (프로젝트명: KNOW-HOW)
/// ============================================================================
///
/// 주요 역할 및 아키텍처:
/// - Flutter 앱 시작점으로서 ProviderScope 및 통합 타이포그래피 전역 테마(Material 3)를 초기화합니다.
/// - 글로벌 NavigatorKey를 등록하여 서버 연결 해제 시 어디서나 로그인 화면으로 강제 이동시킵니다.
/// ============================================================================

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: FirstShiftApp()));
}

class FirstShiftApp extends StatelessWidget {
  const FirstShiftApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: ApiConfig.appTitle,
    navigatorKey: navigatorKey,
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xff146b59),
        surface: const Color(0xfffbfcfa),
      ),
      scaffoldBackgroundColor: const Color(0xfff4f7f4),
      fontFamilyFallback: const [
        'Pretendard',
        'Noto Sans KR',
        'Apple SD Gothic Neo',
        'Roboto',
        'sans-serif',
      ],
      textTheme: const TextTheme(
        headlineLarge: TextStyle(fontSize: 28, fontWeight: FontWeight.bold, letterSpacing: -0.5, color: Color(0xff146b59)),
        headlineMedium: TextStyle(fontSize: 22, fontWeight: FontWeight.bold, letterSpacing: -0.3, color: Colors.black87),
        headlineSmall: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, letterSpacing: -0.2, color: Colors.black87),
        titleLarge: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, letterSpacing: -0.1, color: Colors.black87),
        titleMedium: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600, letterSpacing: -0.1, color: Colors.black87),
        titleSmall: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, letterSpacing: 0, color: Colors.grey),
        bodyLarge: TextStyle(fontSize: 15, fontWeight: FontWeight.normal, height: 1.45, color: Colors.black87),
        bodyMedium: TextStyle(fontSize: 13.5, fontWeight: FontWeight.normal, height: 1.4, color: Colors.black87),
        bodySmall: TextStyle(fontSize: 12, fontWeight: FontWeight.normal, height: 1.35, color: Colors.grey),
        labelLarge: TextStyle(fontSize: 14, fontWeight: FontWeight.bold, color: Colors.white),
      ),
      visualDensity: VisualDensity.standard,
      useMaterial3: true,
      cardTheme: CardThemeData(
        color: Colors.white,
        elevation: 1,
        margin: const EdgeInsets.symmetric(vertical: 6, horizontal: 12),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
        ),
      ),
      appBarTheme: const AppBarTheme(
        centerTitle: true,
        elevation: 0,
        backgroundColor: Colors.white,
        foregroundColor: Color(0xff146b59),
        titleTextStyle: TextStyle(
          fontSize: 18,
          fontWeight: FontWeight.bold,
          color: Color(0xff146b59),
          letterSpacing: -0.2,
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: Colors.grey.shade300),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide(color: Colors.grey.shade300),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: Color(0xff146b59), width: 1.5),
        ),
        filled: true,
        fillColor: Colors.white,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      ),
    ),
    home: const LoginView(),
  );
}
