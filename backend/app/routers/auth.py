"""
===============================================================================
[모듈 개요] 인증 및 기기 세션 관리 라우터 (auth.py)
===============================================================================

1. 주요 역할:
   - 사용자 회원가입, 로그인, JWT 인증 토큰 발급 및 로그아웃 세션 해제를 담당합니다.
   - 단일 계정 다중 기기 중복 로그인 방지(Concurrency Control) 및 강제 접속 해제 제어를 처리합니다.

2. 전체 처리 흐름 (Workflow):
   [클라이언트 요청]
         │
         ├─► [POST /auth/register] : 이메일 중복 확인 -> 비밀번호 해싱 -> 유저 DB 저장
         │
         ├─► [POST /auth/login] : 비밀번호 검증 -> 중복 로그인(device_id) 확인 -> JWT 토큰 발급
         │
         └─► [POST /auth/logout] : current_device_id 초기화 -> 세션 정상 해제
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import UserCreate, UserLogin, UserResponse, Token
from ..security import get_password_hash, verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    """
    [POST] /auth/register : 신규 사용자 회원가입 엔드포인트

    [진행 순서]
    1. 요청된 이메일/아이디의 기존 DB 존재 여부 확인 (중복 등록 차단)
    2. get_password_hash를 통해 비밀번호 Bcrypt 해시 암호화
    3. 수습 알바생(user) 또는 관리자(admin) 권한으로 신규 User 레코드 생성 및 DB 저장
    """
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="이미 등록된 아이디 또는 이메일입니다."
        )

    hashed_pwd = get_password_hash(user_in.password)
    new_user = User(
        email=user_in.email,
        hashed_password=hashed_pwd,
        name=user_in.name,
        role=user_in.role if user_in.role in ["user", "admin"] else "user",
        weakness_categories=[]
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post("/login", response_model=Token)
def login(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):
    """
    [POST] /auth/login : 사용자 로그인 및 JWT 액세스 토큰 발급 엔드포인트

    [진행 순서 및 다중 기기 세션 제어 알고리즘]
    1. 사용자 이메일 조회 및 비밀번호 일치 검증
    2. 중복 로그인 검증:
       - 다른 기기에서 이미 로그인되어 있고, force 플래그가 False인 경우 HTTP 409 Conflict 반환
       - force 플래그가 True이거나 동일 기기/최초 로그인인 경우 신규 기기 ID(login_data.device_id)로 세션 즉각 갱신
    3. create_access_token을 통해 서명된 JWT Token 생성 및 반환
    """
    email = login_data.email
    password = login_data.password

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.hashed_password):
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


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    [POST] /auth/logout : 로그아웃 및 기기 세션 초기화 엔드포인트

    [진행 순서]
    1. JWT 토큰 검증을 통해 로그인한 현재 유저 확인
    2. DB 레코드의 current_device_id 및 pending_device_id를 None으로 초기화하여 세션 정상 해제
    """
    current_user.current_device_id = None
    current_user.pending_device_id = None
    db.add(current_user)
    db.commit()
    return {"message": "정상적으로 로그아웃되었습니다."}
