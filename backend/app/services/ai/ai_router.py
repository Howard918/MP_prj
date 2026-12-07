"""
===============================================================================
[AI 프록시 및 RAG 서비스 라우터] ai_router.py
===============================================================================

1. 주요 역할:
   - OpenAI gpt-4o-mini 기반 상황극 대화(/ai/chat), 세션 정밀 평가(/ai/evaluate)를 지원합니다.
   - OpenAI Tools(Function Calling) 기반 보고 상황 분석 시나리오 자동 작성(/ai/generate-scenario)을 지원합니다.
   - DOCX 매장 매뉴얼 + DB 시나리오 결합 RAG 검색어 기반 질의응답(/ai/search)을 지원합니다.
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session
import json
import asyncio

from ...core.database import get_db, User, ScenarioModel
from ...core.security import get_current_user
from ...core.openai_client import _call_openai_api_sync
from ..api.schemas import ChatMessageSchema, SearchRequest, RagResponseSchema, GenerateScenarioRequest
from .rag_engine import vector_store

router = APIRouter(prefix="/ai", tags=["AI Proxy"])


class ChatRequest(BaseModel):
    messages: List[ChatMessageSchema]
    temperature: Optional[float] = 0.7

class EvaluationRequest(BaseModel):
    messages: List[ChatMessageSchema]
    criteria: str


@router.post("/chat")
async def ai_chat(req: ChatRequest, current_user: User = Depends(get_current_user)):
    """실시간 상황극 대화 프록시"""
    payload = {
        "model": "gpt-4o-mini",
        "response_format": {"type": "json_object"},
        "messages": [m.model_dump() for m in req.messages],
        "temperature": req.temperature
    }
    result = await asyncio.to_thread(_call_openai_api_sync, "https://api.openai.com/v1/chat/completions", payload, 15.0)
    content_str = result["choices"][0]["message"]["content"]
    return json.loads(content_str)


@router.post("/evaluate")
async def ai_evaluate(req: EvaluationRequest, current_user: User = Depends(get_current_user)):
    """개별 필수 대응 조치 항목별 완수 평가"""
    eval_system_prompt = f"""다음은 매장 수습 아르바이트생(user)과 고객(assistant) 간의 대화 기록입니다.

[필수 대응 조치 항목 목록]
{req.criteria}

위 [필수 대응 조치 항목 목록]에 명시된 개별 항목들에 대하여 아르바이트생(user)이 대화 중 실제 이행하였는지 개별 완수 여부를 엄격히 평가해 주세요.

1. **점수 산정 규칙**:
   - 아르바이트생이 [필수 대응 조치] 항목들을 **모두 이행(completed: true)**했다면 최고 점수 구간인 **90~100점**을 부여하세요.
   - 이행하지 못하거나 누락된 항목(completed: false)이 있다면 미이행 항목의 수에 따라 감점하세요.

2. **개별 항목별 완료 여부 판정**:
   - [필수 대응 조치 항목 목록]에 입력된 각 항목을 하나씩 분리하여 "item"으로 설정하고, 완수 여부(completed: true / false) 및 사유(reason)를 상세히 작성하세요.

100점 만점의 점수, 종합 피드백, 그리고 각 필수 대응 조치별 완료 여부를 아래 JSON 형식으로 반환해 주세요:
{{
  "score": 95,
  "feedback": "필수 대응 조치들을 대체로 적절히 수행하였습니다.",
  "action_items": [
    {{
      "item": "정중한 사과 및 사유 안내",
      "completed": true,
      "reason": "대화 초반에 불만에 대해 정중히 사과함"
    }},
    {{
      "item": "대체 메뉴 제안",
      "completed": false,
      "reason": "대체 가능한 메뉴를 제안하지 않음"
    }}
  ]
}}"""

    eval_messages = [m.model_dump() for m in req.messages] + [{"role": "system", "content": eval_system_prompt}]

    payload = {
        "model": "gpt-4o-mini",
        "response_format": {"type": "json_object"},
        "messages": eval_messages
    }
    result = await asyncio.to_thread(_call_openai_api_sync, "https://api.openai.com/v1/chat/completions", payload, 20.0)
    content_str = result["choices"][0]["message"]["content"]
    return json.loads(content_str)


@router.post("/generate-scenario")
async def generate_scenario_ai(req: GenerateScenarioRequest, current_user: User = Depends(get_current_user)):
    """OpenAI Function Calling(Tools) 기반 보고 사례 분석 및 시나리오/내부 매뉴얼 자동 추천"""
    tools = [
        {
            "type": "function",
            "function": {
                "name": "generate_scenario_draft",
                "description": "보고된 현장 사례나 발생 상황 텍스트를 분석하여 정밀 훈련 시나리오 초안(카테고리, 제목, 상황 설명, 필수 대응 조치 목록, 연관 내부 매장 매뉴얼 문서 목록)을 자동 생성합니다.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "category": {
                            "type": "string",
                            "enum": ["음료/메뉴", "고객 서비스", "안전/비상대응", "위생/식품안전", "POS/금전정산", "시설/장비관리"],
                            "description": "가장 적절한 매장 업무 카테고리"
                        },
                        "title": {
                            "type": "string",
                            "description": "명확하고 간결한 상황극 훈련 제목 (예: '주문 재료 품절 및 변경 안내')"
                        },
                        "situation": {
                            "type": "string",
                            "description": "수습 알바생과 고객이 처한 구체적이고 현실적인 발생 상황 상세 설명"
                        },
                        "action_items": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "100점 평가의 기준이 되는 필수 대응 조치 항목 리스트 (최소 3개 이상)"
                        },
                        "recommended_docs": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "enum": [
                                    "01_운영총칙",
                                    "02_근무_및_인사규정",
                                    "03_개점_및_마감_절차",
                                    "04_고객응대_및_서비스",
                                    "05_음료_및_메뉴_제조기준",
                                    "06_위생_및_식품안전",
                                    "07_재고_발주_검수",
                                    "08_금전_pos_정산",
                                    "09_시설_장비_관리",
                                    "10_안전_및_비상대응"
                                ]
                            },
                            "description": "상황극과 직접 연관된 매장 내부 매뉴얼 문서 ID 목록 (맞는 문서가 없을 경우 빈 배열 [])"
                        }
                    },
                    "required": ["category", "title", "situation", "action_items", "recommended_docs"]
                }
            }
        }
    ]

    system_message = "너는 매장 수습 아르바이트생 교육용 상황극 시나리오를 설계하는 전문 컨설턴트야. 보고된 사례나 현장 상황 텍스트를 정밀 분석하여 'generate_scenario_draft' 함수를 호출해 정형화된 시나리오 초안 및 연관 내부 매뉴얼 문서를 추천해줘."

    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": system_message},
            {"role": "user", "content": f"다음 보고된 현장 사례/상황을 바탕으로 훈련 시나리오 초안 및 연관 매뉴얼 문서를 구성해줘:\n\n{req.text}"}
        ],
        "tools": tools,
        "tool_choice": {"type": "function", "function": {"name": "generate_scenario_draft"}},
        "temperature": 0.3
    }

    result = await asyncio.to_thread(_call_openai_api_sync, "https://api.openai.com/v1/chat/completions", payload, 20.0)

    try:
        tool_calls = result["choices"][0]["message"]["tool_calls"]
        args_str = tool_calls[0]["function"]["arguments"]
        return json.loads(args_str)
    except Exception as e:
        content = result["choices"][0]["message"].get("content", "{}")
        try:
            return json.loads(content)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"AI 시나리오 생성 파싱 실패: {str(e)}"
            )


@router.post("/search", response_model=RagResponseSchema)
async def ai_search_rag(
    req: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """DOCX 매장 매뉴얼 + 시나리오 통합 RAG 벡터 검색"""
    retrieved_docs = await asyncio.to_thread(vector_store.search, req.query, db, 6)

    manual_docs = [d for d in retrieved_docs if d.get("doc_type") == "docx"]
    scenario_docs = [d for d in retrieved_docs if d.get("doc_type") == "scenario"]

    manual_context_str = "\n\n".join([f"[{d['id']}] {d['title']}:\n{d['content']}" for d in manual_docs]) if manual_docs else "특이 매뉴얼 항목 없음"
    scenario_context_str = "\n\n".join([f"[{d['id']}] {d['title']}:\n{d['content']}" for d in scenario_docs]) if scenario_docs else "특이 시나리오 항목 없음"

    retrieved_scenario_ids = [d["doc_id"] for d in scenario_docs if "doc_id" in d]

    all_scenarios = db.query(ScenarioModel).filter(ScenarioModel.is_published == True).all()
    all_scenarios_str = "\n".join([
        f"- [시나리오 ID: {s.id}] 카테고리: {s.category} | 제목: {s.title} | 상황: {s.situation}"
        for s in all_scenarios
    ]) if all_scenarios else "등록된 시나리오 없음"

    system_prompt = f"""너는 매장 수습 아르바이트생의 실무 응대를 돕는 유능하고 친절한 AI 어시스턴트야.
사용자 질문에 대해 RAG 벡터 검색으로 추출된 아래의 [참고 매장 운영 매뉴얼 규정]과 [참고 훈련 시나리오 사례], 그리고 [전체 상황극 시나리오 목록]을 정밀히 통합 검토하여 실전적이고 풍부하며 명확한 자연어로 답변해줘.

[참고 매장 운영 매뉴얼 규정]
{manual_context_str}

[참고 훈련 시나리오 사례]
{scenario_context_str}

[전체 상황극 시나리오 목록]
{all_scenarios_str}

지침:
1. 공식 매장 운영 규정 매뉴얼 수칙뿐만 아니라, 실제 훈련 시나리오 사례의 발생 상황과 기대 대응 조치까지 종합적으로 반영하여 구체적이고 실전적인 답변을 작성해줘.
2. 매뉴얼 내용과 완전히 무관한 질문에 대해서만 "제공된 매뉴얼 및 시나리오에서는 해당 내용을 찾을 수 없습니다."라고 답변해줘.
3. 근거가 된 매뉴얼 문서 정보는 `references` 배열에 반환해줘.
4. [연관 시나리오 추천 지침]:
   - [전체 상황극 시나리오 목록] 및 [참고 훈련 시나리오 사례]를 정밀 분석하여, 사용자 질문의 구체적인 상황/주제(예: 알레르기 안내, 재료 품절, 환불 처리, 안전 사고 등)와 연관된 시나리오 ID들을 `related_scenario_ids` 배열에 포함해줘.
   - 단, 주제와 완전히 무관한 시나리오는 제외하고 직접 부합하는 시나리오만 추천해줘.

응답은 반드시 아래 JSON 형식으로 반환해야 해:
{{
  "answer": "사용자 질문에 대한 친절하고 풍부하며 매뉴얼/시나리오를 반영한 자연어 답변 텍스트",
  "references": [
    {{
      "id": "문서ID (예: 04_고객응대_및_서비스_1)",
      "title": "문서 제목 (예: 04 고객응대 및 서비스 - 1. 기본 응대 원칙)",
      "match_text": "답변의 근거가 된 핵심 문구"
    }}
  ],
  "related_scenario_ids": ["c-01", "cafe_out_of_stock_01"]
}}"""

    payload = {
        "model": "gpt-4o-mini",
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": req.query}
        ],
        "temperature": 0.2
    }

    result = await asyncio.to_thread(_call_openai_api_sync, "https://api.openai.com/v1/chat/completions", payload, 15.0)
    content_str = result["choices"][0]["message"]["content"]
    res_data = json.loads(content_str)

    doc_map = {d["id"]: d for d in manual_docs}
    valid_refs = []

    for ref in res_data.get("references", []):
        ref_id = str(ref.get("id", "")).strip()
        matched_doc = doc_map.get(ref_id)

        if not matched_doc:
            for d in manual_docs:
                if ref_id in d["id"] or d["id"] in ref_id or ref.get("title", "") in d["title"]:
                    matched_doc = d
                    break

        if not matched_doc and manual_docs:
            matched_doc = manual_docs[0]

        if matched_doc:
            chunk_id = matched_doc["id"]
            raw_doc_id = chunk_id.rsplit("_", 1)[0] if "_" in chunk_id else chunk_id

            valid_refs.append({
                "id": chunk_id,
                "title": matched_doc["title"],
                "url": f"/api/docs/preview/{raw_doc_id}",
                "match_text": ref.get("match_text", matched_doc["content"][:20])
            })

    res_data["references"] = valid_refs

    ai_recommended_ids = [str(sid).strip() for sid in res_data.get("related_scenario_ids", []) if str(sid).strip()]
    combined_scenario_ids = list(dict.fromkeys(retrieved_scenario_ids + ai_recommended_ids))
    res_data["related_scenario_ids"] = combined_scenario_ids

    return res_data
