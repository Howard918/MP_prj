"""
===============================================================================
[모듈 개요] 시나리오, 업무 카테고리 및 법령 근거 관리 라우터 (scenarios.py)
===============================================================================

1. 주요 역할:
   - 훈련 시나리오 CRUD (목록 조회, 생성, 수정, 삭제) 기능을 관리합니다.
   - 시나리오 연관 법령/공식 근거 레퍼런스 조회 및 동적 업무 카테고리 관리 기능을 제공합니다.

2. 권한 및 처리 흐름 (Workflow):
   - 일반 사용자 / 수습생: 시나리오 목록, 법령 레퍼런스, 카테고리 목록 조회 가능
   - 매장 점주 / 관리자(admin): 시나리오 생성/수정/삭제, 동적 카테고리 생성/삭제 관리 권한 보유
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import uuid

from ..database import get_db
from ..models import User, ScenarioModel, ReferenceModel, CategoryModel
from ..schemas import ScenarioCreate, ScenarioResponse, OfficialReferenceSchema, CategoryCreate, CategoryResponse
from ..security import get_current_user, get_current_admin_user

router = APIRouter(prefix="/scenarios", tags=["Scenarios"])


@router.get("", response_model=List[ScenarioResponse])
def get_scenarios(db: Session = Depends(get_db)):
    """
    [GET] /scenarios : 전체 시나리오 목록 조회 엔드포인트
    """
    scenarios = db.query(ScenarioModel).all()
    return scenarios


@router.post("", response_model=ScenarioResponse, status_code=status.HTTP_201_CREATED)
def create_scenario(
    scenario_in: ScenarioCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [POST] /scenarios : 신규 훈련 시나리오 생성 (관리자 전용)
    """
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


@router.put("/{scenario_id}", response_model=ScenarioResponse)
def update_scenario(
    scenario_id: str,
    scenario_in: ScenarioCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [PUT] /scenarios/{scenario_id} : 시나리오 수정 및 업서트 (관리자 전용)
    """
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


@router.delete("/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(
    scenario_id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [DELETE] /scenarios/{scenario_id} : 기존 시나리오 삭제 (관리자 전용)
    """
    scenario = db.query(ScenarioModel).filter(ScenarioModel.id == scenario_id).first()
    if not scenario:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="시나리오를 찾을 수 없습니다.")

    db.delete(scenario)
    db.commit()
    return None


@router.get("/references", response_model=List[OfficialReferenceSchema])
def get_references(db: Session = Depends(get_db)):
    """
    [GET] /scenarios/references : 연관 법령 및 공식 근거 전체 레퍼런스 목록 조회
    """
    return db.query(ReferenceModel).all()


@router.get("/categories", response_model=List[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    """
    [GET] /scenarios/categories : 업무 카테고리 전체 목록 조회
    """
    return db.query(CategoryModel).order_by(CategoryModel.id.asc()).all()


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    cat_in: CategoryCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [POST] /scenarios/categories : 신규 업무 카테고리 추가 (관리자 전용)
    """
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


@router.delete("/categories/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    name: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [DELETE] /scenarios/categories/{name} : 업무 카테고리 삭제 (관리자 전용)
    """
    cat = db.query(CategoryModel).filter(CategoryModel.name == name).first()
    if cat:
        db.delete(cat)
        db.commit()
    return None
