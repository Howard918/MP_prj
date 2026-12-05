"""
===============================================================================
[모듈 개요] 수습생 사용자 프로필 및 훈련 리포트 관리 라우터 (users.py)
===============================================================================

1. 주요 역할:
   - 로그인한 수습생 사용자의 프로필 조회, 훈련 성과 리포트 생성 및 조회 기능을 제공합니다.
   - 훈련 성과 저장 시 유저의 누적 훈련 횟수, 평균 점수, 취약 응대 시나리오 항목을 영구 재계산합니다.

2. 전체 처리 흐름 (Workflow):
   [수습생 클라이언트]
         │
         ├─► [GET /users/me] : 프로필 정보 및 최신 통계 데이터 반환 (중복 기기 체크)
         │
         ├─► [POST /users/me/reports] : 훈련 결과 저장 -> 유저 평균 점수/취약 항목 자동 재계산
         │
         └─► [GET /users/me/reports] : 본인의 과거 전체 상황극 훈련 리포트 이력 조회
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from ..database import get_db
from ..models import User, PracticeReportModel
from ..schemas import UserResponse, PracticeReportCreate, PracticeReportResponse
from ..security import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])


def get_current_active_device_user(
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> User:
    """
    다중 기기 중복 로그인 실시간 세션 검증 헬퍼 함수

    [진행 순서]
    1. 요청 헤더/파라미터로 전달된 device_id 검사
    2. DB에 저장된 current_device_id와 상이할 경우 다른 기기 로그인 발생으로 판단하여 HTTP 409 반환
    """
    if device_id and current_user.current_device_id and current_user.current_device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="다른 기기에서 동일한 계정으로 새로 로그인되었습니다.\n현재 기기에서의 접속이 해제됩니다."
        )
    return current_user


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    [GET] /users/me : 현재 로그인한 유저 프로필 및 통계 정보 조회 엔드포인트
    """
    active_user = get_current_active_device_user(device_id, current_user, db)
    return active_user


@router.post("/me/reports", response_model=PracticeReportResponse, status_code=status.HTTP_201_CREATED)
def create_practice_report(
    report_in: PracticeReportCreate,
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    [POST] /users/me/reports : 상황극 훈련 결과 저장 및 성과 통계 자동 재계산 엔드포인트

    [진행 순서 및 자동 통계 계산 로직]
    1. 수신된 훈련 대화 기록 및 점수를 PracticeReportModel DB 레코드로 저장
    2. 해당 유저의 전체 훈련 리포트 목록 재조회
    3. 누적 훈련 횟수(total_sessions) 및 평균 점수(average_score) 계산
    4. 점수가 80점 미만인 경우 취약 응대 항목(weakness_categories) 리스트에 추가 후 DB 업데이트
    """
    active_user = get_current_active_device_user(device_id, current_user, db)

    report_date = report_in.date_time if report_in.date_time else datetime.utcnow()
    dialogue_data = [msg.dict() for msg in report_in.dialogue_history]

    new_report = PracticeReportModel(
        user_id=active_user.id,
        scenario_id=report_in.scenario_id,
        scenario_title=report_in.scenario_title,
        industry=report_in.industry,
        date_time=report_date,
        score=report_in.score,
        feedback=report_in.feedback,
        dialogue_history=dialogue_data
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


@router.get("/me/reports", response_model=List[PracticeReportResponse])
def get_my_reports(
    device_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    [GET] /users/me/reports : 로그인한 사용자의 과거 전체 상황극 훈련 리포트 목록 조회 엔드포인트
    """
    active_user = get_current_active_device_user(device_id, current_user, db)

    reports = db.query(PracticeReportModel)\
        .filter(PracticeReportModel.user_id == active_user.id)\
        .order_by(PracticeReportModel.date_time.desc())\
        .all()
    return reports
