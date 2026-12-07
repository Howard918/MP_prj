"""
===============================================================================
[코어 인프라 모듈] 전역 환경 변수 및 서번 세팅 모듈 (config.py)
===============================================================================

1. 주요 역할:
   - pydantic-settings를 사용하여 백엔드 가동 핵심 변수(보안키, 토큰 유효 기간, DB URL, OpenAI Key)를 관리합니다.
   - 루트 디렉터리의 .env 파일로부터 환경 변수를 자동으로 바인딩합니다.
===============================================================================
"""

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """
    서버 전역 환경 설정 세팅 클래스
    """
    SECRET_KEY: str = "default_secret_key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    DATABASE_URL: str = "sqlite:///./sql_app.db"
    OPENAI_API_KEY: str = ""
    ALLOWED_ORIGINS: str = "*"
    DB_FALLBACK_TO_SQLITE: bool = True

    class Config:
        env_file = ".env"
        extra = "ignore"

# 싱글톤 설정 인스턴스 생성
settings = Settings()
