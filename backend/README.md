# Backend — KNOW-HOW (첫 근무 노트) API 서버

Flutter 앱(`lib/`)과 통신하는 **FastAPI** 백엔드입니다.
인증(JWT)·다중 기기 세션 제어, 훈련 리포트/시나리오/현장 사례 관리, 관리자 대시보드 API,
OpenAI 기반 상황극 대화·평가·시나리오 자동 생성, 매장 매뉴얼 **RAG 검색**, 매뉴얼 **PDF 미리보기**를 담당합니다.

---

## 1. 기술 스택

| 구분 | 사용 기술 |
| :--- | :--- |
| 프레임워크 | FastAPI, Uvicorn |
| DB / ORM | SQLAlchemy 2.0 — 기본 SQLite, `DATABASE_URL` 지정 시 PostgreSQL(Supabase) |
| 인증 | PyJWT(HS256), Passlib(bcrypt), `OAuth2PasswordBearer` |
| 설정 / 스키마 | Pydantic v2, pydantic-settings |
| AI | OpenAI `gpt-4o-mini`(대화·평가·생성), `text-embedding-3-small`(RAG 임베딩) |
| 문서 처리 | python-docx, ReportLab, (Windows) MS Word COM, (선택) LibreOffice |

---

## 2. 디렉터리 구조

```
backend/
├── app/
│   ├── main.py                     # 앱 엔트리: 라우터 등록, 시작 시 마이그레이션/시드/PDF 캐싱
│   ├── core/
│   │   ├── config.py               # 환경 변수 설정 (Settings)
│   │   ├── database.py             # 엔진/세션, ORM 모델, SQLite 자동 Fallback(옵션으로 끌 수 있음)
│   │   ├── openai_client.py        # OpenAI REST 동기 호출 헬퍼 (_call_openai_api_sync)
│   │   └── security.py             # 비밀번호 해싱, JWT 발급/검증, 권한 의존성
│   └── services/
│       ├── api/
│       │   ├── api_router.py       # /auth /users /scenarios /cases /admin
│       │   └── schemas.py          # Pydantic 요청/응답 스키마
│       ├── ai/
│       │   ├── ai_router.py        # /ai/chat /ai/evaluate /ai/generate-scenario /ai/search
│       │   └── rag_engine.py       # DOCX 청킹 + 하이브리드 벡터 검색
│       └── docs/
│           ├── docs_router.py      # /api/docs/preview/{id}, /api/docs/list
│           └── pdf_renderer.py     # DOCX → PDF 멀티 엔진 변환/캐시
├── doc/                            # 매장 매뉴얼 원본 (.docx, 01~10번 10종)
├── cache/docs/                     # 변환된 PDF 캐시
├── sql_app.db                      # 로컬 실행 시 생성되는 SQLite DB (git 추적 제외)
├── migrate_to_supabase.py          # SQLite → PostgreSQL(Supabase) 이전 스크립트
└── requirements.txt
```

---

## 3. 실행 방법

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# .env 작성 (아래 4번 참고)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Swagger UI: `http://localhost:8000/docs`
- 헬스체크: `GET /` (앱이 서버 연결 여부 확인에 사용)
- 서버 시작 시 콘솔에 실기기(Wi-Fi) / 안드로이드 에뮬레이터(`10.0.2.2`) / 로컬 접속 주소가 출력됩니다.

> `.env`는 `config.py`가 **현재 작업 디렉터리 기준**으로 읽으므로 반드시 `backend/`에서 실행하세요.

---

## 4. 환경 변수 (`backend/.env`)

| 변수 | 기본값 | 설명 |
| :--- | :--- | :--- |
| `SECRET_KEY` | `default_secret_key` | JWT 서명 키. 기본값이면 서버 시작 시 경고 로그 출력. **운영에서는 반드시 교체** (바꾸면 기존 로그인 토큰은 모두 무효화) |
| `ALGORITHM` | `HS256` | JWT 알고리즘 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | 토큰 유효 기간(24시간) |
| `DATABASE_URL` | `sqlite:///./sql_app.db` | `postgres://`, `postgresql://` 입력 시 `postgresql+psycopg2://`로 자동 변환 |
| `OPENAI_API_KEY` | `""` | OpenAI 호출용 키 (서버에서만 보관, 앱에는 노출되지 않음). 비어 있으면 AI 엔드포인트가 500 반환 |
| `ALLOWED_ORIGINS` | `*` | CORS 허용 오리진, 쉼표로 구분 (예: `https://a.com,https://b.com`) |
| `DB_FALLBACK_TO_SQLITE` | `true` | `DATABASE_URL` 접속 실패 시 SQLite로 전환할지 여부 |

### DB 접속 실패 시 동작
- `DB_FALLBACK_TO_SQLITE=true`(기본): 경고 배너를 출력하고 **로컬 SQLite로 자동 전환**합니다. 로컬 개발에는 편하지만, Render처럼 파일 시스템이 재배포마다 초기화되는 환경에서는 Supabase 접속 장애 시 빈 DB로 조용히 뜰 수 있습니다.
- `DB_FALLBACK_TO_SQLITE=false`: 전환하지 않고 예외를 발생시켜 서버가 기동에 실패합니다. **운영(Render + Supabase)에서는 `false` 권장.**

---

## 5. 서버 시작 시 동작 (`main.py`)

1. `Base.metadata.create_all` 로 테이블 생성
2. `migrate_db_schema()` — 기존 DB에 누락된 컬럼 자동 추가
   (`practice_reports.admin_comment/category/action_items`, `users.current_device_id/pending_device_id`, `scenarios.category`, `field_cases.category`)
3. `preload_all_pdf_caches()` — 매뉴얼 PDF 사전 변환
4. 시드 데이터 생성
    - **모든 유저의 `current_device_id`를 NULL로 초기화** (서버 재시작 시 기기 세션 리셋)
    - 테스트 계정, 기본 카테고리 6종
    - `SECRET_KEY`가 기본값이면 보안 경고 로그 출력
    - `assets/data/scenarios.json`, `assets/data/references.json` 이 존재하면 시나리오/공식 근거 시드

### 테스트 계정 (자동 생성)

| 구분 | ID(`email` 필드) | 비밀번호 | 이름 | role |
| :--- | :--- | :--- | :--- | :--- |
| 일반 유저 | `user` | `user123` | 수습 알바생 | `user` |
| 관리자 | `admin` | `admin123` | 매장 점주(관리자) | `admin` |

기본 카테고리: `음료/메뉴`, `고객 서비스`, `안전/비상대응`, `위생/식품안전`, `POS/금전정산`, `시설/장비관리`

---

## 6. 데이터 모델 (`core/database.py`)

| 테이블 | 모델 | 주요 컬럼 |
| :--- | :--- | :--- |
| `users` | `User` | `email`(unique), `hashed_password`, `name`, `role`(`user`/`admin`), `total_sessions`, `average_score`, `weakness_categories`(JSON), `current_device_id`, `pending_device_id` |
| `practice_reports` | `PracticeReportModel` | `user_id`(FK), `scenario_id/title`, `category`, `industry`, `date_time`, `score`, `feedback`, `admin_comment`, `dialogue_history`(JSON), `action_items`(JSON) |
| `scenarios` | `ScenarioModel` | `id`(str PK), `category`, `title`, `situation`, `expected_actions`, `linked_rules`, `reference_codes`(JSON), `is_published` |
| `field_cases` | `FieldCaseModel` | `author_id/name`, `category`, `title`, `situation`, `response_details`, `status`(`pending`/`approved`), `is_converted_to_scenario` |
| `references` | `ReferenceModel` | `code`(unique), `name`, `kind`, `scope`, `url` |
| `categories` | `CategoryModel` | `name`(unique) |

`User → PracticeReportModel` 은 `cascade="all, delete-orphan"` 이므로 유저를 삭제하면 리포트도 함께 삭제됩니다.

---

## 7. 인증과 기기 세션

- **JWT**: 로그인 시 `{sub: email, role}` 페이로드로 발급, 이후 `Authorization: Bearer <token>`.
- **권한 의존성**: `get_current_user`(로그인 필요), `get_current_admin_user`(`role == "admin"` 아니면 403).
- **단일 기기 로그인 제어**
    1. 로그인 요청에 `device_id` 포함. 이미 다른 기기가 로그인 중이면 `force=false` 일 때 **409**.
    2. 앱이 `force=true` 로 재요청하면 `current_device_id` 를 새 기기로 교체.
    3. 기존 기기는 `GET /users/me?device_id=...` 호출 시 **409**를 받고 자동 로그아웃됩니다 (앱이 4초 간격으로 점검).

---

## 8. API 엔드포인트

표기: 🔓 공개 / 🔑 로그인 필요 / 👑 관리자 전용

### 인증 `/auth`
| Method | Path | 권한 | 설명 |
| :--- | :--- | :--- | :--- |
| POST | `/auth/register` | 🔓 | 회원가입 (중복 시 400). **role은 항상 `user`로 저장**되며 요청의 `role` 값은 무시됩니다 |
| POST | `/auth/login` | 🔓 | JWT 발급, 다른 기기 로그인 중이면 409 |
| POST | `/auth/logout` | 🔑 | 기기 세션 해제 |

### 유저 `/users`
| Method | Path | 권한 | 설명 |
| :--- | :--- | :--- | :--- |
| GET | `/users/me` | 🔑 | 내 프로필 (`?device_id=`로 중복 로그인 검사) |
| PUT | `/users/me` | 🔑 | 내 이름 변경 (`{"name": "..."}`, 빈 값이면 변경 없이 현재 프로필 반환) |
| POST | `/users/me/reports` | 🔑 | 훈련 결과 저장(`category` 포함, 비어 있으면 "고객 서비스") → `total_sessions`, `average_score` 재계산, 80점 미만이면 `weakness_categories`에 시나리오 제목 추가 |
| GET | `/users/me/reports` | 🔑 | 내 리포트 목록 (최신순) |

### 시나리오 / 카테고리 / 공식 근거 `/scenarios`
| Method | Path | 권한 | 설명 |
| :--- | :--- | :--- | :--- |
| GET | `/scenarios` | 🔓 | 전체 시나리오 |
| POST | `/scenarios` | 👑 | 시나리오 생성 |
| PUT | `/scenarios/{id}` | 👑 | 수정 (없으면 생성: upsert) |
| DELETE | `/scenarios/{id}` | 👑 | 삭제 |
| GET | `/scenarios/references` | 🔓 | 공식 근거/법령 목록 |
| GET | `/scenarios/categories` | 🔓 | 카테고리 목록 |
| POST | `/scenarios/categories` | 👑 | 카테고리 추가 (중복이면 기존 반환) |
| DELETE | `/scenarios/categories/{name}` | 👑 | 카테고리 삭제 |

### 현장 사례 `/cases`
| Method | Path | 권한 | 설명 |
| :--- | :--- | :--- | :--- |
| GET | `/cases` | 🔑 | 관리자는 전체, 일반 유저는 본인 작성분만 |
| POST | `/cases` | 🔑 | 사례 등록 (`status=pending`), 요청 필드명은 `responseDetails` 별칭 |
| DELETE | `/cases/{id}` | 🔑 | 관리자 또는 작성자 본인만 |
| PUT | `/cases/{id}/convert` | 👑 | `approved` + `is_converted_to_scenario=true` 로 마킹 |

### 관리자 `/admin`
| Method | Path | 설명 |
| :--- | :--- | :--- |
| GET | `/admin/users` | 전체 유저 목록 |
| GET | `/admin/users/{user_id}/reports` | 특정 유저의 리포트 |
| DELETE | `/admin/users/{user_id}` | 유저 삭제 (본인 계정 삭제 불가) |
| PUT | `/admin/reports/{report_id}/comment` | 점주 코멘트 등록/수정 |
| DELETE | `/admin/reports/{report_id}` | 리포트 삭제 + 유저 통계(횟수/평균/취약 항목) 재계산 |

### AI `/ai` (🔑 로그인 필요)
| Method | Path | 설명 |
| :--- | :--- | :--- |
| POST | `/ai/chat` | 상황극 고객 응답. JSON 모드로 `{reply, status: ongoing/success/failure}` 반환 |
| POST | `/ai/evaluate` | 대화 기록 + 필수 대응 조치(`criteria`)로 `{score, feedback, action_items[{item, completed, reason}]}` 평가 |
| POST | `/ai/generate-scenario` | Function Calling으로 `{category, title, situation, action_items, recommended_docs}` 시나리오 초안 생성 |
| POST | `/ai/search` | 매뉴얼 + 시나리오 RAG 질의응답 → `{answer, references, related_scenario_ids}` |

### 문서 `/api/docs`
| Method | Path | 권한 | 설명 |
| :--- | :--- | :--- | :--- |
| GET | `/api/docs/preview/{doc_id}` | 🔑 | 매뉴얼 PDF 반환 (원본이 더 최신이면 재변환) |
| GET | `/api/docs/list` | 🔓 | 매뉴얼 목록/메타데이터 |

### 기타
`GET /` — 서버 상태 확인

### 관리자 계정 생성
회원가입으로는 관리자를 만들 수 없습니다. 관리자는 시드 계정(`admin`)을 쓰거나, DB에서 해당 유저의 `role`을 `admin`으로 직접 변경해야 합니다.

---

## 9. RAG 검색 파이프라인 (`rag_engine.py`)

```
backend/doc/*.docx ─┐
                    ├─ 청킹 ─ 임베딩(text-embedding-3-small) ─ InMemoryVectorStore
DB scenarios ───────┘
                              질의 → 키워드 확장 → 임베딩 → 점수 = 0.7×코사인 + 0.3×키워드
                                                     └ 상위 6건 → GPT 답변 + references + 연관 시나리오
```

- **DOCX 청킹**: `word/document.xml`을 직접 파싱해 단락 추출 → 번호로 시작하는 줄을 섹션 제목으로 보고, 본문이 약 140자 이상 쌓이면 청크 분리. 청크 ID는 `{문서ID}_{번호}`.
- **시나리오 인덱싱**: DB의 모든 시나리오를 `scenario_{id}` 문서로 함께 색인.
- **쿼리 확장**: `서비스`, `환불`, `위생`, `POS`, `마감` 등 도메인 키워드를 동의어로 확장.
- **인메모리 저장소**: 서버 프로세스 메모리에 보관되며, 문서 수가 바뀌면 재색인합니다. 첫 `/ai/search` 호출 시 임베딩이 생성됩니다.
- 응답의 `references[].url` 은 `/api/docs/preview/{문서ID}` 로 연결되어 앱에서 PDF를 바로 열 수 있습니다.

---

## 10. PDF 변환 파이프라인 (`pdf_renderer.py`)

변환 우선순위: **① MS Word COM(Windows) → ② ReportLab → ③ LibreOffice(headless)**

- 원본 폴더: `backend/doc/` (비어 있으면 `../assets/doc/`)
- 캐시: `backend/cache/docs/{이름}.pdf`. PDF가 DOCX보다 새롭고 2KB 초과면 재변환하지 않습니다.
- 서버 시작 시 전체 사전 변환, 미리보기 요청 시 누락/오래된 파일만 변환.

---

## 11. 매장 매뉴얼 문서 (`backend/doc/`)

`01_운영총칙` · `02_근무_및_인사규정` · `03_개점_및_마감_절차` · `04_고객응대_및_서비스` · `05_음료_및_메뉴_제조기준` · `06_위생_및_식품안전` · `07_재고_발주_검수` · `08_금전_POS_정산` · `09_시설_장비_관리` · `10_안전_및_비상대응`

문서를 추가/수정하면 서버 재시작(또는 미리보기 요청) 시 PDF가 갱신되고, RAG 인덱스에도 반영됩니다.

---

## 12. Supabase(PostgreSQL) 이전

`migrate_to_supabase.py` 는 로컬 `sql_app.db` 데이터를 `DATABASE_URL` 이 가리키는 PostgreSQL로 옮기는 스크립트입니다.
`.env`에 Supabase 주소를 설정한 뒤 실행합니다. 이 스크립트는 `backend/sql_app.db`가 로컬에 있어야 동작하며, 해당 파일은 git에서 제외되어 있으므로 로컬에서 직접 보유한 DB 기준입니다.

> **운영 참고**: 현재 운영은 Render + Supabase 조합입니다. `DATABASE_URL`이 `postgresql+psycopg://` 형태일 수 있어 `requirements.txt`의 `psycopg[binary]`는 제거하지 마세요.

---

## 13. 코드 점검 이력과 남은 이슈

### 해결된 항목 (최신 `main` 기준)
임시 SQLite 환경에서 `import app.main`, 서버 기동, 로그인, `PUT /users/me`, 가입 시 role 고정, 키 없는 `/ai/chat`의 500 응답을 실제로 확인했습니다. OpenAI 실호출과 Supabase 연결은 검증하지 못했습니다.

| 항목 | 처리 내용 |
| :--- | :--- |
| `_call_openai_api_sync` 미정의 | `core/openai_client.py`로 복원 (이전 커밋의 urllib 구현 그대로), `ai_router.py`/`rag_engine.py` import 경로 수정 |
| `ai_router.py` import 누락 | `BaseModel`, `List`, `Optional` 추가 |
| 회원가입 admin 자가 부여 | 서버에서 role을 `user`로 고정, 앱의 역할 선택 UI도 제거 |
| 리포트 `category` 미저장 | 저장하도록 수정 |
| `migrate_to_supabase.py` 경로 | `app.core.config`, `app.core.database` 로 수정 (실행은 하지 않음) |
| CORS / SECRET_KEY | `ALLOWED_ORIGINS` 설정 추가(기본 `*`), 기본 SECRET_KEY 경고 로그 |
| SQLite 파일 커밋 | `.gitignore`에 `*.db` 등 추가, `sql_app.db` 추적 해제 (과거 커밋 히스토리에는 파일이 남아 있음) |
| DB Fallback | 경고 배너 + `DB_FALLBACK_TO_SQLITE` 옵션 추가 |

### 남은 이슈

| 우선순위 | 항목 | 내용 |
| :--- | :--- | :--- |
| 🟠 중간 | 과거 히스토리의 DB 파일 | 추적은 해제됐지만 이전 커밋에 `sql_app.db`(테스트 계정 해시 포함)가 남아 있습니다. 민감 데이터가 있었다면 히스토리 정리를 검토하세요. |
| 🟠 중간 | OpenAI 오류 본문 노출 | `openai_client.py`가 OpenAI의 오류 본문을 `detail`에 그대로 담아 앱에 반환하고, OpenAI의 상태 코드(401 등)도 그대로 전달합니다. 클라이언트에는 일반화된 메시지만 주고 상세 내용은 서버 로그에만 남기는 것을 권장합니다. |
| 🟠 중간 | 운영 설정 | Render에서 `SECRET_KEY`를 고정값으로 설정하고, `DB_FALLBACK_TO_SQLITE=false`로 두는 것을 권장합니다. |
| 🟠 중간 | 시드 데이터 파일 부재 | `main.py`가 `assets/data/*.json` 을 읽지만 저장소에 `assets/` 폴더가 없어 시나리오/근거 시드가 건너뜁니다. 시나리오는 관리자가 앱에서 추가해야 합니다. |
| 🟡 낮음 | `GET /scenarios` 등 공개 | 시나리오·카테고리·공식 근거 조회와 `/api/docs/list` 는 인증 없이 호출됩니다. 의도된 동작인지 확인하세요. |
| 🟡 낮음 | `convert` 동작 | `/cases/{id}/convert` 는 상태만 마킹하며 시나리오를 실제로 생성하지는 않습니다(앱이 별도로 `POST /scenarios` 호출). |
| 🟡 낮음 | 로컬 DB 이전 도구 | 이전 스크립트는 로컬 `sql_app.db`가 있어야 하는데 이제 저장소에 포함되지 않습니다. 필요하면 로컬 DB를 별도 보관하세요. |