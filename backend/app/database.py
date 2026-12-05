"""
===============================================================================
[모듈 개요] 데이터베이스 연결 및 ORM 세션 생성 모듈 (database.py)
===============================================================================

1. 주요 역할:
   - SQLAlchemy ORM 기반의 데이터베이스 엔진(Engine), 세션 팩토리(SessionLocal),
     선언적 기본(Base) 모델 클래스를 생성하고 세션 생명주기를 관리합니다.
   - 클라우드(PostgreSQL) 및 로컬(SQLite) 데이터베이스 접속 호환성을 보장하며,
     접속 실패 시 기본 SQLite DB로 자동 안전 전환(Fallback)하는 고가용성 연결을 제공합니다.

2. 전체 데이터베이스 연결 및 세션 세동 흐름:
   [API 요청 발생]
         │
         ▼
   [get_db() 의존성 주입 함수]
         │
         ├─► 1단계: SessionLocal()을 통해 신규 DB 작업 세션 생성
         ├─► 2단계: yield를 통해 FastAPI 컨트롤러/라우터 함수로 DB 세션 제어권 위임
         └─► 3단계: API 응답 처리 완료 후 finally 블록에서 db.close()를 통한 안전한 세션 해제
===============================================================================
"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from .config import settings

# 1. DATABASE_URL 접속 프로토콜 정문화 (PostgreSQL 호환성 보장)
db_url = settings.DATABASE_URL
if db_url:
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif db_url.startswith("postgresql://") and not db_url.startswith("postgresql+"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

connect_args = {"check_same_thread": False} if "sqlite" in db_url else {}

# 2. DB 커넥션 엔진 생성 및 접속 예외 자동 안전 전환(Fallback)
try:
    engine = create_engine(
        db_url,
        connect_args=connect_args,
        pool_pre_ping=True
    )
    # DB 핑 테스트를 통한 사전 접속 검증
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    print(f"Database connected successfully using: {db_url.split('@')[-1] if '@' in db_url else db_url}")
except Exception as e:
    print(f"⚠️ PostgreSQL DB 접속 실패 ({e}). 기본 SQLite DB(sqlite:///./sql_app.db)로 자동 안전 전환합니다.")
    db_url = "sqlite:///./sql_app.db"
    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False}
    )

# 3. SQLAlchemy 세션 팩토리 및 베이스 클래스 선언
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """
    FastAPI 의존성 주입(Dependency Injection)용 DB 세션 제너레이터 함수

    [진행 순서 및 세션 생명주기]
    1. 요청 시점에 독립된 DB 세션 객체(db) 생성
    2. yield를 통하여 라우터 핸들러 함수에 세션 제공
    3. 요청 처리 완료 시(성공/예외 불문) finally 절에서 세션 닫기(close) 수행
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
