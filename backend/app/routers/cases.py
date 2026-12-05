"""
===============================================================================
[모듈 개요] 수습생 현장 사례 등록 및 시나리오 변환 라우터 (cases.py)
===============================================================================

1. 주요 역할:
   - 수습생이 근무 도중 발생한 실제 현장 응대 사례를 등록하고 조회하는 기능을 제공합니다.
   - 관리자가 등록된 현장 사례를 검토 후 정식 훈련 시나리오로 변환(Convert) 처리합니다.

2. 전체 처리 흐름 (Workflow):
   [수습생 사례 작성] ➔ [POST /cases] (status="pending")
                             │
                             ▼
   [점주/관리자 검토] ➔ [PUT /cases/{id}/convert] (status="approved", is_converted=True)
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import uuid
from datetime import datetime

from ..database import get_db
from ..models import User, FieldCaseModel
from ..schemas import FieldCaseCreate, FieldCaseResponse
from ..security import get_current_user, get_current_admin_user

router = APIRouter(prefix="/cases", tags=["Field Cases"])


@router.get("", response_model=List[FieldCaseResponse])
def get_cases(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    [GET] /cases : 현장 사례 목록 조회 (관리자는 전체 사례, 일반 유저는 본인 작성 사례 조회)
    """
    if current_user.role == "admin":
        cases = db.query(FieldCaseModel).order_by(FieldCaseModel.created_at.desc()).all()
    else:
        cases = db.query(FieldCaseModel).filter(FieldCaseModel.author_id == str(current_user.id)).order_by(FieldCaseModel.created_at.desc()).all()
    return cases


@router.post("", response_model=FieldCaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    case_in: FieldCaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    [POST] /cases : 신규 현장 응대 사례 제출 (수습생 전용)
    """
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


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(
    case_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    [DELETE] /cases/{case_id} : 현장 사례 삭제 (관리자 또는 본인 작성자만 삭제 가능)
    """
    case_record = db.query(FieldCaseModel).filter(FieldCaseModel.id == case_id).first()
    if not case_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="현장 사례를 찾을 수 없습니다.")

    if current_user.role != "admin" and str(current_user.id) != case_record.author_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="삭제 권한이 없습니다.")

    db.delete(case_record)
    db.commit()
    return None


@router.put("/{case_id}/convert", response_model=FieldCaseResponse)
def convert_case(
    case_id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [PUT] /cases/{case_id}/convert : 제출된 현장 사례를 정식 시나리오로 승인/변환 마킹 (관리자 전용)
    """
    case_record = db.query(FieldCaseModel).filter(FieldCaseModel.id == case_id).first()
    if not case_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="현장 사례를 찾을 수 없습니다.")

    case_record.status = "approved"
    case_record.is_converted_to_scenario = True
    db.add(case_record)
    db.commit()
    db.refresh(case_record)
    return case_record
