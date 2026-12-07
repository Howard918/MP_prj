"""
===============================================================================
[코어 인프라 모듈] OpenAI REST API 동기 통신 클라이언트 (openai_client.py)
===============================================================================

1. 주요 역할:
   - 파이썬 표준 라이브러리(urllib)를 활용한 동기식 OpenAI REST API 호출 헬퍼 함수를 제공합니다.
===============================================================================
"""

import json
import urllib.request
import urllib.error
from fastapi import HTTPException, status

from .config import settings


def _call_openai_api_sync(url: str, payload: dict, timeout_sec: float = 20.0) -> dict:
    """
    파이썬 표준 라이브러리(urllib)를 활용한 동기식 OpenAI REST API 호출 헬퍼 함수
    """
    api_key = settings.OPENAI_API_KEY.strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="백엔드 서버에 OPENAI_API_KEY가 설정되지 않았습니다."
        )

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Bearer {api_key}"
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        raise HTTPException(status_code=e.code, detail=f"OpenAI API 에러: {err_body}")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"OpenAI API 통신 연결 실패: {str(e)}"
        )
