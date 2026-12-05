import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'config/api_config.dart';
import 'utils/server_connection_handler.dart';
import 'views/login_view.dart';

/// ============================================================================
/// [앱 메인 엔트리포인트] main.dart
/// ============================================================================
///
/// 주요 역할 및 아키텍처:
/// - Flutter 앱 시작점으로서 ProviderScope 및 전역 테마(Material 3)를 초기화합니다.
/// - 글로벌 NavigatorKey를 등록하여 서버 연결 해제 시 어디서나 로그인 화면으로 강제 이동시킵니다.
///
/// 주요 설정:
/// 1. WidgetsFlutterBinding.ensureInitialized(): 비동기 바인딩 초기화
/// 2. ProviderScope: Flutter Riverpod 상태 관리 프레임워크 전역 루트 바인딩
/// 3. ThemeData: 브랜드 메인 컬러(#146b59) 및 폰트 스타일, 카드/버튼 테마 일괄 적용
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
    navigatorKey: navigatorKey, // 서버 세션 해제 시 글로벌 내비게이션 처리를 위한 키
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(
        seedColor: const Color(0xff146b59),
        surface: const Color(0xfffbfcfa),
      ),
      scaffoldBackgroundColor: const Color(0xfff4f7f4),
      visualDensity: VisualDensity.standard,
      materialTapTargetSize: MaterialTapTargetSize.padded,
      textTheme: const TextTheme(
        headlineMedium: TextStyle(fontSize: 28, height: 1.2, fontWeight: FontWeight.w700),
        headlineSmall: TextStyle(fontSize: 24, height: 1.25, fontWeight: FontWeight.w700),
        titleLarge: TextStyle(fontSize: 20, height: 1.3, fontWeight: FontWeight.w700),
        titleMedium: TextStyle(fontSize: 17, height: 1.35, fontWeight: FontWeight.w600),
        bodyLarge: TextStyle(fontSize: 16, height: 1.5),
        bodyMedium: TextStyle(fontSize: 15, height: 1.45),
        labelLarge: TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
      ),
      appBarTheme: const AppBarTheme(
        centerTitle: false,
        elevation: 0,
        backgroundColor: Color(0xfff4f7f4),
        surfaceTintColor: Colors.transparent,
        titleTextStyle: TextStyle(
          fontSize: 21,
          height: 1.3,
          fontWeight: FontWeight.w700,
          color: Color(0xff17231f),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: Colors.white,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: Color(0xffcbd5cf)),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: Color(0xff146b59), width: 2),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size(48, 52),
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(48, 52),
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        ),
      ),
      cardTheme: CardThemeData(
        margin: const EdgeInsets.symmetric(vertical: 6),
        elevation: 0,
        color: Colors.white,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: const BorderSide(color: Color(0xffe3e9e4)),
        ),
      ),
      useMaterial3: true,
    ),
    home: const LoginView(),
  );
}
