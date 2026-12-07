"""
===============================================================================
[통합 REST API 서비스 라우터] api_router.py
===============================================================================

1. 주요 역할:
   - 기존 파편화되어 있던 인증(/auth), 수습생(/users), 시나리오(/scenarios),
     현장 사례(/cases), 점주 대시보드(/admin) REST API 엔드포인트를 깔끔하게 통합 구성합니다.
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import uuid

from ...core.database import get_db, User, PracticeReportModel, ScenarioModel, FieldCaseModel, ReferenceModel, CategoryModel
from ...core.security import get_password_hash, verify_password, create_access_token, get_current_user, get_current_admin_user
from .schemas import (
    UserCreate, UserLogin, UserResponse, UserUpdate, Token,
    PracticeReportCreate, PracticeReportResponse, AdminCommentUpdate,
    ScenarioCreate, ScenarioResponse, OfficialReferenceSchema, CategoryCreate, CategoryResponse,
    FieldCaseCreate, FieldCaseResponse
)

router = APIRouter()


# =============================================================================
# [1. 인증 및 기기 세션 관리 API 라우터] (/auth)
# =============================================================================

auth_router = APIRouter(prefix="/auth", tags=["Auth"])

@auth_router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """신규 사용자 회원가입"""
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="이미 등록된 아이디 또는 이메일입니다.")

    hashed_pwd = get_password_hash(user_in.password)
    new_user = User(
        email=user_in.email,
        hashed_password=hashed_pwd,
        name=user_in.name,
        role="user",
        weakness_categories=[]
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@auth_router.post("/login", response_model=Token)
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    """로그인 및 JWT 토큰 발급 (다중 기기 중복 로그인 제어)"""
    user = db.query(User).filter(User.email == login_data.email).first()
    if not user or not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="이메일 또는 비밀번호가 올바르지 않습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.current_device_id and user.current_device_id != login_data.device_id and not login_data.force:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="현재 다른 기기에서 이 계정으로 로그인되어 있습니다.\n기존 기기의 접속을 해제하고 이 기기에서 새로 로그인하시겠습니까?"
        )

    user.current_device_id = login_data.device_id
    user.pending_device_id = None
    db.add(user)
    db.commit()

    access_token = create_access_token(data={"sub": user.email, "role": user.role})
    return Token(access_token=access_token, token_type="bearer", device_id=login_data.device_id)


@auth_router.post("/logout", status_code=status.HTTP_200_OK)
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """로그아웃 및 세션 해제"""
    current_user.current_device_id = None
    current_user.pending_device_id = None
    db.add(current_user)
    db.commit()
    return {"message": "정상적으로 로그아웃되었습니다."}


# =============================================================================
# [2. 수습생 유저 프로필 및 리포트 관리 API 라우터] (/users)
# =============================================================================

users_router = APIRouter(prefix="/users", tags=["Users"])

def get_current_active_device_user(
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> User:
    if device_id and current_user.current_device_id and current_user.current_device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="다른 기기에서 동일한 계정으로 새로 로그인되었습니다.\n현재 기기에서의 접속이 해제됩니다."
        )
    return current_user


@users_router.get("/me", response_model=UserResponse)
def get_my_profile(
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """현재 로그인한 유저 프로필 조회"""
    active_user = get_current_active_device_user(device_id, current_user, db)
    return active_user


@users_router.put("/me", response_model=UserResponse)
def update_my_profile(
    user_update: UserUpdate,
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """현재 로그인한 유저 프로필(이름 등) 수정"""
    active_user = get_current_active_device_user(device_id, current_user, db)
    if user_update.name and user_update.name.strip():
        active_user.name = user_update.name.strip()
        db.add(active_user)
        db.commit()
        db.refresh(active_user)
    return active_user


@users_router.post("/me/reports", response_model=PracticeReportResponse, status_code=status.HTTP_201_CREATED)
def create_practice_report(
    report_in: PracticeReportCreate,
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """훈련 결과 저장 및 유저 통계 자동 재계산"""
    active_user = get_current_active_device_user(device_id, current_user, db)

    report_date = report_in.date_time if report_in.date_time else datetime.utcnow()
    dialogue_data = [msg.dict() for msg in report_in.dialogue_history]

    category_val = report_in.category if report_in.category and report_in.category.strip() else "고객 서비스"

    new_report = PracticeReportModel(
        user_id=active_user.id,
        scenario_id=report_in.scenario_id,
        scenario_title=report_in.scenario_title,
        category=category_val,
        industry=report_in.industry,
        date_time=report_date,
        score=report_in.score,
        feedback=report_in.feedback,
        dialogue_history=dialogue_data,
        action_items=report_in.action_items or []
    )
    db.add(new_report)
    db.commit()
    db.refresh(new_report)

    all_reports = db.query(PracticeReportModel).filter(PracticeReportModel.user_id == active_user.id).all()
    active_user.total_sessions = len(all_reports)
    if all_reports:
        active_user.average_score = round(sum(r.score for r in all_reports) / len(all_reports), 1)

    if report_in.score < 80:
        current_weaknesses = list(active_user.weakness_categories or [])
        if report_in.scenario_title not in current_weaknesses:
            current_weaknesses.append(report_in.scenario_title)
            active_user.weakness_categories = current_weaknesses

    db.add(active_user)
    db.commit()
    db.refresh(active_user)

    return new_report


@users_router.get("/me/reports", response_model=List[PracticeReportResponse])
def get_my_reports(
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """로그인한 유저의 과거 전체 훈련 리포트 조회"""
    active_user = get_current_active_device_user(device_id, current_user, db)
    reports = db.query(PracticeReportModel)\
        .filter(PracticeReportModel.user_id == active_user.id)\
        .order_by(PracticeReportModel.date_time.desc())\
        .all()
    return reports


# =============================================================================
# [3. 시나리오 및 카테고리/법령 관리 API 라우터] (/scenarios)
# =============================================================================

scenarios_router = APIRouter(prefix="/scenarios", tags=["Scenarios"])

@scenarios_router.get("", response_model=List[ScenarioResponse])
def get_scenarios(db: Session = Depends(get_db)):
    """전체 시나리오 목록 조회"""
    return db.query(ScenarioModel).all()


@scenarios_router.post("", response_model=ScenarioResponse, status_code=status.HTTP_201_CREATED)
def create_scenario(
    scenario_in: ScenarioCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """신규 시나리오 생성 (관리자 전용)"""
    scenario_id = scenario_in.id if scenario_in.id else str(uuid.uuid4())
    new_scenario = ScenarioModel(
        id=scenario_id,
        category=scenario_in.category if scenario_in.category else "고객 서비스",
        industry=scenario_in.industry if scenario_in.industry else "매장 운영",
        title=scenario_in.title,
        situation=scenario_in.situation,
        expected_actions=scenario_in.expected_actions,
        linked_rules=scenario_in.linked_rules if scenario_in.linked_rules else "",
        reference_codes=scenario_in.reference_codes if scenario_in.reference_codes else [],
        is_published=scenario_in.is_published if scenario_in.is_published is not None else True
    )
    db.add(new_scenario)
    db.commit()
    db.refresh(new_scenario)
    return new_scenario


@scenarios_router.put("/{scenario_id}", response_model=ScenarioResponse)
def update_scenario(
    scenario_id: str,
    scenario_in: ScenarioCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """시나리오 수정 및 업서트 (관리자 전용)"""
    scenario = db.query(ScenarioModel).filter(ScenarioModel.id == scenario_id).first()
    if not scenario:
        scenario = ScenarioModel(id=scenario_id)

    scenario.category = scenario_in.category if scenario_in.category else "고객 서비스"
    scenario.industry = scenario_in.industry if scenario_in.industry else "매장 운영"
    scenario.title = scenario_in.title
    scenario.situation = scenario_in.situation
    scenario.expected_actions = scenario_in.expected_actions
    scenario.linked_rules = scenario_in.linked_rules if scenario_in.linked_rules is not None else ""
    scenario.reference_codes = scenario_in.reference_codes if scenario_in.reference_codes is not None else []
    scenario.is_published = scenario_in.is_published if scenario_in.is_published is not None else True

    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario


@scenarios_router.delete("/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(
    scenario_id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """시나리오 삭제 (관리자 전용)"""
    scenario = db.query(ScenarioModel).filter(ScenarioModel.id == scenario_id).first()
    if not scenario:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="시나리오를 찾을 수 없습니다.")

    db.delete(scenario)
    db.commit()
    return None


@scenarios_router.get("/references", response_model=List[OfficialReferenceSchema])
def get_references(db: Session = Depends(get_db)):
    """연관 법령/공식 근거 전체 목록 조회"""
    return db.query(ReferenceModel).all()


@scenarios_router.get("/categories", response_model=List[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    """업무 카테고리 목록 조회"""
    return db.query(CategoryModel).order_by(CategoryModel.id.asc()).all()


@scenarios_router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    cat_in: CategoryCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """신규 업무 카테고리 추가 (관리자 전용)"""
    name = cat_in.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="카테고리명을 입력해 주세요.")

    existing = db.query(CategoryModel).filter(CategoryModel.name == name).first()
    if existing:
        return existing

    new_cat = CategoryModel(name=name)
    db.add(new_cat)
    db.commit()
    db.refresh(new_cat)
    return new_cat


@scenarios_router.delete("/categories/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    name: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """업무 카테고리 삭제 (관리자 전용)"""
    cat = db.query(CategoryModel).filter(CategoryModel.name == name).first()
    if cat:
        db.delete(cat)
        db.commit()
    return None


# =============================================================================
# [4. 수습생 현장 사례 관리 API 라우터] (/cases)
# =============================================================================

cases_router = APIRouter(prefix="/cases", tags=["Field Cases"])

@cases_router.get("", response_model=List[FieldCaseResponse])
def get_cases(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """현장 사례 목록 조회"""
    if current_user.role == "admin":
        cases = db.query(FieldCaseModel).order_by(FieldCaseModel.created_at.desc()).all()
    else:
        cases = db.query(FieldCaseModel).filter(FieldCaseModel.author_id == str(current_user.id)).order_by(FieldCaseModel.created_at.desc()).all()
    return cases


@cases_router.post("", response_model=FieldCaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(case_in: FieldCaseCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """신규 현장 사례 등록"""
    case_id = case_in.id if case_in.id else str(uuid.uuid4())
    new_case = FieldCaseModel(
        id=case_id,
        author_id=str(current_user.id),
        author_name=current_user.name,
        category=case_in.category if case_in.category else "고객 서비스",
        industry=case_in.industry,
        title=case_in.title,
        situation=case_in.situation,
        response_details=case_in.response_details,
        status="pending",
        is_converted_to_scenario=False,
        created_at=datetime.utcnow()
    )
    db.add(new_case)
    db.commit()
    db.refresh(new_case)
    return new_case


@cases_router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """현장 사례 삭제"""
    case_record = db.query(FieldCaseModel).filter(FieldCaseModel.id == case_id).first()
    if not case_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="현장 사례를 찾을 수 없습니다.")

    if current_user.role != "admin" and str(current_user.id) != case_record.author_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="삭제 권한이 없습니다.")

    db.delete(case_record)
    db.commit()
    return None


@cases_router.put("/{case_id}/convert", response_model=FieldCaseResponse)
def convert_case(case_id: str, db: Session = Depends(get_db), admin_user: User = Depends(get_current_admin_user)):
    """현장 사례 시나리오 변환 승인 마킹 (관리자 전용)"""
    case_record = db.query(FieldCaseModel).filter(FieldCaseModel.id == case_id).first()
    if not case_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="현장 사례를 찾을 수 없습니다.")

    case_record.status = "approved"
    case_record.is_converted_to_scenario = True
    db.add(case_record)
    db.commit()
    db.refresh(case_record)
    return case_record


# =============================================================================
# [5. 매장 점주 대시보드 관리 API 라우터] (/admin)
# =============================================================================

admin_router = APIRouter(prefix="/admin", tags=["Admin"])

@admin_router.get("/users", response_model=List[UserResponse])
def get_all_users(db: Session = Depends(get_db), admin_user: User = Depends(get_current_admin_user)):
    """전체 유저 목록 조회 (관리자 전용)"""
    return db.query(User).order_by(User.id.asc()).all()


@admin_router.get("/users/{user_id}/reports", response_model=List[PracticeReportResponse])
def get_user_reports(user_id: int, db: Session = Depends(get_db), admin_user: User = Depends(get_current_admin_user)):
    """특정 유저의 훈련 리포트 이력 조회 (관리자 전용)"""
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="해당 유저를 찾을 수 없습니다.")

    return db.query(PracticeReportModel)\
        .filter(PracticeReportModel.user_id == user_id)\
        .order_by(PracticeReportModel.date_time.desc())\
        .all()


@admin_router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: int, db: Session = Depends(get_db), admin_user: User = Depends(get_current_admin_user)):
    """특정 유저 계정 삭제 (관리자 전용)"""
    if admin_user.id == user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="현재 진행 중인 본인 관리자 계정은 삭제할 수 없습니다.")

    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="해당 유저를 찾을 수 없습니다.")

    db.delete(target_user)
    db.commit()
    return None


@admin_router.put("/reports/{report_id}/comment", response_model=PracticeReportResponse)
def update_report_admin_comment(report_id: int, comment_in: AdminCommentUpdate, db: Session = Depends(get_db), admin_user: User = Depends(get_current_admin_user)):
    """리포트에 점주 지도 코멘트 등록 (관리자 전용)"""
    report = db.query(PracticeReportModel).filter(PracticeReportModel.id == report_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="해당 리포트를 찾을 수 없습니다.")

    report.admin_comment = comment_in.admin_comment
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@admin_router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report_by_admin(report_id: int, db: Session = Depends(get_db), admin_user: User = Depends(get_current_admin_user)):
    """리포트 삭제 및 유저 통계 자동 재계산 (관리자 전용)"""
    report = db.query(PracticeReportModel).filter(PracticeReportModel.id == report_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="해당 훈련 리포트를 찾을 수 없습니다.")

    target_user_id = report.user_id
    target_user = db.query(User).filter(User.id == target_user_id).first()

    db.delete(report)
    db.commit()

    if target_user:
        remaining_reports = db.query(PracticeReportModel).filter(PracticeReportModel.user_id == target_user_id).all()
        target_user.total_sessions = len(remaining_reports)
        if remaining_reports:
            target_user.average_score = round(sum(r.score for r in remaining_reports) / len(remaining_reports), 1)
            low_score_titles = list(set([r.scenario_title for r in remaining_reports if r.score < 80]))
            target_user.weakness_categories = low_score_titles
        else:
            target_user.average_score = 0.0
            target_user.weakness_categories = []

        db.add(target_user)
        db.commit()

    return None


# 서브 라우터들을 통합 메인 라우터로 연결
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(scenarios_router)
router.include_router(cases_router)
router.include_router(admin_router)
