# lib — KNOW-HOW (첫 근무 노트) Flutter 앱

신입 매장 아르바이트생이 **AI 고객과 상황극을 연습**하고, **점수·피드백 리포트**를 받으며, 매장 매뉴얼을 **AI로 검색**할 수 있는 앱입니다.
점주(관리자)는 시나리오·현장 사례·수습생 진행 현황을 관리합니다. 서버는 `backend/` (FastAPI)입니다.

- 패키지명: `mp_proto` / 앱 타이틀: `KNOW-HOW`
- 상태 관리: **Riverpod** (`ChangeNotifierProvider`)
- 구조: View – ViewModel/Service – Model 의 단순 계층

---

## 1. 디렉터리 구조

```
lib/
├── main.dart                        # 앱 진입점, 전역 테마, NavigatorKey
├── core/
│   ├── config.dart                  # 서버 URL, 서버 연결 감지, 세션 해제 처리
│   ├── navigation.dart              # 전역 NavigatorKey
│   ├── models.dart                  # 도메인 모델 / DTO
│   └── ui_helpers.dart              # 스낵바, 확인 다이얼로그, 공통 색상
├── services/
│   ├── auth_service.dart            # 로그인/회원가입/JWT/하트비트/관리자 API
│   ├── data_service.dart            # 시나리오·리포트·사례·카테고리 데이터 + 알림 상태
│   ├── openai_service.dart          # 백엔드 /ai/* 호출 클라이언트
│   └── audio_service.dart           # TTS (flutter_tts)
├── viewmodels/
│   └── chat_viewmodel.dart          # 상황극 세션 진행 및 평가
└── views/                           # 화면 (아래 4번 참고)
```

---

## 2. 앱 흐름

```
LoginView ──(자동 로그인 / 로그인)──▶ Dashboard (하단 탭)
                                       ├ 홈       : 추천 시나리오, 저점수 항목, 카테고리별 점수 차트
                                       ├ 상황극   : 시나리오 목록(카테고리 필터), 현장 사례 등록
                                       ├ 리포트   : 훈련 이력, 점수 추이, 점주 코멘트
                                       ├ 운영규칙 : 매뉴얼 목록 → PDF 미리보기
                                       └ 관리자   : (admin 전용) 시나리오 / 사례 검토 / 유저 관리

시나리오 선택 ─▶ SessionSetupView ─▶ ChatView ─▶ ResultView
                  (상황·필수 조치 확인)  (AI 고객과 대화, TTS)  (점수·항목별 평가)
                                                       └─ 완료 시 리포트가 로컬 + 서버에 저장

검색 FAB ─▶ RagChatBottomSheet ─▶ (답변 + 근거 매뉴얼 / 연관 시나리오 바로가기)
```

---

## 3. 핵심 모듈 설명

### 3.1 `core/config.dart`
- `ApiConfig.remoteBaseUrl` : 배포 서버(Render) 주소. `backendUrl` 은 현재 이 값을 반환합니다.
- `ApiConfig.defaultLocalBaseUrl` : 안드로이드 에뮬레이터용 `http://10.0.2.2:8000`
- `ServerConnectionHandler.handleDisconnection(message, triggerDialog)` : 세션 해제(401/409) 시 **'세션 해제 안내' 다이얼로그**를 띄우고, 확인하면 `LoginView(skipAutoLogin: true)`로 이동하며 기존 화면 스택을 모두 제거합니다. 중복 호출은 가드 플래그로 차단합니다. 전역 `navigatorKey`는 `core/navigation.dart`에 있습니다.
- `ServerConnectionHandler.detectBaseUrl()` : 에뮬레이터 → localhost → 127.0.0.1 → 원격 순으로 `GET /` 헬스체크(2초)해 사용 가능한 주소를 캐싱.
- 로그인 화면에서 **커스텀 서버 URL**을 입력해 저장할 수 있으며(`AuthService.updateCustomBaseUrl`), 빈 값이면 기본 주소로 복귀합니다.

### 3.2 `core/models.dart`

| 모델 | 용도 |
| :--- | :--- |
| `UserModel` | 유저 정보(`role`, `totalSessions`, `averageScore`, `weaknessCategories`) |
| `RoleplayScenario` | 시나리오 (`category`, `situation`, `actionItems`, `referenceCodes`, `isPublished`) |
| `ChatMessage` | 대화 한 줄 (`role`: system/user/assistant) |
| `ActionItemEvaluation` | 필수 조치 1개의 완수 여부와 사유 |
| `EvaluationResult` | AI 평가 결과 (점수, 피드백, 항목별 평가) |
| `PracticeReport` | 훈련 리포트 (대화 기록, 점주 코멘트 포함) |
| `FieldCase` | 수습생이 등록한 현장 사례 (`pending` → `approved`) |
| `OfficialReference` | 공식 근거(법령/지침) |
| `RagReference`, `RagResult` | RAG 응답 (답변, 근거 문서, 연관 시나리오 ID) |

### 3.3 `services/auth_service.dart` — `AuthService`
- JWT 와 서버 URL, 기기 UUID를 `SharedPreferences` 에 저장 (`jwt_access_token`, `custom_backend_url`, `device_unique_id`).
- **`tryAutoLogin()`** : 저장된 토큰으로 `GET /users/me` 검증 후 자동 로그인.
- **`login()`** : `POST /auth/login` (`device_id` 포함). 다른 기기 로그인 중이면 409 → `LoginResult.isConflict` 로 알리고, 사용자가 동의하면 `force: true` 로 재시도.
- **하트비트** : 4초마다 `GET /users/me?device_id=` 호출.
    - 409 → 다른 기기에서 로그인됨 → 로그아웃 + 안내
    - 401 → 세션 만료 → 로그아웃 + 안내
- **`updateUserName()`** : 이름 변경 (`PUT /users/me`). 서버 호출이 실패하면 **로컬 상태만 변경하고 성공으로 처리**합니다(아래 이슈 참고).
- **관리자 API** : 유저 목록/삭제, 유저별 리포트 조회, 리포트 코멘트 등록/삭제.

### 3.4 `services/data_service.dart` — `DataService`
앱 데이터의 중심 저장소입니다.

- **로딩 순서** (`loadData`) : 매뉴얼 목록 초기화 → 번들 에셋(`assets/data/scenarios.json`) → 로컬 캐시(SharedPreferences) → 서버(`/scenarios`, `/scenarios/references`, `/api/docs/list`, `/scenarios/categories`).
- **오프라인 우선 CRUD** : 시나리오·리포트·사례를 먼저 로컬에 반영·저장한 뒤 서버에 전송합니다. 리포트는 서버 저장(201) 성공 시 로컬 임시 항목을 **서버가 발급한 ID의 항목으로 교체**합니다. 서버 전송 실패 시에도 앱은 동작하지만 서버와 불일치할 수 있습니다.
- **카테고리 아이콘** : 카테고리명 키워드(음료, 위생, POS 등)로 자동 매칭하거나 저장된 아이콘 이름을 사용.
- **알림(빨간 점) 로직** : 유저별로 읽음 상태를 로컬에 저장.
    - 상황극 탭 : 새로 생기거나 수정된 시나리오
    - 리포트 탭 : 아직 열람하지 않은 리포트
    - 관리자 탭 : 검토 대기 현장 사례, 수습생의 새 훈련 결과
- **추천 시나리오** : 홈 화면에 노출되는 시나리오를 선택(`updateRecommendedScenario`).

### 3.5 `services/openai_service.dart` — `OpenAIService`
OpenAI 키를 앱에 두지 않고 **백엔드 프록시**를 호출합니다.

| 메서드 | 엔드포인트 | 타임아웃 |
| :--- | :--- | :--- |
| `sendMessage` | `POST /ai/chat` | 15초 |
| `evaluateSession` | `POST /ai/evaluate` | 20초 |
| `generateScenarioFromText` | `POST /ai/generate-scenario` (실패 시 `/ai/chat` 으로 폴백) | 20초 |
| `searchAssistant` | `POST /ai/search` | 20초 |

### 3.6 `viewmodels/chat_viewmodel.dart` — `ChatViewModel`
상황극 한 세션을 관리합니다.

1. `startSession(scenario, ...)` : 시나리오의 업종·상황으로 **고객 페르소나 시스템 프롬프트** 구성. 응답은 `{"reply", "status"}` JSON 형식을 강제하고, 평가 기준은 시나리오의 `actionItems`.
2. `sendMessage()` : 사용자 발화 추가, 턴 수 증가. **최대 4턴**.
3. AI 응답 수신 후 TTS로 읽어 줍니다. `status` 가 `success`/`failure` 이거나 4턴에 도달하면 종료.
4. `_finishAndEvaluate()` : `/ai/evaluate` 호출 → `PracticeReport` 생성 → `DataService.addReport()` 로 저장.
5. 통신 오류 시 `hasError` 로 다이얼로그를 띄우고 `retryAIResponse()` 로 재시도.

### 3.7 `services/audio_service.dart`
`flutter_tts` 래퍼. 한국어(`ko-KR`), 속도 0.5, 재생 완료 콜백 제공.

---

## 4. 화면 (`views/`)

| 파일 | 역할 |
| :--- | :--- |
| `login_view.dart` | 로그인, 자동 로그인(`skipAutoLogin`으로 생략 가능), 중복 로그인 확인, 서버 URL 설정, 테스트 계정 빠른 로그인 버튼(**디버그 빌드에서만 표시**) |
| `register_view.dart` | 회원가입 (모든 계정은 수습생으로 생성, 관리자 선택 UI 없음) |
| `dashboard_view.dart` | 메인 화면(하단 탭 홈/상황극/리포트/운영규칙/관리자), **상단 이름 칩 → 내 프로필 시트(훈련 요약, 이름 변경)**, 카테고리 관리, 관리자 서브탭, 검색 FAB, 카테고리별 점수 막대 차트(`CategoryScoreBarChart`) |
| `session_setup_view.dart` | 훈련 시작 전 상황 개요·필수 대응 조치 확인 |
| `chat_view.dart` | AI 고객과의 대화 화면, 음성 재생 토글, 오류 재시도 |
| `result_view.dart` | 점수(90↑ 초록 / 70↓ 빨강), AI 종합 피드백, 항목별 완수 여부 |
| `report_detail_view.dart` | 리포트 목록/상세, 점수 추이 차트(`ScoreTrendChart`, CustomPainter), 대화 기록, 점주 코멘트 |
| `scenario_form_view.dart` | 시나리오 생성/수정(관리자). 현장 사례 텍스트로 **AI 자동 초안 생성**, 연관 매뉴얼 추천 |
| `case_form_view.dart` | 수습생의 현장 사례 등록 |
| `store_rules_view.dart` | 매장 운영 규칙(매뉴얼) 목록 |
| `document_preview_view.dart` | 서버 PDF를 내려받아 임시 폴더에 저장 후 `SfPdfViewer` 로 표시 |
| `rag_search_view.dart` | AI 매뉴얼 검색 바텀시트(`RagChatViewModel`): 질의응답, 후속 질문, 직전 결과 복원, 근거 문서/연관 시나리오 링크 |
| `admin_user_detail_view.dart` | 관리자가 수습생의 훈련 리포트를 열람·코멘트·삭제 |

### 권한별 기능

| 기능 | 수습생(user) | 점주(admin) |
| :--- | :---: | :---: |
| 상황극 연습, 리포트 열람 | ✅ | ✅ |
| 매뉴얼 열람 / AI 검색 | ✅ | ✅ |
| 현장 사례 등록 | ✅ | ✅ |
| 내 프로필 확인 / 이름 변경 | ✅ | ✅ |
| 시나리오 생성·수정·삭제, 카테고리 관리 | ❌ | ✅ |
| 현장 사례 검토·시나리오 변환 | ❌ | ✅ |
| 수습생 목록·리포트 열람, 코멘트, 삭제 | ❌ | ✅ |

---

## 5. 사용 패키지 (`pubspec.yaml`)

| 패키지 | 용도 |
| :--- | :--- |
| `flutter_riverpod` | 상태 관리 |
| `http` | 백엔드 통신 |
| `shared_preferences` | 토큰, 로컬 캐시, 읽음 상태 저장 |
| `uuid` | 기기 고유 ID 생성 |
| `flutter_tts` | AI 응답 음성 출력 |
| `syncfusion_flutter_pdfviewer` | 매뉴얼 PDF 뷰어 |
| `path_provider` | PDF 임시 저장 경로 |
| `speech_to_text` | 선언만 되어 있고 현재 `lib/`에서 사용하지 않음 |

---

## 6. 실행 방법

```bash
flutter pub get
flutter run
```

- 기본 서버는 `ApiConfig.backendUrl`(원격 Render)입니다. 로컬 백엔드를 쓰려면 로그인 화면의 서버 설정에서 URL을 입력하세요.
    - 안드로이드 에뮬레이터 : `http://10.0.2.2:8000`
    - 실기기 : 서버 콘솔에 출력되는 PC의 IP (`http://<PC-IP>:8000`)
- 로컬 서버를 쓰려면 먼저 [`backend/README.md`](../backend/README.md) 대로 서버를 실행합니다.
- 테스트 계정 : `user / user123`, `admin / admin123` (빠른 로그인 버튼은 디버그 빌드에서만 보입니다)

---

## 7. 코드 점검 이력과 남은 이슈

### 해결된 항목 (최신 `main` 기준)
소스 변경 내용을 읽고 정리한 것이며, 이 환경에는 Flutter SDK가 없어 `flutter analyze`와 앱 실행은 확인하지 못했습니다. 로컬에서 한 번 실행해 보시길 권합니다.

| 항목 | 처리 내용 |
| :--- | :--- |
| `.env` 에셋 | `pubspec.yaml`의 `assets: - .env` 제거 (`lib/`에서 사용하는 코드 없음) |
| 세션 해제 처리 | `handleDisconnection` 구현, `navigatorKey`를 `core/navigation.dart`로 분리 |
| 빠른 로그인 버튼 | `kDebugMode`에서만 표시 |
| 관리자 가입 UI | 회원가입 화면의 역할 선택 제거 (서버도 role 고정) |
| 리포트 ID | 서버 저장 성공 시 로컬 임시 항목을 서버 발급 ID 항목으로 교체 |
| 이름 변경 기능 | 프로필 시트와 `PUT /users/me` 연동 추가 |

### 남은 이슈

| 우선순위 | 항목 | 내용 |
| :--- | :--- | :--- |
| 🟠 중간 | 이름 변경 실패 처리 | `updateUserName()`이 서버 호출에 실패해도 로컬 값만 바꾸고 `true`를 반환합니다. 사용자는 성공으로 보지만 서버에는 반영되지 않아, 다음 `/users/me` 갱신(하트비트, 4초 간격) 때 이름이 원래대로 돌아갑니다. 실패 시 `false`를 반환해 오류 메시지를 보여주는 편이 맞습니다. |
| 🟠 중간 | `assets/` 폴더 부재 | `DataService`가 `assets/data/scenarios.json`을 읽지만 저장소에 파일이 없고 `pubspec.yaml`에도 등록돼 있지 않습니다. 해당 로드는 예외가 catch 되어 빈 목록으로 시작하고, 서버 시나리오로 채워집니다. |
| 🟠 중간 | 하트비트 부하 | 4초마다 `/users/me`를 호출합니다. 사용자가 늘면 서버 부담이 커지므로 주기 조정이나 푸시/SSE 방식을 고려하세요. |
| 🟠 중간 | 로컬-서버 이중 저장 | 시나리오/리포트를 로컬에 먼저 저장하고 서버 전송 실패는 로그만 남깁니다. 오프라인 중 만든 데이터는 재동기화되지 않습니다. |
| 🟡 낮음 | 회원가입 화면 잔여 코드 | 역할 선택 위젯은 지웠지만 "계정 권한 역할 선택" 제목 텍스트와 `selectedRole` 변수, `register(role: ...)` 전달은 남아 있습니다. 제목을 지우고 정리하세요. |
| 🟡 낮음 | 순환 import | `config.dart`가 `login_view.dart`를 import하고 `login_view.dart`도 `config.dart`를 import합니다. Dart에서는 동작하지만 구조상 좋지 않습니다. |
| 🟡 낮음 | 이동 로직 중복 | `dashboard_view.dart`의 로그아웃 이동과 `config.dart`의 세션 해제 이동이 비슷한 코드를 각각 가지고 있습니다. |
| 🟡 낮음 | 파일 크기 | `dashboard_view.dart`(약 2,100줄), `data_service.dart`(약 900줄)가 커서 탭별 위젯/서비스 분리를 권장합니다. |
| 🟡 낮음 | 하드코딩 | 상황극 평가 기본 기준, 폴백 프롬프트, 매뉴얼 목록이 코드에 직접 들어 있습니다. |
| 🟡 낮음 | 미사용 패키지 | `speech_to_text`가 `pubspec.yaml`에 있으나 `lib/`에서 사용되지 않습니다. |