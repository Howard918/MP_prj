"""
===============================================================================
[AI RAG 하이브리드 벡터 검색 엔진 서비스] rag_engine.py
===============================================================================

1. 주요 역할:
   - DOCX 매장 운영 매뉴얼 텍스트 청킹 및 DB 시나리오 결합 인덱싱을 담당합니다.
   - OpenAI text-embedding-3-small 기반 1536차원 벡터 코사인 유사도 및 키워드 가중치 하이브리드 검색을 실행합니다.
===============================================================================
"""

import os
import zipfile
import math
import xml.etree.ElementTree as ET
from typing import List, Optional
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.database import SessionLocal, ScenarioModel
from ...core.openai_client import _call_openai_api_sync


def extract_docx_paragraphs(docx_path: str) -> List[str]:
    """.docx 오픈 포맷 압축을 해제하여 단락(Paragraph) 텍스트 추출"""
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
    """backend/doc/ 내 DOCX 매뉴얼 문서 청킹 및 가공"""
    docs = []
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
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
                            "content": " ".join(chunk).strip(),
                            "doc_type": "docx"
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
                            "content": " ".join(chunk).strip(),
                            "doc_type": "docx"
                        })
                        chunk = []
                        chunk_num += 1

            if chunk:
                docs.append({
                    "id": f"{doc_id}_{chunk_num}",
                    "title": f"{default_title} - {current_section}",
                    "url": f"/api/docs/preview/{doc_id}",
                    "content": " ".join(chunk).strip(),
                    "doc_type": "docx"
                })

    if not docs:
        docs = [
            {"id": "doc_01", "title": "매장 매뉴얼 기본 수칙", "url": "/api/docs/preview/manual", "content": "모든 고객에게 정중히 인사하며, 품절 및 요청 시 매장 규칙에 따라 대체 메뉴와 안내를 제공해야 합니다.", "doc_type": "docx"}
        ]
    return docs


def load_docs_from_scenarios(db: Optional[Session] = None) -> List[dict]:
    """DB 내 모든 실전 시나리오 데이터를 RAG 벡터 문서 객체로 인덱싱"""
    docs = []
    close_session = False
    if not db:
        db = SessionLocal()
        close_session = True

    try:
        scenarios = db.query(ScenarioModel).all()
        for s in scenarios:
            docs.append({
                "id": f"scenario_{s.id}",
                "doc_id": str(s.id),
                "title": f"훈련 시나리오: {s.title} ({s.category})",
                "url": f"/api/docs/preview/scenario_{s.id}",
                "content": f"시나리오 제목: {s.title}\n업무 카테고리: {s.category}\n발생 상황: {s.situation}\n기대 필수 대응 조치: {s.expected_actions}",
                "doc_type": "scenario"
            })
    except Exception as e:
        print(f"시나리오 RAG 문서 변환 예외 발생: {e}")
    finally:
        if close_session and db:
            db.close()
    return docs


class InMemoryVectorStore:
    """DOCX 매장 매뉴얼 + DB 시나리오 데이터를 결합한 하이브리드 RAG 인메모리 벡터 저장소"""

    def __init__(self):
        self.docs = []
        self.embeddings = []
        self.initialized = False

    def initialize(self, db: Optional[Session] = None):
        """1536차원 벡터 임베딩 생성 및 인덱스 구축"""
        docx_docs = load_docs_from_docx_files()
        scenario_docs = load_docs_from_scenarios(db)

        all_docs = docx_docs + scenario_docs

        if self.initialized and len(self.docs) == len(all_docs):
            return

        self.docs = all_docs
        self.embeddings = []

        if not self.docs:
            return

        payload = {
            "input": [d["content"] for d in self.docs],
            "model": "text-embedding-3-small"
        }
        result = _call_openai_api_sync("https://api.openai.com/v1/embeddings", payload, 30.0)
        for item in result["data"]:
            self.embeddings.append(item["embedding"])
        self.initialized = True

    def search(self, query: str, db: Optional[Session] = None, top_k: int = 6) -> List[dict]:
        """쿼리 벡터화 ➔ 코사인 유사도(70%) + 키워드 스코어(30%) 하이브리드 검색"""
        self.initialize(db)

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

            doc_copy = dict(self.docs[i])
            doc_copy["score"] = final_score
            scored_results.append((final_score, doc_copy))

        scored_results.sort(key=lambda x: x[0], reverse=True)
        return [doc for score, doc in scored_results[:top_k]]


# 전역 RAG 벡터 저장소 싱글톤 객체
vector_store = InMemoryVectorStore()
