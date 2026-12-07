"""
===============================================================================
[모듈 개요] FastAPI 애플리케이션 엔트리포인트 및 구동 모듈 (main.py)
===============================================================================

1. 주요 역할:
   - 모듈화된 백엔드 서비스 라우터(API, AI, Docs)를 등록하고 FastAPI 앱을 실행합니다.
   - 서버 시동(Startup) 이벤트 시 DB 스키마 마이그레이션, PDF 미리보기 사전 캐싱,
     기본 시드 데이터(관리자/유저/카테고리/시나리오/법령) 자동 생성을 처리합니다.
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

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal, User, ScenarioModel, ReferenceModel, CategoryModel
from app.core.security import get_password_hash
from app.services.api.api_router import router as api_router
from app.services.ai.ai_router import router as ai_router
from app.services.docs.docs_router import router as docs_router
from app.services.docs.pdf_renderer import preload_all_pdf_caches

# DB 테이블 생성
Base.metadata.create_all(bind=engine)

# FastAPI 앱 생성
app = FastAPI(
    title="KNOW-HOW - AI 상황극 훈련 앱 API Server",
    version="1.0.0",
    description="KNOW-HOW Flutter 앱 통신을 위한 FastAPI 백엔드 서버"
)

# CORS 미들웨어 구성
allowed_origins_list = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]
if not allowed_origins_list:
    allowed_origins_list = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 주요 비즈니스 서비스 라우터 등록
app.include_router(api_router)
app.include_router(ai_router)
app.include_router(docs_router)


def get_active_local_ip() -> str:
    """현재 PC의 실시간 IPv4 주소 자동 감지"""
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
    """Cross-Database 스키마 자동 마이그레이션"""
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
    print("🚀 KNOW-HOW 백엔드 API 서버가 활성화되었습니다!")
    print(f"📱 실기기(스마트폰 Wi-Fi/AP) 접속 주소: http://{active_ip}:8000")
    print(f"💻 안드로이드 에뮬레이터 접속 주소:   http://10.0.2.2:8000")
    print(f"🖥️ PC 로컬 웹/데스크톱 접속 주소:      http://localhost:8000")
    print("=" * 65 + "\n")

    if settings.SECRET_KEY == "default_secret_key":
        print("⚠️ [보안 경고] SECRET_KEY가 기본값('default_secret_key')으로 설정되어 있습니다. 프로덕션 환경에서는 환경변수 SECRET_KEY를 설정하세요.")

    migrate_db_schema()
    preload_all_pdf_caches()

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
        "message": "KNOW-HOW AI 상황극 훈련 백엔드 API 서버가 정상 실행 중입니다.",
        "docs_url": "/docs"
    }


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
