"""
===============================================================================
[매장 매뉴얼 고해상도 PDF 미리보기 서비스 라우터] docs_router.py
===============================================================================

1. 주요 역할:
   - 매장 운영 매뉴얼(.docx)의 고해상도 PDF 미리보기 서빙 및 전체 문서 메타데이터 목록을 서빙합니다.
===============================================================================
"""

import os
import urllib.parse
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from docx import Document

from ...core.database import User
from ...core.security import get_current_user
from .pdf_renderer import get_docs_dir, render_pdf_from_docx, CACHE_DIR

router = APIRouter(prefix="/api/docs", tags=["Document Preview"])


@router.get("/preview/{doc_id}")
async def preview_document(doc_id: str, current_user: User = Depends(get_current_user)):
    """지정 매뉴얼 문서의 고해상도 PDF 미리보기 서빙"""
    decoded_id = urllib.parse.unquote(doc_id).lower().replace(".docx", "").replace(".pdf", "").strip()
    clean_id = doc_id.lower().replace(".docx", "").replace(".pdf", "").strip()
    docs_dir = get_docs_dir()

    docx_path = None
    if os.path.exists(docs_dir):
        for f in os.listdir(docs_dir):
            if f.lower().endswith(".docx"):
                stem = os.path.splitext(f)[0].lower()
                if stem == decoded_id or stem == clean_id:
                    docx_path = os.path.join(docs_dir, f)
                    break

        if not docx_path:
            for f in os.listdir(docs_dir):
                if f.lower().endswith(".docx"):
                    stem = os.path.splitext(f)[0].lower()
                    if decoded_id in stem or stem in decoded_id or clean_id in stem or stem in clean_id:
                        docx_path = os.path.join(docs_dir, f)
                        break

    if not docx_path or not os.path.exists(docx_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"backend/doc/ 경로에서 요청한 문서({doc_id})에 해당되는 매뉴얼 원본(.docx)을 찾을 수 없습니다."
        )

    pdf_filename = f"{os.path.splitext(os.path.basename(docx_path))[0]}.pdf"
    pdf_path = os.path.join(CACHE_DIR, pdf_filename)

    needs_conversion = True
    if os.path.exists(pdf_path):
        docx_mtime = os.path.getmtime(docx_path)
        pdf_mtime = os.path.getmtime(pdf_path)
        if pdf_mtime >= docx_mtime and os.path.getsize(pdf_path) > 2000:
            needs_conversion = False

    if needs_conversion:
        await render_pdf_from_docx(docx_path, pdf_path, clean_id)

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=os.path.basename(pdf_path)
    )


@router.get("/list")
async def list_documents():
    """매장 매뉴얼 전체 목록 및 메타데이터 반환"""
    docs_dir = get_docs_dir()
    result = []
    if os.path.exists(docs_dir):
        for filename in sorted(os.listdir(docs_dir)):
            if filename.lower().endswith((".docx", ".pdf")):
                doc_id = os.path.splitext(filename)[0].lower()
                raw_title = os.path.splitext(filename)[0].replace("_", " ")

                title = raw_title
                filepath = os.path.join(docs_dir, filename)
                if filename.lower().endswith(".docx"):
                    try:
                        doc = Document(filepath)
                        for p in doc.paragraphs:
                            t = p.text.strip()
                            if t and len(t) > 3:
                                title = t[:45]
                                break
                    except Exception:
                        pass

                result.append({
                    "doc_id": doc_id,
                    "title": title,
                    "filename": filename,
                    "type": "매뉴얼 PDF 변환 문서"
                })
    return result
