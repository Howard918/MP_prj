"""
===============================================================================
[모듈 개요] 매장 점주 및 관리자 전용 대시보드 관리 라우터 (admin.py)
===============================================================================

1. 주요 역할:
   - 점주/관리자가 매장에 소속된 수습생들의 학습 현황 및 전체 리포트를 관리합니다.
   - 수습생 훈련 리포트에 관리자 피드백 코멘트를 추가하거나 리포트/계정을 삭제합니다.

2. 전체 처리 흐름 (Workflow):
   [점주 관리자 로그인 - Admin 권한]
         │
         ├─► [GET /admin/users] : 등록된 전체 유저(수습생) 목록 및 누적 통계 조회
         │
         ├─► [GET /admin/users/{id}/reports] : 특정 수습생의 상세 훈련 리포트 이력 조회
         │
         ├─► [PUT /admin/reports/{id}/comment] : 훈련 결과에 대한 점주 지도 코멘트 등록/수정
         │
         └─► [DELETE /admin/reports/{id}] : 리포트 삭제 및 유저 누적 점수/취약 항목 자동 재계산
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..models import User, PracticeReportModel
from ..schemas import UserResponse, PracticeReportResponse, AdminCommentUpdate
from ..security import get_current_admin_user

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=List[UserResponse])
def get_all_users(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [GET] /admin/users : 전체 수습생 및 사용자 목록 조회 (관리자 전용)
    """
    users = db.query(User).order_by(User.id.asc()).all()
    return users


@router.get("/users/{user_id}/reports", response_model=List[PracticeReportResponse])
def get_user_reports(
    user_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [GET] /admin/users/{user_id}/reports : 특정 수습생의 훈련 리포트 이력 상세 조회 (관리자 전용)
    """
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 유저를 찾을 수 없습니다."
        )

    reports = db.query(PracticeReportModel)\
        .filter(PracticeReportModel.user_id == user_id)\
        .order_by(PracticeReportModel.date_time.desc())\
        .all()
    return reports


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [DELETE] /admin/users/{user_id} : 특정 수습생 계정 강제 삭제 (관리자 전용)
    """
    if admin_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="현재 진행 중인 본인 관리자 계정은 삭제할 수 없습니다."
        )

    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 유저를 찾을 수 없습니다."
        )

    db.delete(target_user)
    db.commit()
    return None


@router.put("/reports/{report_id}/comment", response_model=PracticeReportResponse)
def update_report_admin_comment(
    report_id: int,
    comment_in: AdminCommentUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [PUT] /admin/reports/{report_id}/comment : 훈련 결과 리포트에 관리자 지침 코멘트 등록 (관리자 전용)
    """
    report = db.query(PracticeReportModel).filter(PracticeReportModel.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 리포트를 찾을 수 없습니다."
        )

    report.admin_comment = comment_in.admin_comment
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report_by_admin(
    report_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """
    [DELETE] /admin/reports/{report_id} : 훈련 리포트 삭제 및 유저 통계 자동 재계산 (관리자 전용)

    [진행 순서]
    1. 지정된 훈련 리포트 DB 삭제
    2. 해당 유저의 잔여 훈련 리포트들을 재조회
    3. 유저의 누적 훈련 횟수, 평균 점수 및 80점 미만 취약 항목 리스트 재계산 후 반영
    """
    report = db.query(PracticeReportModel).filter(PracticeReportModel.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 훈련 리포트를 찾을 수 없습니다."
        )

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
