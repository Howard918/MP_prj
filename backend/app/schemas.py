"""
===============================================================================
[모듈 개요] Pydantic 요청/응답 직렬화 스키마 모듈 (schemas.py)
===============================================================================

1. 주요 역할:
   - 클라이언트(Flutter)와 FastAPI 백엔드 간에 오고가는 HTTP 요청 및 응답 JSON 데이터의
     유효성 검증(Validation) 및 데이터 변환/직렬화(Serialization)를 수행합니다.
   - Pydantic v2 기반 스키마로 구성되어 있으며, ORM 모델과의 자동 매핑을 위해 `from_attributes=True`를 제공합니다.

2. 전체 스키마 그룹:
   - 인증 및 토큰 그룹: UserCreate, UserLogin, Token, TokenData, UserResponse
   - 훈련 리포트 그룹: PracticeReportCreate, PracticeReportResponse, AdminCommentUpdate
   - 시나리오 및 카테고리 그룹: ScenarioCreate, ScenarioResponse, CategoryCreate, CategoryResponse
   - 현장 사례 그룹: FieldCaseCreate, FieldCaseResponse
   - AI 어시스턴트 및 RAG / AI 시나리오 자동 생성 그룹: SearchRequest, RagReferenceSchema, RagResponseSchema, GenerateScenarioRequest
===============================================================================
"""

from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional, Any
from datetime import datetime


# =============================================================================
# [1. 회원가입 및 로그인 / JWT 인증 스키마]
# =============================================================================

class UserCreate(BaseModel):
    """신규 회원가입 요청 스키마"""
    email: str
    password: str
    name: str
    role: Optional[str] = "user"


class UserLogin(BaseModel):
    """로그인 요청 스키마 (다중 기기 검증용 device_id 및 force 옵션 포함)"""
    email: str
    password: str
    device_id: str
    force: Optional[bool] = False


class Token(BaseModel):
    """JWT 토큰 발급 응답 스키마"""
    access_token: str
    token_type: str = "bearer"
    device_id: str


class TokenData(BaseModel):
    """JWT 토큰 파싱 서브젝트 스키마"""
    email: Optional[str] = None


class UserResponse(BaseModel):
    """유저 프로필 및 훈련 통계 데이터 응답 스키마"""
    id: int
    email: str
    name: str
    role: str
    total_sessions: int = 0
    weakness_categories: List[str] = []
    average_score: float = 0.0
    current_device_id: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# [2. 훈련 리포트 스키마]
# =============================================================================

class ChatMessageSchema(BaseModel):
    """상황극 대화 메시지 단일 내역 스키마"""
    role: str
    content: str


class PracticeReportCreate(BaseModel):
    """훈련 결과 리포트 저장 요청 스키마"""
    scenario_id: str
    scenario_title: str
    category: Optional[str] = "고객 서비스"
    industry: Optional[str] = "매장 운영"
    date_time: Optional[datetime] = None
    score: int
    feedback: str
    admin_comment: Optional[str] = None
    dialogue_history: List[ChatMessageSchema] = []
    action_items: Optional[List[Any]] = []


class PracticeReportResponse(BaseModel):
    """훈련 리포트 응답 스키마"""
    id: int
    user_id: int
    scenario_id: str
    scenario_title: str
    category: Optional[str] = "고객 서비스"
    industry: Optional[str] = "매장 운영"
    date_time: datetime
    score: int
    feedback: str
    admin_comment: Optional[str] = None
    dialogue_history: List[ChatMessageSchema] = []
    action_items: Optional[List[Any]] = []

    model_config = ConfigDict(from_attributes=True)


class AdminCommentUpdate(BaseModel):
    """관리자 피드백 코멘트 저장 요청 스키마"""
    admin_comment: str


# =============================================================================
# [3. 시나리오 / 카테고리 / 법령 스키마]
# =============================================================================

class ScenarioCreate(BaseModel):
    """시나리오 생성 및 수정 요청 스키마"""
    id: Optional[str] = None
    category: Optional[str] = "고객 서비스"
    industry: Optional[str] = "매장 운영"
    title: str
    situation: str
    expected_actions: str
    linked_rules: Optional[str] = ""
    reference_codes: Optional[List[str]] = []
    is_published: Optional[bool] = True


class ScenarioResponse(BaseModel):
    """시나리오 응답 스키마"""
    id: str
    category: Optional[str] = "고객 서비스"
    industry: Optional[str] = "매장 운영"
    title: str
    situation: str
    expected_actions: str
    linked_rules: Optional[str] = ""
    reference_codes: List[str] = []
    is_published: bool

    model_config = ConfigDict(from_attributes=True)


class OfficialReferenceSchema(BaseModel):
    """법령/공식 근거 응답 스키마"""
    code: str
    name: str
    kind: str
    scope: str
    url: Optional[str] = ""

    model_config = ConfigDict(from_attributes=True)


class CategoryCreate(BaseModel):
    """동적 카테고리 생성 요청 스키마"""
    name: str


class CategoryResponse(BaseModel):
    """동적 카테고리 응답 스키마"""
    id: int
    name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# [4. 현장 사례 스키마]
# =============================================================================

class FieldCaseCreate(BaseModel):
    """현장 사례 등록 요청 스키마"""
    id: Optional[str] = None
    category: Optional[str] = "고객 서비스"
    industry: Optional[str] = "매장 운영"
    title: str
    situation: str
    response_details: str = Field(..., alias="responseDetails")
    status: Optional[str] = "pending"
    is_converted_to_scenario: Optional[bool] = False

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class FieldCaseResponse(BaseModel):
    """현장 사례 응답 스키마"""
    id: str
    author_id: str
    author_name: str
    category: Optional[str] = "고객 서비스"
    industry: Optional[str] = "매장 운영"
    title: str
    situation: str
    response_details: str
    status: str
    is_converted_to_scenario: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# [5. AI RAG 및 AI 시나리오 자동 생성 스키마]
# =============================================================================

class SearchRequest(BaseModel):
    """AI RAG 질의 검색 요청 스키마"""
    query: str


class RagReferenceSchema(BaseModel):
    """RAG 검색 매칭 문서 레퍼런스 응답 스키마"""
    id: str
    title: str
    url: str
    match_text: str


class RagResponseSchema(BaseModel):
    """RAG AI 답변 및 참조 문서 목록 응답 스키마"""
    answer: str
    references: List[RagReferenceSchema]


class GenerateScenarioRequest(BaseModel):
    """AI Function Call 기반 시나리오 자동 생성 요청 스키마"""
    text: str
    title: Optional[str] = None
