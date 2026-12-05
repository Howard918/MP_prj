"""
===============================================================================
[모듈 개요] AI 프록시 및 RAG 기반 매뉴얼 어시스턴트 서비스 라우터 (ai.py)
===============================================================================

1. 주요 역할 및 아키텍처:
   - 본 모듈은 클라이언트(Flutter)와 OpenAI API 간의 백엔드 프록시(AI Proxy) 역할을 수행하며,
     동시에 DOCX 매장 매뉴얼 기반의 RAG(Retrieval-Augmented Generation) 어시스턴트 기능 및
     OpenAI Function Calling 기반 시나리오 자동 생성 기능을 제공합니다.
   - 클라이언트에 OpenAI API Key를 노출하지 않고 백엔드 서버에서 보안성을 확보한 상태로 AI API를 호출합니다.

2. 전체 시스템 구조 및 처리 흐름 (Workflow):
   [클라이언트 요청]
         │
         ├─► [섹션 1] /ai/chat : 실시간 아르바이트 응대 상황극 대화 생성 (gpt-4o-mini)
         │
         ├─► [섹션 2] /ai/evaluate : 상황극 대화 기록 기반 각 필수 대응 조치 항목별 완수 평가 (gpt-4o-mini)
         │
         ├─► [섹션 3] /ai/generate-scenario : OpenAI Function Calling(Tools) 기반 보고 사례 분석 & 시나리오/내부 매뉴얼 자동 세팅
         │
         └─► [섹션 4] /ai/search : 매장 매뉴얼 RAG 검색 파이프라인
===============================================================================
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional
import urllib.request
import urllib.error
import json
import asyncio
import math
import os
import zipfile
import xml.etree.ElementTree as ET

from ..config import settings
from ..schemas import ChatMessageSchema, SearchRequest, RagResponseSchema, GenerateScenarioRequest
from ..security import get_current_user
from ..models import User

router = APIRouter(prefix="/ai", tags=["AI Proxy"])


# =============================================================================
# [요청/응답 데이터 모델 정의]
# =============================================================================

class ChatRequest(BaseModel):
    """실시간 상황극 대화 요청 스키마"""
    messages: List[ChatMessageSchema]
    temperature: Optional[float] = 0.7

class EvaluationRequest(BaseModel):
    """상황극 평가 요청 스키마"""
    messages: List[ChatMessageSchema]
    criteria: str


# =============================================================================
# [공통 헬퍼] OpenAI REST API 동기 호출 함수
# =============================================================================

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


# =============================================================================
# [섹션 1] 상황극 대화 및 평가 API 엔드포인트
# =============================================================================

@router.post("/chat")
async def ai_chat(req: ChatRequest, current_user: User = Depends(get_current_user)):
    """
    [POST] /ai/chat : 백엔드 OpenAI Chat Completions 프록시 엔드포인트
    """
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
    """
    [POST] /ai/evaluate : 개별 필수 대응 조치 항목별 완수 여부 정밀 평가 엔드포인트
    """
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


# =============================================================================
# [섹션 2] OpenAI Function Calling 기반 보고 사례 분석 & 시나리오/내부 매뉴얼 문서 자동 세팅
# =============================================================================

@router.post("/generate-scenario")
async def generate_scenario_ai(req: GenerateScenarioRequest, current_user: User = Depends(get_current_user)):
    """
    [POST] /ai/generate-scenario : OpenAI Function Calling(Tools) 기반 보고 사례 분석 및 시나리오/내부 매뉴얼 자동 세팅 엔드포인트

    [진행 순서 및 AI Function Call 메커니즘]
    1. 사용자의 보고 내용/현장 사례 텍스트(req.text) 수신
    2. OpenAI Tools(Function Calling) 도구 구조체(`generate_scenario_draft`) 정의:
       - category: 매장 업무 카테고리
       - title: 상황극 훈련 제목
       - situation: 수습생과 고객 간 구체적 상황 설명
       - action_items: 필수 대응 조치 항목 리스트 (최소 3개)
       - recommended_docs: 상황극과 직접 연관된 내부 매장 매뉴얼 문서 ID 목록 (적합 문서 없으면 빈 배열)
    3. OpenAI Chat Completions API를 Function Calling으로 호출
    4. 반환된 tool_calls 내 인자를 파싱하여 정형 시나리오 객체로 반환
    """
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


# =============================================================================
# [섹션 3] DOCX 매뉴얼 파싱, 청킹 및 RAG 인메모리 벡터 저장소
# =============================================================================

def extract_docx_paragraphs(docx_path: str) -> List[str]:
    paragraphs = []
    try:
        with zipfile.ZipFile(docx_path, 'r') as zf:
            if 'word/document.xml' in zf.namelist():
                xml_content = zf.read('word/document.xml')
                tree = ET.fromstring(xml_content)
                ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                for p in tree.findall('.//w:p', ns):
                    texts = [node.text for node in p.findall('.//w:t', ns) if node.text]
                    if texts:
                        full_p = "".join(texts).strip()
                        if full_p:
                            paragraphs.append(full_p)
    except Exception as e:
        print(f"DOCX 텍스트 추출 예외 발생: {e}")
    return paragraphs


def load_docs_from_docx_files() -> List[dict]:
    docs = []
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    docs_dir = os.path.join(base_dir, "doc")
    if not os.path.exists(docs_dir):
        docs_dir = os.path.abspath(os.path.join(base_dir, "..", "assets", "doc"))

    if os.path.exists(docs_dir):
        docx_files = [f for f in os.listdir(docs_dir) if f.lower().endswith(".docx")]
        for filename in docx_files:
            filepath = os.path.join(docs_dir, filename)
            doc_id = os.path.splitext(filename)[0].lower()
            default_title = os.path.splitext(filename)[0].replace("_", " ")

            paras = extract_docx_paragraphs(filepath)
            current_section = default_title
            chunk = []
            chunk_num = 1

            for p in paras:
                if p[0].isdigit() and ('. ' in p[:4] or ' ' in p[:3]):
                    if chunk:
                        docs.append({
                            "id": f"{doc_id}_{chunk_num}",
                            "title": f"{default_title} - {current_section}",
                            "url": f"/api/docs/preview/{doc_id}",
                            "content": " ".join(chunk).strip()
                        })
                        chunk = []
                        chunk_num += 1
                    current_section = p
                else:
                    chunk.append(p)
                    if len(" ".join(chunk)) >= 140:
                        docs.append({
                            "id": f"{doc_id}_{chunk_num}",
                            "title": f"{default_title} - {current_section}",
                            "url": f"/api/docs/preview/{doc_id}",
                            "content": " ".join(chunk).strip()
                        })
                        chunk = []
                        chunk_num += 1

            if chunk:
                docs.append({
                    "id": f"{doc_id}_{chunk_num}",
                    "title": f"{default_title} - {current_section}",
                    "url": f"/api/docs/preview/{doc_id}",
                    "content": " ".join(chunk).strip()
                })

    if not docs:
        docs = [
            {"id": "doc_01", "title": "매장 매뉴얼 기본 수칙", "url": "/api/docs/preview/manual", "content": "모든 고객에게 정중히 인사하며, 품절 및 요청 시 매장 규칙에 따라 대체 메뉴와 안내를 제공해야 합니다."}
        ]
    return docs


class InMemoryVectorStore:
    def __init__(self):
        self.docs = []
        self.embeddings = []
        self.initialized = False

    def initialize(self):
        if self.initialized:
            return
        self.docs = load_docs_from_docx_files()

        payload = {
            "input": [d["content"] for d in self.docs],
            "model": "text-embedding-3-small"
        }
        result = _call_openai_api_sync("https://api.openai.com/v1/embeddings", payload, 30.0)
        for item in result["data"]:
            self.embeddings.append(item["embedding"])
        self.initialized = True

    def search(self, query: str, top_k: int = 4) -> List[dict]:
        self.initialize()

        raw_query = query.strip()
        query_terms = [w.strip() for w in raw_query.split() if len(w.strip()) > 0]

        expanded_query = raw_query
        keyword_expansions = {
            "서비스": "서비스 고객 응대 손님 친절 인사 고객케어 컴플레인 예절 수칙",
            "복장": "복장 유니폼 용모 손톱 머리망 앞치마 용모수칙 착용",
            "환불": "환불 결제 취소 영수증 교환 정산 POS 변경",
            "위생": "위생 식품안전 소독 청결 손씻기 교차오염 복장",
            "음료": "음료 제조 레시피 사이즈 정량 오제조 메뉴",
            "장비": "장비 시설 머신 고장 점검 수리 수칙 가동중단",
            "개점": "개점 마감 시재 금고 경보기 오픈 준비 수칙",
            "마감": "마감 개점 금고 시재 정산 청소 영업종료",
            "안전": "안전 화상 사고 응급처치 소화기 대피 비상대응",
            "발주": "발주 재고 검수 입고 보관 소비기한 유통기한",
            "POS": "POS 금전 정산 카드 현금 영수증 중복결제 시재",
            "손님": "고객 손님 응대 인사 불만 케어 서비스 안내",
        }
        for kw, exp in keyword_expansions.items():
            if kw in raw_query:
                expanded_query += " " + exp

        payload = {"input": expanded_query, "model": "text-embedding-3-small"}
        result = _call_openai_api_sync("https://api.openai.com/v1/embeddings", payload, 10.0)
        q_emb = result["data"][0]["embedding"]

        scored_results = []
        for i, doc_emb in enumerate(self.embeddings):
            dot_product = sum(a * b for a, b in zip(q_emb, doc_emb))
            norm_q = math.sqrt(sum(a * a for a in q_emb))
            norm_d = math.sqrt(sum(b * b for b in doc_emb))
            cosine_sim = dot_product / (norm_q * norm_d) if norm_q and norm_d else 0.0

            doc_title = self.docs[i]["title"]
            doc_content = self.docs[i]["content"]

            keyword_score = 0.0
            for term in query_terms:
                if term in doc_title:
                    keyword_score += 0.35
                if term in doc_content:
                    keyword_score += 0.15

            final_score = (0.7 * cosine_sim) + (0.3 * min(keyword_score, 1.0))
            scored_results.append((final_score, self.docs[i]))

        scored_results.sort(key=lambda x: x[0], reverse=True)
        return [doc for score, doc in scored_results[:top_k]]


vector_store = InMemoryVectorStore()


# =============================================================================
# [섹션 4] RAG 기반 매뉴얼 AI 어시스턴트 검색 엔드포인트
# =============================================================================

@router.post("/search", response_model=RagResponseSchema)
async def ai_search_rag(
    req: SearchRequest,
    current_user: User = Depends(get_current_user)
):
    retrieved_docs = await asyncio.to_thread(vector_store.search, req.query, 4)

    context_str = "\n\n".join([f"[{d['id']}] {d['title']}: {d['content']}" for d in retrieved_docs])

    system_prompt = f"""너는 backend/doc/ 매뉴얼을 따르는 매장의 수습 아르바이트생을 돕는 친절하고 유능한 AI 어시스턴트야.
사용자가 '서비스', '복장', '위생', '환불'과 같은 단발성 키워드나 유의어, 질문을 입력했을 때 아래의 [참고 매뉴얼 문서]를 바탕으로 이해하기 쉽고 자연스럽게 맥락을 정돈하여 친절하고 풍부하게 자연어로 답변해줘.

[참고 매뉴얼 문서]
{context_str}

지침:
1. 사용자가 단발성 단어나 동의어를 입력하더라도 [참고 매뉴얼 문서]에 관련 지침이 포함되어 있다면 절대 "찾을 수 없습니다"라고 답변하지 말고 관련 핵심 수칙을 친절히 정돈해서 설명해줘.
2. 매뉴얼 내용과 완전히 무관한 질문(예: 주식, 우주, 연예인 관련 질문)에 대해서만 "제공된 매뉴얼에서는 해당 내용을 찾을 수 없습니다."라고 답변해줘.

응답은 반드시 아래 JSON 형식으로 반환해야 해:
{{
  "answer": "사용자 질문에 대한 자연스럽고 친절하며 풍부한 자연어 답변 텍스트",
  "references": [
    {{
      "id": "문서ID (예: 04_고객응대_및_서비스_1)",
      "title": "문서 제목 (예: 04 고객응대 및 서비스 - 1. 기본 응대 원칙)",
      "match_text": "답변의 근거가 된 핵심 문구 (매뉴얼 내용 중 15자 내외 발췌)"
    }}
  ]
}}"""

    payload = {
        "model": "gpt-4o-mini",
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": req.query}
        ],
        "temperature": 0.3
    }

    result = await asyncio.to_thread(_call_openai_api_sync, "https://api.openai.com/v1/chat/completions", payload, 15.0)
    content_str = result["choices"][0]["message"]["content"]
    res_data = json.loads(content_str)

    doc_map = {d["id"]: d for d in retrieved_docs}
    valid_refs = []

    for ref in res_data.get("references", []):
        ref_id = str(ref.get("id", "")).strip()
        matched_doc = doc_map.get(ref_id)

        if not matched_doc:
            for d in retrieved_docs:
                if ref_id in d["id"] or d["id"] in ref_id or ref.get("title", "") in d["title"]:
                    matched_doc = d
                    break

        if not matched_doc and retrieved_docs:
            matched_doc = retrieved_docs[0]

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
    return res_data
