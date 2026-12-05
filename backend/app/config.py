"""
===============================================================================
[모듈 개요] 앱 세팅 및 환경 변수 구성 모듈 (config.py)
===============================================================================

1. 주요 역할:
   - pydantic-settings의 BaseSettings를 상속받아 백엔드 서버 가동에 필요한
     핵심 설정 파라미터(보안 키, 토큰 만료 시간, 데이터베이스 URL, OpenAI API Key 등)를 일괄 관리합니다.
   - 프로젝트 루트의 .env 파일로부터 환경 변수를 자동 로드 및 바인딩합니다.

2. 전체 구성 항목:
   - SECRET_KEY: JWT 인증 토큰 서명 및 암호화용 비밀키
   - ALGORITHM: JWT 인증 토큰 암호화 알고리즘 (기본값: HS256)
   - ACCESS_TOKEN_EXPIRE_MINUTES: 발급된 JWT 인증 토큰 유효 기간 (분 단위)
   - DATABASE_URL: 데이터베이스 접속 URL (PostgreSQL / SQLite)
   - OPENAI_API_KEY: AI 프록시 통신용 OpenAI REST API 토큰
===============================================================================
"""

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """
    서버 전역 환경 설정 관리 클래스

    [.env 파일 로드 및 기본 설정]
    """
    SECRET_KEY: str = "default_secret_key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    DATABASE_URL: str = "sqlite:///./sql_app.db"
    OPENAI_API_KEY: str = ""

    class Config:
        env_file = ".env"
        extra = "ignore"

# 전역 설정 싱글톤 인스턴스 생성
settings = Settings()
