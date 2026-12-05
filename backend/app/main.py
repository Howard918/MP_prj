"""
===============================================================================
[모듈 개요] FastAPI 애플리케이션 엔트리포인트 및 구동 모듈 (main.py)
===============================================================================

1. 주요 역할:
   - FastAPI 서비스 애플리케이션 초기화, CORS 미들웨어 구성 및 AP 라우터 연결을 총괄합니다.
   - 서버 기동(Startup) 이벤트 시 DB 스키마 마이그레이션, PDF 미리보기 사전 캐싱,
     기본 시드 데이터(관리자/유저/카테고리/시나리오/법령) 자동 생성을 처리합니다.

2. 서버 시동 및 초기화 처리 단계 (Startup Lifecycle Steps):
   [FastAPI 서버 구동 시작]
         │
         ├─► (1단계) 활성 네트워크 IP 자동 탐색 (get_active_local_ip)
         ├─► (2단계) Cross-Database 멀티 DB 스키마 자동 마이그레이션 (migrate_db_schema)
         ├─► (3단계) DOCX 매뉴얼 고해상도 PDF 사전 캐싱 (docs.preload_all_pdf_caches)
         ├─► (4단계) 재구동 시 고스트 디바이스 세션 세척 (UPDATE users SET current_device_id = NULL)
         └─► (5단계) 기본 관리자/수습생 계정 및 시나리오/법령/카테고리 초기 시드 데이터 적재
===============================================================================
"""

import sys
import os
import uvicorn
import socket
import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text, inspect

# 백엔드 모듈 경로 시스템 등록
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.database import engine, Base, SessionLocal
from app.models import User, ScenarioModel, ReferenceModel, CategoryModel
from app.security import get_password_hash
from app.routers import auth, users, admin, scenarios, cases, ai, docs

# DB 테이블 생성
Base.metadata.create_all(bind=engine)

# FastAPI 앱 생성
app = FastAPI(
    title="첫 근무 노트 - AI 상황극 훈련 앱 API Server",
    version="1.0.0",
    description="Flutter 앱 통신을 위한 FastAPI 백엔드 서버"
)

# CORS 미들웨어 구성
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 라우터 그룹 모듈 등록
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin.router)
app.include_router(scenarios.router)
app.include_router(cases.router)
app.include_router(ai.router)
app.include_router(docs.router)


def get_active_local_ip() -> str:
    """
    현재 PC가 연결된 활성 Wi-Fi/AP 네트워크의 실시간 IPv4 주소를 자동 감지합니다.
    """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def migrate_db_schema():
    """
    Cross-Database 스키마 자동 마이그레이션 (SQLite & PostgreSQL 호환)
    """
    db: Session = SessionLocal()
    try:
        inspector = inspect(engine)

        if inspector.has_table("practice_reports"):
            pr_columns = [col["name"] for col in inspector.get_columns("practice_reports")]
            if "admin_comment" not in pr_columns:
                db.execute(text("ALTER TABLE practice_reports ADD COLUMN admin_comment TEXT"))
                db.commit()
            if "category" not in pr_columns:
                db.execute(text("ALTER TABLE practice_reports ADD COLUMN category TEXT"))
                db.commit()
            if "action_items" not in pr_columns:
                db.execute(text("ALTER TABLE practice_reports ADD COLUMN action_items TEXT"))
                db.commit()

        if inspector.has_table("users"):
            user_columns = [col["name"] for col in inspector.get_columns("users")]
            if "current_device_id" not in user_columns:
                db.execute(text("ALTER TABLE users ADD COLUMN current_device_id TEXT"))
                db.commit()
            if "pending_device_id" not in user_columns:
                db.execute(text("ALTER TABLE users ADD COLUMN pending_device_id TEXT"))
                db.commit()

        if inspector.has_table("scenarios"):
            sc_columns = [col["name"] for col in inspector.get_columns("scenarios")]
            if "category" not in sc_columns:
                db.execute(text("ALTER TABLE scenarios ADD COLUMN category TEXT"))
                db.commit()

        if inspector.has_table("field_cases"):
            fc_columns = [col["name"] for col in inspector.get_columns("field_cases")]
            if "category" not in fc_columns:
                db.execute(text("ALTER TABLE field_cases ADD COLUMN category TEXT"))
                db.commit()

    except Exception as e:
        print(f"DB Migration Note: {e}")
    finally:
        db.close()


@app.on_event("startup")
def seed_initial_data():
    active_ip = get_active_local_ip()

    print("\n" + "=" * 65)
    print("🚀 첫 근무 노트 백엔드 API 서버가 활성화되었습니다!")
    print(f"📱 실기기(스마트폰 Wi-Fi/AP) 접속 주소: http://{active_ip}:8000")
    print(f"💻 안드로이드 에뮬레이터 접속 주소:   http://10.0.2.2:8000")
    print(f"🖥️ PC 로컬 웹/데스크톱 접속 주소:      http://localhost:8000")
    print("=" * 65 + "\n")

    migrate_db_schema()
    docs.preload_all_pdf_caches()

    db: Session = SessionLocal()
    try:
        try:
            db.execute(text("UPDATE users SET current_device_id = NULL"))
            db.commit()
        except Exception:
            pass

        if not db.query(User).filter(User.email == "admin").first():
            db.add(User(
                email="admin",
                hashed_password=get_password_hash("admin123"),
                name="매장 점주(관리자)",
                role="admin",
                total_sessions=0,
                weakness_categories=[],
                average_score=0.0
            ))

        if not db.query(User).filter(User.email == "user").first():
            db.add(User(
                email="user",
                hashed_password=get_password_hash("user123"),
                name="수습 알바생",
                role="user",
                total_sessions=0,
                weakness_categories=[],
                average_score=0.0
            ))
        db.commit()

        default_cats = ['음료/메뉴', '고객 서비스', '안전/비상대응', '위생/식품안전', 'POS/금전정산', '시설/장비관리']
        for cat_name in default_cats:
            if not db.query(CategoryModel).filter(CategoryModel.name == cat_name).first():
                db.add(CategoryModel(name=cat_name))
        db.commit()

        category_mapping = {
            'c-01': '음료/메뉴', 'c-02': '음료/메뉴', 'r-01': '음료/메뉴', 'cafe_out_of_stock_01': '음료/메뉴',
            'c-03': '위생/식품안전', 'cv-02': '위생/식품안전', 'r-02': '위생/식품안전', 'r-03': '위생/식품안전', 'store_expired_01': '위생/식품안전',
            'c-04': '고객 서비스', 'cv-01': '고객 서비스', 'cv-04': '고객 서비스', 'r-05': '고객 서비스',
            'cv-05': '안전/비상대응', 'r-04': '안전/비상대응',
            'c-05': '시설/장비관리',
            'cv-03': 'POS/금전정산'
        }

        json_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "data", "scenarios.json"))
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    sc_data = json.load(f)
                for sc in sc_data:
                    existing = db.query(ScenarioModel).filter(ScenarioModel.id == sc["id"]).first()
                    cat = category_mapping.get(sc["id"], "고객 서비스")
                    if not existing:
                        db.add(ScenarioModel(
                            id=sc["id"],
                            category=cat,
                            industry="매장 운영",
                            title=sc.get("title", ""),
                            situation=sc.get("situation", ""),
                            expected_actions=sc.get("expectedActions", ""),
                            linked_rules=sc.get("linkedRules", ""),
                            reference_codes=sc.get("referenceCodes", []),
                            is_published=sc.get("isPublished", True)
                        ))
                    elif not existing.category:
                        existing.category = cat
                        db.add(existing)
                db.commit()
            except Exception as e:
                print(f"시나리오 시드 로드 예외: {e}")

        ref_json_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "data", "references.json"))
        if os.path.exists(ref_json_path):
            try:
                with open(ref_json_path, "r", encoding="utf-8") as f:
                    ref_data = json.load(f)
                for rf in ref_data:
                    existing = db.query(ReferenceModel).filter(ReferenceModel.code == rf["code"]).first()
                    if not existing:
                        db.add(ReferenceModel(
                            code=rf["code"],
                            name=rf.get("name", ""),
                            kind=rf.get("kind", ""),
                            scope=rf.get("scope", ""),
                            url=rf.get("url", "")
                        ))
                db.commit()
            except Exception as e:
                print(f"레퍼런스 시드 로드 예외: {e}")

        db.commit()
    finally:
        db.close()


@app.get("/", tags=["Health"])
def root():
    return {
        "message": "첫 근무 노트 AI 상황극 훈련 백엔드 API 서버가 정상 실행 중입니다.",
        "docs_url": "/docs"
    }


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
