import 'dart:convert';
import 'dart:async';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';
import '../core/models.dart';
import '../core/config.dart';
import 'data_service.dart';

final authServiceProvider = ChangeNotifierProvider<AuthService>((ref) => AuthService());

/// 로그인 처리 결과 모델
class LoginResult {
  final bool success;
  final String? errorMessage;
  final bool isConflict;
  final bool isServerHalted;

  LoginResult({
    required this.success,
    this.errorMessage,
    this.isConflict = false,
    this.isServerHalted = false,
  });
}

/// 회원가입 처리 결과 모델
class RegisterResult {
  final bool success;
  final String? errorMessage;

  RegisterResult({required this.success, this.errorMessage});
}

/// ============================================================================
/// [인증 및 사용자 세션 관리 서비스] AuthService
/// ============================================================================
///
/// 주요 역할:
/// - 회원가입, 로그인, JWT 인증 토큰 로컬 저장 및 하트비트 세션 상태 모니터링을 총괄합니다.
/// - 단일 계정 다중 기기 중복 로그인 감지 시 실시간으로 세션을 자동 해제하고 알림을 팝업합니다.
/// - 관리자(admin) 권한 전용 유저 목록 조회, 리포트 코멘트 추가 및 유저/리포트 삭제 API를 호출합니다.
///
/// 주요 세션 상태 관리 흐름:
/// [login()] ➔ JWT 발급 및 SharedPreferences 저장 ➔ [startHeartbeatCheck()]
///                                                          │ (4초 간격 GET /users/me 점검)
///                                                          ▼
///                                         [reloadUserProfile()]
///                                                          │
///                         (중복 로그인/만료 발생 시) ◄─────────┴─ (200 OK 지속)
///                                    │
///                                    ▼
///                    [ServerConnectionHandler.handleDisconnection()]
/// ============================================================================
class AuthService extends ChangeNotifier {
  UserModel? currentUser;
  String? accessToken;

  Timer? _heartbeatTimer;
  static const String _tokenKey = 'jwt_access_token';
  static const String _savedUserKey = 'saved_user_id';
  static const String _customUrlKey = 'custom_backend_url';

  String? _customBaseUrl;
  String? _deviceId;

  AuthService() {
    initServerUrl();
  }

  @override
  void dispose() {
    stopHeartbeatCheck();
    super.dispose();
  }

  String get baseUrl {
    if (_customBaseUrl != null && _customBaseUrl!.isNotEmpty) {
      return _customBaseUrl!;
    }
    return ApiConfig.backendUrl;
  }

  /// 커스텀 백엔드 URL 로컬 저장소 로드
  Future<void> initServerUrl() async {
    final prefs = await SharedPreferences.getInstance();
    _customBaseUrl = prefs.getString(_customUrlKey);
  }

  /// 커스텀 백엔드 URL 변경 및 저장
  Future<void> updateCustomBaseUrl(String newUrl) async {
    final cleanUrl = newUrl.trim();
    final prefs = await SharedPreferences.getInstance();
    if (cleanUrl.isNotEmpty && cleanUrl != ApiConfig.backendUrl) {
      _customBaseUrl = cleanUrl;
      await prefs.setString(_customUrlKey, cleanUrl);
    } else {
      _customBaseUrl = null;
      await prefs.remove(_customUrlKey);
    }
    notifyListeners();
  }

  /// 기기 고유 식별자(UUID) 획득 및 생성
  Future<String> getDeviceId() async {
    if (_deviceId != null && _deviceId!.isNotEmpty) return _deviceId!;
    final prefs = await SharedPreferences.getInstance();
    String? storedId = prefs.getString('device_unique_id');
    if (storedId == null || storedId.isEmpty) {
      storedId = const Uuid().v4();
      await prefs.setString('device_unique_id', storedId);
    }
    _deviceId = storedId;
    return _deviceId!;
  }

  /// 1. 하트비트 세션 점검 시작 (4초 간격 백엔드 /users/me 호출로 중복 로그인 감지)
  void startHeartbeatCheck() {
    stopHeartbeatCheck();
    _heartbeatTimer = Timer.periodic(const Duration(seconds: 4), (_) async {
      if (currentUser == null || accessToken == null) {
        stopHeartbeatCheck();
        return;
      }
      await reloadUserProfile();
    });
  }

  void stopHeartbeatCheck() {
    _heartbeatTimer?.cancel();
    _heartbeatTimer = null;
  }

  /// 2. 백엔드 실시간 유저 프로필 조회 및 다중 기기 중복 로그인 수신 (GET /users/me)
  Future<bool> reloadUserProfile([DataService? dataService]) async {
    if (accessToken == null || accessToken!.isEmpty) return false;
    try {
      final deviceId = await getDeviceId();
      final response = await http.get(
        Uri.parse('$baseUrl/users/me?device_id=$deviceId'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $accessToken',
        },
      ).timeout(const Duration(seconds: 4));

      if (response.statusCode == 200) {
        final userData = jsonDecode(utf8.decode(response.bodyBytes));
        currentUser = UserModel.fromJson(userData);
        if (dataService != null) {
          dataService.syncUserNotifications(
            currentUser!.id.toString(),
            isAdmin: currentUser!.isAdmin,
            userDbId: currentUser!.id.toString(),
          );
        }
        notifyListeners();
        return true;
      } else if (response.statusCode == 409 && currentUser != null) {
        stopHeartbeatCheck();
        final Map<String, dynamic> data = jsonDecode(utf8.decode(response.bodyBytes));
        final msg = data['detail'] ?? '다른 기기에서 동일한 계정으로 새로 로그인되었습니다.\n현재 기기에서의 접속이 해제됩니다.';
        logout();
        ServerConnectionHandler.handleDisconnection(msg, true);
        return false;
      } else if (response.statusCode == 401 && currentUser != null) {
        stopHeartbeatCheck();
        logout();
        ServerConnectionHandler.handleDisconnection('인증 세션이 만료되었습니다.\n다시 로그인해 주세요.', true);
        return false;
      }
    } catch (e) {
      debugPrint('백엔드 프로필 정보 수신 예외: $e');
    }
    return false;
  }

  /// 3. 자동 로그인 시도 (로컬 저장소 토큰 검증)
  Future<bool> tryAutoLogin([DataService? dataService]) async {
    stopHeartbeatCheck();
    dataService?.clearUserData();

    final prefs = await SharedPreferences.getInstance();
    final token = prefs.getString(_tokenKey);

    if (token != null && token.isNotEmpty) {
      accessToken = token;
      final profileSuccess = await reloadUserProfile(dataService);
      if (profileSuccess) {
        startHeartbeatCheck();
        return true;
      }
    }

    currentUser = null;
    accessToken = null;
    return false;
  }

  /// 4-1. 유저 이름 변경 (PUT /users/me)
  Future<bool> updateUserName(String newName) async {
    final cleanName = newName.trim();
    if (cleanName.isEmpty || currentUser == null) return false;

    if (accessToken != null && accessToken!.isNotEmpty) {
      try {
        final response = await http.put(
          Uri.parse('$baseUrl/users/me'),
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer $accessToken',
          },
          body: jsonEncode({'name': cleanName}),
        ).timeout(const Duration(seconds: 4));

        if (response.statusCode == 200) {
          final userData = jsonDecode(utf8.decode(response.bodyBytes));
          currentUser = UserModel.fromJson(userData);
          notifyListeners();
          return true;
        }
      } catch (e) {
        debugPrint('유저 이름 변경 통신 실패: $e');
      }
    }

    // 로컬 상태 폴백 업데이트
    currentUser = UserModel(
      id: currentUser!.id,
      email: currentUser!.email,
      name: cleanName,
      role: currentUser!.role,
      password: currentUser!.password,
      totalSessions: currentUser!.totalSessions,
      weaknessCategories: currentUser!.weaknessCategories,
      averageScore: currentUser!.averageScore,
    );
    notifyListeners();
    return true;
  }

  /// 4. 사용자 로그인 (POST /auth/login)
  Future<LoginResult> login(String id, String password, {bool force = false, DataService? dataService}) async {
    try {
      stopHeartbeatCheck();
      currentUser = null;
      accessToken = null;
      dataService?.clearUserData();

      final deviceId = await getDeviceId();

      final response = await http.post(
        Uri.parse('$baseUrl/auth/login'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'email': id.trim(),
          'password': password.trim(),
          'device_id': deviceId,
          'force': force,
        }),
      ).timeout(const Duration(seconds: 6));

      if (response.statusCode == 200) {
        final data = jsonDecode(utf8.decode(response.bodyBytes));
        accessToken = data['access_token'];

        final prefs = await SharedPreferences.getInstance();
        await prefs.setString(_tokenKey, accessToken!);
        await prefs.setString(_savedUserKey, id.trim());

        final profileSuccess = await reloadUserProfile(dataService);
        if (profileSuccess) {
          startHeartbeatCheck();
          return LoginResult(success: true);
        } else {
          return LoginResult(
            success: false,
            errorMessage: '백엔드 DB에서 프로필 정보를 불러올 수 없습니다.',
          );
        }
      } else if (response.statusCode == 409) {
        final data = jsonDecode(utf8.decode(response.bodyBytes));
        return LoginResult(
          success: false,
          isConflict: true,
          errorMessage: data['detail'] ?? '다른 기기에서 이미 로그인되어 있습니다.',
        );
      } else if (response.statusCode == 401) {
        return LoginResult(
          success: false,
          errorMessage: '아이디 또는 비밀번호가 올바르지 않습니다.',
        );
      } else if (response.statusCode == 502 || response.statusCode == 503 || response.statusCode == 504) {
        return LoginResult(
          success: false,
          isServerHalted: true,
          errorMessage: '서버가 가동/재시동 중이거나 접속이 지연되어 로그인이 일시 정지되었습니다.\n잠시 후 다시 시도해 주세요.',
        );
      } else {
        return LoginResult(
          success: false,
          errorMessage: '서버 오류가 발생했습니다. (코드: ${response.statusCode})',
        );
      }
    } catch (e) {
      debugPrint('FastAPI 백엔드 서버 로그인 통신 실패: $e');
      return LoginResult(
        success: false,
        isServerHalted: true,
        errorMessage: '서버 가동/재시동 중이거나 접속이 지연되어 로그인이 일시 정지되었습니다.\nFastAPI 백엔드 서버($baseUrl) 가동 후 다시 시도해 주세요.',
      );
    }
  }

  /// 5. 회원가입 (POST /auth/register)
  Future<RegisterResult> register({
    required String email,
    required String password,
    required String name,
    required String role,
  }) async {
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/auth/register'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'email': email.trim(),
          'password': password.trim(),
          'name': name.trim(),
          'role': role,
        }),
      ).timeout(const Duration(seconds: 6));

      if (response.statusCode == 201) {
        return RegisterResult(success: true);
      } else if (response.statusCode == 400) {
        final data = jsonDecode(utf8.decode(response.bodyBytes));
        return RegisterResult(
          success: false,
          errorMessage: data['detail'] ?? '이미 등록된 아이디 또는 이메일입니다.',
        );
      } else {
        return RegisterResult(
          success: false,
          errorMessage: '회원가입 처리 중 오류가 발생했습니다. (코드: ${response.statusCode})',
        );
      }
    } catch (e) {
      debugPrint('FastAPI 회원가입 통신 실패: $e');
      return RegisterResult(
        success: false,
        errorMessage: '백엔드 서버 통신 오류가 발생했습니다.',
      );
    }
  }

  bool _isReportForUser(PracticeReport report, UserModel user) {
    final rUid = report.userId.toString();
    final uId = user.id.toString();
    final uName = user.name.trim();

    if (rUid == uId || rUid == uName) {
      return true;
    }
    return false;
  }

  /// [관리자 전용] 6. 전체 사용자 목록 조회 (GET /admin/users)
  Future<List<UserModel>> fetchAdminUsers([DataService? dataService]) async {
    if (accessToken == null || accessToken!.isEmpty) return [];
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/admin/users'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $accessToken',
        },
      ).timeout(const Duration(seconds: 5));

      if (response.statusCode == 200) {
        final List<dynamic> usersJson = jsonDecode(utf8.decode(response.bodyBytes));
        final users = usersJson.map((j) => UserModel.fromJson(j)).toList();

        if (dataService != null) {
          await dataService.fetchReportsFromBackend(accessToken, baseUrl);

          final updatedUsers = <UserModel>[];
          for (final u in users) {
            final userReports = dataService.practiceReports.where(
              (r) => _isReportForUser(r, u)
            ).toList();

            final totalCount = userReports.length;
            final double avgScore = totalCount > 0
                ? (userReports.map((r) => r.score).reduce((a, b) => a + b) / totalCount)
                : u.averageScore;

            final weaknesses = userReports.isEmpty
                ? u.weaknessCategories
                : userReports
                    .where((r) => r.score < 80)
                    .map((r) => r.scenarioTitle)
                    .toSet()
                    .toList();

            updatedUsers.add(UserModel(
              id: u.id,
              email: u.email,
              name: u.name,
              role: u.role,
              totalSessions: totalCount > 0 ? totalCount : u.totalSessions,
              averageScore: double.parse((totalCount > 0 ? avgScore : u.averageScore).toStringAsFixed(1)),
              weaknessCategories: weaknesses,
            ));
          }
          return updatedUsers;
        }

        return users;
      }
    } catch (e) {
      debugPrint('관리자 유저 목록 백엔드 수신 실패: $e');
    }
    return [];
  }

  /// [관리자 전용] 7. 특정 수습생 훈련 리포트 목록 조회 (GET /admin/users/{user_id}/reports)
  Future<List<PracticeReport>> fetchAdminUserReports(int userId, [DataService? dataService]) async {
    if (accessToken == null || accessToken!.isEmpty) return [];
    try {
      final response = await http.get(
        Uri.parse('$baseUrl/admin/users/$userId/reports'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $accessToken',
        },
      ).timeout(const Duration(seconds: 5));

      if (response.statusCode == 200) {
        final List<dynamic> jsonList = jsonDecode(utf8.decode(response.bodyBytes));
        final serverReports = jsonList.map((j) => PracticeReport.fromJson(j)).toList();
        return serverReports;
      }
    } catch (e) {
      debugPrint('관리자 유저 리포트 백엔드 수신 실패: $e');
    }
    return [];
  }

  /// [관리자 전용] 8. 수습생 계정 삭제 (DELETE /admin/users/{user_id})
  Future<bool> deleteAdminUser(int userId) async {
    if (accessToken == null || accessToken!.isEmpty) return false;
    try {
      final response = await http.delete(
        Uri.parse('$baseUrl/admin/users/$userId'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $accessToken',
        },
      ).timeout(const Duration(seconds: 5));

      if (response.statusCode == 204) {
        notifyListeners();
        return true;
      }
    } catch (e) {
      debugPrint('관리자 유저 삭제 실패: $e');
    }
    return false;
  }

  /// [관리자 전용] 9. 훈련 결과 피드백 코멘트 등록/수정 (PUT /admin/reports/{report_id}/comment)
  Future<bool> updateAdminReportComment(int reportId, String comment) async {
    if (accessToken == null || accessToken!.isEmpty) return false;
    try {
      final response = await http.put(
        Uri.parse('$baseUrl/admin/reports/$reportId/comment'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $accessToken',
        },
        body: jsonEncode({
          'admin_comment': comment.trim(),
        }),
      ).timeout(const Duration(seconds: 5));

      if (response.statusCode == 200) {
        notifyListeners();
        return true;
      }
    } catch (e) {
      debugPrint('관리자 리포트 코멘트 등록 실패: $e');
    }
    return false;
  }

  /// [관리자 전용] 10. 특정 훈련 리포트 강제 삭제 (DELETE /admin/reports/{report_id})
  Future<bool> deleteAdminReport(int reportId) async {
    if (accessToken == null || accessToken!.isEmpty) return false;
    try {
      final response = await http.delete(
        Uri.parse('$baseUrl/admin/reports/$reportId'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $accessToken',
        },
      ).timeout(const Duration(seconds: 5));

      if (response.statusCode == 204 || response.statusCode == 200) {
        notifyListeners();
        return true;
      }
    } catch (e) {
      debugPrint('관리자 리포트 삭제 실패: $e');
    }
    return false;
  }

  /// 11. 로그아웃 (서버 세션 초기화 및 로컬 토큰 정리)
  Future<void> logout([DataService? dataService]) async {
    stopHeartbeatCheck();
    if (accessToken != null && accessToken!.isNotEmpty) {
      try {
        await http.post(
          Uri.parse('$baseUrl/auth/logout'),
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer $accessToken',
          },
        ).timeout(const Duration(seconds: 3));
      } catch (e) {
        debugPrint('서버 로그아웃 통신 실패: $e');
      }
    }

    currentUser = null;
    accessToken = null;
    dataService?.clearUserData();

    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_tokenKey);
    await prefs.remove(_savedUserKey);
    notifyListeners();
  }

  bool get isLoggedIn => currentUser != null;
  bool get isAdmin => currentUser?.isAdmin ?? false;
}
