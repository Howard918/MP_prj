"""
===============================================================================
[모듈 개요] SQLAlchemy ORM 데이터베이스 엔티티 모델 정의 (models.py)
===============================================================================

1. 주요 역할:
   - 본 모듈은 데이터베이스의 물리 테이블 구조와 매핑되는 ORM 모델 클래스들을 정의합니다.
   - 사용자, 훈련 리포트, 상황극 시나리오, 현장 사례, 법령/공식 근거, 업무 카테고리 테이블 구조를 포함합니다.

2. 데이터 엔티티 관계 (Entity Relationships):
   - User 1 : N PracticeReportModel (Cascade 삭제 설정)
   - ScenarioModel : ReferenceModel (선택적 참조 관계)
===============================================================================
"""

from sqlalchemy import Column, Integer, String, Float, JSON, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base


class User(Base):
    """
    사용자(수습 알바생 및 매장 관리자) 정보 테이블 엔티티
    """
    __tablename__ = "users"

    id = Column(Integer, primary_primary=False, primary_key=True, index=True, autoincrement=True)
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
    """
    상황극 훈련 수행 결과 및 AI/점주 피드백 리포트 테이블 엔티티
    """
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
    action_items = Column(JSON, default=list, nullable=True) # 필수 대응 조치별 완수 여부 평가 내역 (JSON)

    user = relationship("User", back_populates="reports")


class ScenarioModel(Base):
    """
    AI 응대 상황극 훈련 시나리오 정보 테이블 엔티티
    """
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
    """
    수습생 등록 현장 응대 사례 테이블 엔티티
    """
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
    """
    공식 근거 및 법령 지침 레퍼런스 테이블 엔티티
    """
    __tablename__ = "references"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    scope = Column(String, nullable=False)
    url = Column(String, default="", nullable=False)


class CategoryModel(Base):
    """
    매장 업무 카테고리 테이블 엔티티
    """
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
