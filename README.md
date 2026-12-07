# KNOW-HOW (첫 근무 노트)

신입 매장 아르바이트생이 **AI 고객과 상황극으로 응대를 연습**하고, 점수와 피드백 리포트를 받으며, 매장 운영 매뉴얼을 **AI에게 물어볼 수 있는** 모바일 앱입니다.
점주(관리자)는 훈련 시나리오와 현장 사례를 관리하고, 수습생의 훈련 결과를 확인해 코멘트를 남길 수 있습니다.

| 구성 | 기술 | 위치 |
| :--- | :--- | :--- |
| 모바일 앱 | Flutter, Riverpod | [`lib/`](lib/README.md) |
| API 서버 | FastAPI, SQLAlchemy, JWT | [`backend/`](backend/README.md) |
| AI | OpenAI `gpt-4o-mini`, `text-embedding-3-small` | 서버가 프록시 (앱에 API 키 없음) |
| DB | SQLite(로컬) / PostgreSQL·Supabase(운영) | `DATABASE_URL` 로 전환 |
| 배포 | Render (git push 시 자동 배포) | — |

---

## 1. 주요 기능

### 수습생
- **AI 상황극 훈련** : 시나리오를 고르면 AI가 불만 고객·급한 손님 역할로 대화합니다. 최대 4턴이며 AI 응답은 음성(TTS)으로도 재생됩니다.
- **자동 평가 리포트** : 시나리오별 *필수 대응 조치*를 얼마나 이행했는지 항목별로 판정하고, 100점 만점 점수와 피드백을 제공합니다.
- **성장 확인** : 점수 추이 그래프, 카테고리별 평균 점수, 80점 미만 시나리오 모음, 점주 코멘트.
- **AI 매뉴얼 검색(RAG)** : "환불은 어떻게 처리해?" 같은 질문에 매장 매뉴얼과 훈련 시나리오를 근거로 답하고, 근거 문서(PDF)와 연관 시나리오로 바로 이동할 수 있습니다.
- **운영 규칙 열람** : 매뉴얼 10종을 PDF로 열람.
- **현장 사례 등록** : 실제 겪은 상황을 점주에게 제안.

### 점주(관리자)
- **시나리오 관리** : 생성·수정·삭제·공개 여부, 업무 카테고리 관리.
- **AI 시나리오 자동 작성** : 현장 사례 텍스트를 입력하면 카테고리·제목·상황·필수 대응 조치·연관 매뉴얼 초안을 생성.
- **현장 사례 검토** : 수습생이 올린 사례를 확인하고 시나리오로 변환.
- **수습생 관리** : 훈련 이력 열람, 리포트에 코멘트, 리포트·계정 삭제.

### 계정/보안
- JWT 로그인, **한 계정 한 기기** 제어(다른 기기 로그인 시 기존 기기 자동 로그아웃).
- 회원가입은 항상 수습생 계정으로 생성되며, 관리자 권한은 DB에서만 부여합니다.

---

## 2. 시스템 구조

```
┌───────────────────────┐        HTTPS (JWT)         ┌────────────────────────────┐
│  Flutter 앱 (lib/)     │ ─────────────────────────▶ │  FastAPI 서버 (backend/)    │
│  - 상황극 / 리포트      │                            │  /auth /users /scenarios    │
│  - 매뉴얼 PDF 뷰어      │ ◀───────────────────────── │  /cases /admin /ai /api/docs│
│  - TTS, 로컬 캐시       │                            └──────┬──────────┬──────────┘
└───────────────────────┘                                    │          │
                                                              ▼          ▼
                                                    PostgreSQL     OpenAI API
                                                    (Supabase)     chat / embeddings
                                                              ▲
                                      backend/doc/*.docx ─────┘ (RAG 색인, PDF 변환)
```

### 훈련 한 세션의 흐름
1. 앱이 시나리오(상황·필수 대응 조치)로 **고객 페르소나 프롬프트**를 만들어 `POST /ai/chat` 호출
2. AI 고객과 최대 4턴 대화 (`success`/`failure` 상태가 오면 조기 종료)
3. `POST /ai/evaluate` 로 대화 기록과 필수 조치 목록을 보내 **항목별 완수 여부·점수·피드백** 수신
4. 리포트를 로컬에 저장하고 `POST /users/me/reports` 로 서버에 저장 → 서버가 횟수·평균·취약 항목 갱신
5. 점주가 리포트에 코멘트를 남기면 수습생 앱에 표시

---

## 3. 저장소 구조

```
.
├── lib/                 # Flutter 앱 소스          → lib/README.md
├── backend/             # FastAPI 서버              → backend/README.md
│   ├── app/             #   서버 코드 (core / services)
│   ├── doc/             #   매장 매뉴얼 원본 .docx (10종)
│   └── cache/docs/      #   변환된 PDF 캐시
├── android/ ios/        # 플랫폼 설정 (앱 이름 KNOW-HOW)
├── pubspec.yaml         # Flutter 의존성
└── requirements.txt     # (backend/requirements.txt 와 동일 내용)
```

---

## 4. 빠른 시작

### 4.1 서버 (로컬)
```bash
cd backend
python -m venv venv
source venv/bin/activate            # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# backend/.env 작성
#   OPENAI_API_KEY=sk-...
#   SECRET_KEY=임의의-긴-문자열
#   (선택) DATABASE_URL=...   비우면 로컬 SQLite 사용

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- API 문서: `http://localhost:8000/docs`
- `.env`는 현재 디렉터리 기준으로 읽으므로 반드시 `backend/`에서 실행하세요.
- 처음 실행하면 테스트 계정과 기본 카테고리가 자동 생성됩니다.

### 4.2 앱
```bash
flutter pub get
flutter run
```
- 기본 서버 주소는 배포 서버(Render)입니다. 로컬 서버를 쓰려면 **로그인 화면의 서버 설정**에서 URL을 입력하세요.

| 실행 환경 | 서버 주소 |
| :--- | :--- |
| 안드로이드 에뮬레이터 | `http://10.0.2.2:8000` |
| 실기기 (같은 Wi-Fi) | 서버 콘솔에 출력되는 `http://<PC-IP>:8000` |
| iOS 시뮬레이터 | `http://localhost:8000` |

### 4.3 테스트 계정
| 구분 | ID | 비밀번호 |
| :--- | :--- | :--- |
| 수습생 | `user` | `user123` |
| 점주(관리자) | `admin` | `admin123` |

로그인 화면의 "테스트 로그인" 버튼은 **디버그 빌드에서만** 보입니다. 운영 DB에서는 이 계정의 비밀번호를 반드시 변경하거나 계정을 삭제하세요.

---

## 5. 환경 변수 (서버)

| 변수 | 기본값 | 설명 |
| :--- | :--- | :--- |
| `OPENAI_API_KEY` | (없음) | AI 기능 필수. 없으면 `/ai/*` 가 500 |
| `SECRET_KEY` | `default_secret_key` | JWT 서명 키. 운영에서는 반드시 고정값 설정 |
| `DATABASE_URL` | `sqlite:///./sql_app.db` | PostgreSQL 주소 지정 시 자동 전환 |
| `DB_FALLBACK_TO_SQLITE` | `true` | DB 접속 실패 시 SQLite로 전환할지 여부 (운영은 `false` 권장) |
| `ALLOWED_ORIGINS` | `*` | CORS 허용 오리진 (쉼표 구분) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | 토큰 유효 시간(분) |

자세한 내용은 [backend/README.md](backend/README.md)를 참고하세요.

---

## 6. 배포 (Render + Supabase)

- `main` 브랜치에 push 하면 Render가 **자동으로 배포**합니다. 배포 중 오류가 나면 이전 버전이 계속 운영될 수 있으니 Render 로그에서 기동 성공 여부를 확인하세요.
- 운영 DB는 Supabase(PostgreSQL)이며, Render의 환경 변수 `DATABASE_URL`로 연결합니다.
- 권장 Render 환경 변수 : `OPENAI_API_KEY`, `SECRET_KEY`(고정값), `DATABASE_URL`, `DB_FALLBACK_TO_SQLITE=false`
- 서버 시작 명령은 `uvicorn app.main:app --host 0.0.0.0 --port $PORT` 형태이며, 루트 디렉터리를 `backend`로 두는지 저장소 루트로 두는지에 따라 설정이 달라집니다. (정확한 값은 Render 대시보드에서 확인하세요.)
- 무료 플랜이라면 유휴 후 첫 요청이 느릴 수 있습니다. 앱이 `GET /` 로 서버 상태를 확인합니다.
- `requirements.txt`의 `psycopg[binary]`와 `psycopg2-binary`는 `DATABASE_URL` 형식에 따라 필요하므로 함부로 제거하지 마세요.

---

## 7. 알아 둘 점

- **시드 데이터** : 서버와 앱이 `assets/data/scenarios.json`, `references.json`을 읽도록 되어 있지만 저장소에는 `assets/` 폴더가 없습니다. 파일이 없으면 시나리오는 비어 있는 상태로 시작하며, 관리자가 앱에서 추가하거나 AI 자동 작성 기능으로 만들 수 있습니다.
- **마이크 권한** : Android/iOS 설정에는 마이크·음성 인식 권한이 선언돼 있지만, 현재 코드는 음성 입력을 쓰지 않고 TTS(읽어주기)만 사용합니다.
- **매뉴얼 문서** : `backend/doc/`의 `.docx`를 바꾸면 서버 재시작 시 PDF와 RAG 색인이 갱신됩니다.
- **앱 이름** : 화면에 표시되는 이름은 `KNOW-HOW`, 패키지 이름은 `mp_proto`(`com.example.mp_proto`)입니다.
- **알려진 이슈와 개선 후보** 는 각 폴더 README 마지막 장에 정리돼 있습니다.

---

## 8. 문서

| 문서 | 내용 |
| :--- | :--- |
| [backend/README.md](backend/README.md) | 서버 구조, 환경 변수, 데이터 모델, 전체 API, RAG·PDF 파이프라인, 점검 이력 |
| [lib/README.md](lib/README.md) | 앱 구조, 화면 흐름, 서비스/뷰모델, 권한별 기능, 점검 이력 |