"""
===============================================================================
[모듈 개요] 비밀번호 암호화 및 JWT 토큰 보안 인증 모듈 (security.py)
===============================================================================

1. 주요 역할:
   - Passlib(bcrypt) 기반의 사용자 비밀번호 해싱 및 검증 기능을 제공합니다.
   - PyJWT 기반의 JWT Access Token 생성, 암호화, 파싱 및 유효성 검증을 수행합니다.
   - FastAPI 의존성 주입(Dependency Injection)을 활용하여 로그인한 유저 및
     관리자(admin) 권한 인가를 검증합니다.

2. 인증 및 인가 처리 흐름 (Authentication & Authorization Flow):
   [클라이언트 요청 - Authorization: Bearer <token>]
         │
         ▼
   [get_current_user() 의존성 함수]
         │
         ├─► (1단계) OAuth2PasswordBearer로 HTTP Header에서 Bearer 토큰 추출
         ├─► (2단계) jwt.decode()로 토큰 서명 및 만료시간(exp) 검증
         ├─► (3단계) 토큰 서브젝트(sub=email)로 DB에서 사용자 조회
         └─► (4단계) 검증된 User 모델 객체 반환 (실패 시 HTTP 401 Unauthorized 예외)
===============================================================================
"""

import jwt
from datetime import datetime, timedelta
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import User
from .schemas import TokenData

# Passlib Bcrypt 해시 암호화 컨텍스트 구성
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Bearer 토큰 자동 추출을 위한 OAuth2 스킴 선언
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """평문 비밀번호와 암호화된 해시 비밀번호의 일치 여부를 검증합니다."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """평문 비밀번호를 Bcrypt 해시 알고리즘으로 단방향 암호화합니다."""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    사용자 식별 정보(sub, role 등)를 포함한 JWT Access Token을 발급합니다.

    [진행 순서]
    1. 토큰 페이로드 데이터 복사 및 exp(만료 시각) 계산
    2. jwt.encode를 사용하여 SECRET_KEY 및 ALGORITHM으로 토큰 암호화 서명
    3. 인코딩된 JWT 토큰 문자열 반환
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """
    FastAPI 의존성 주입용: 현재 요청의 JWT 토큰을 검증하여 인증된 사용자(User)를 반환합니다.

    [진행 순서]
    1. HTTP Header에서 추출된 Bearer 토큰 디코딩
    2. 페이로드 내 이메일 정보(sub) 추출 및 유효성 검사
    3. DB에서 이메일 기준 유저 레코드 조회
    4. 인증 성공 시 User 객체 반환, 실패 시 HTTP 401 예외 발생
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="자격 증명을 검증할 수 없습니다.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except jwt.PyJWTError:
        raise credentials_exception

    user = db.query(User).filter(User.email == token_data.email).first()
    if user is None:
        raise credentials_exception
    return user


def get_current_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """
    FastAPI 의존성 주입용: 현재 인증된 사용자가 관리자(admin) 권한을 보유하고 있는지 검증합니다.

    [진행 순서]
    1. get_current_user를 통하여 로그인한 유저 객체 획득
    2. user.role이 'admin'인지 체크
    3. 관리자권한이 아닐 경우 HTTP 403 Forbidden 예외 발생
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="관리자 권한이 필요합니다."
        )
    return current_user
