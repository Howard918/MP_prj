"""
===============================================================================
[코어 인프라 모듈] 데이터베이스 연결, 세션 생성 및 ORM 모델 정의 (database.py)
===============================================================================

1. 주요 역할:
   - SQLAlchemy ORM 커넥션 엔진, 세션 팩토리(SessionLocal) 및 Base 모델 선언을 관리합니다.
   - PostgreSQL/SQLite DB 연결 및 접속 실패 시 SQLite로의 고가용성 자동 안전 전환(Fallback)을 제공합니다.
   - User, PracticeReportModel, ScenarioModel, FieldCaseModel, ReferenceModel, CategoryModel ORM 테이블 엔티티를 정의합니다.
===============================================================================
"""

from sqlalchemy import create_engine, text, Column, Integer, String, Float, JSON, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from datetime import datetime
from .config import settings

# 1. DB 접속 URL 프로토콜 정문화 (PostgreSQL/SQLite 호환)
db_url = settings.DATABASE_URL
if db_url:
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif db_url.startswith("postgresql://") and not db_url.startswith("postgresql+"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

connect_args = {"check_same_thread": False} if "sqlite" in db_url else {}

# 2. DB 커넥션 엔진 생성 및 접속 예외 처리
try:
    engine = create_engine(
        db_url,
        connect_args=connect_args,
        pool_pre_ping=True
    )
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    print(f"Database connected successfully using: {db_url.split('@')[-1] if '@' in db_url else db_url}")
except Exception as e:
    if not settings.DB_FALLBACK_TO_SQLITE:
        print(f"❌ [DB 접속 오류] DATABASE_URL 연결에 실패하였으며, DB_FALLBACK_TO_SQLITE=false 설정에 따라 예외를 발생시킵니다: {e}")
        raise e
    print("=" * 70)
    print(f"⚠️ [데이터베이스 경고] 지정된 DATABASE_URL 접속 실패 ({e}).")
    print("⚠️ DB_FALLBACK_TO_SQLITE=true 설정에 따라 로컬 SQLite DB(sqlite:///./sql_app.db)로 임시 안전 전환합니다!")
    print("=" * 70)
    db_url = "sqlite:///./sql_app.db"
    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False}
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI 의존성 주입(Dependency Injection)용 DB 세션 제너레이터"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# =============================================================================
# [SQLAlchemy ORM 테이블 엔티티 정의]
# =============================================================================

class User(Base):
    """사용자(수습 알바생 및 점주/관리자) 테이블"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, default="user", nullable=False)
    total_sessions = Column(Integer, default=0, nullable=False)
    weakness_categories = Column(JSON, default=list, nullable=True)
    average_score = Column(Float, default=0.0, nullable=False)
    current_device_id = Column(String, nullable=True)
    pending_device_id = Column(String, nullable=True)

    reports = relationship("PracticeReportModel", back_populates="user", cascade="all, delete-orphan")


class PracticeReportModel(Base):
    """상황극 훈련 수행 결과 및 피드백 리포트 테이블"""
    __tablename__ = "practice_reports"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    scenario_id = Column(String, nullable=False)
    scenario_title = Column(String, nullable=False)
    category = Column(String, default="고객 서비스", nullable=True)
    industry = Column(String, default="매장 운영", nullable=True)
    date_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    score = Column(Integer, nullable=False)
    feedback = Column(String, nullable=False)
    admin_comment = Column(String, nullable=True)
    dialogue_history = Column(JSON, default=list, nullable=False)
    action_items = Column(JSON, default=list, nullable=True)

    user = relationship("User", back_populates="reports")


class ScenarioModel(Base):
    """훈련 시나리오 테이블"""
    __tablename__ = "scenarios"

    id = Column(String, primary_key=True, index=True)
    category = Column(String, default="고객 서비스", nullable=True)
    industry = Column(String, default="매장 운영", nullable=True)
    title = Column(String, nullable=False)
    situation = Column(String, nullable=False)
    expected_actions = Column(String, nullable=False)
    linked_rules = Column(String, default="", nullable=False)
    reference_codes = Column(JSON, default=list, nullable=True)
    is_published = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class FieldCaseModel(Base):
    """수습생 등록 현장 사례 테이블"""
    __tablename__ = "field_cases"

    id = Column(String, primary_key=True, index=True)
    author_id = Column(String, nullable=False)
    author_name = Column(String, nullable=False)
    category = Column(String, default="고객 서비스", nullable=True)
    industry = Column(String, default="매장 운영", nullable=True)
    title = Column(String, nullable=False)
    situation = Column(String, nullable=False)
    response_details = Column(String, nullable=False)
    status = Column(String, default="pending", nullable=False)
    is_converted_to_scenario = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ReferenceModel(Base):
    """공식 근거 및 법령 지침 테이블"""
    __tablename__ = "references"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    scope = Column(String, nullable=False)
    url = Column(String, default="", nullable=False)


class CategoryModel(Base):
    """매장 업무 카테고리 테이블"""
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
