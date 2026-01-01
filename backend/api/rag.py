"""
PDF Library Knowledge Base System
RAG API Router
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..services.rag_service import get_rag_service


router = APIRouter(prefix="/api/rag", tags=["rag"])


# ============================================================
# Pydantic Models
# ============================================================

class AskRequest(BaseModel):
    question: str
    llm_provider: str = "ollama"
    model: str = "llama2"
    top_k: int = 5
    search_mode: str = "hybrid"  # hybrid, vector
    custom_prompt: Optional[str] = None


class AskResponse(BaseModel):
    answer: str
    sources: list
    context_used: int


class SearchRequest(BaseModel):
    query: str
    top_k: int = 10


class SearchResult(BaseModel):
    results: list
    total: int


class IndexResult(BaseModel):
    books_indexed: int
    chunks_indexed: int
    errors: list


class RAGStats(BaseModel):
    total_vectors: int
    total_documents: int
    embedding_model: str
    index_path: str


# ============================================================
# API Endpoints
# ============================================================

@router.get("/stats", response_model=RAGStats)
def get_rag_stats():
    """取得 RAG 索引統計"""
    rag = get_rag_service()
    stats = rag.get_stats()
    return RAGStats(**stats)


@router.post("/ask", response_model=AskResponse)
def ask_question(request: AskRequest):
    """RAG 問答"""
    rag = get_rag_service()
    
    result = rag.ask(
        question=request.question,
        llm_provider=request.llm_provider,
        model=request.model,
        top_k=request.top_k,
        search_mode=request.search_mode,
        custom_prompt=request.custom_prompt
    )
    
    return AskResponse(
        answer=result["answer"],
        sources=result["sources"],
        context_used=result["context_used"]
    )


@router.post("/search", response_model=SearchResult)
def semantic_search(request: SearchRequest):
    """語義搜尋"""
    rag = get_rag_service()
    
    results = rag.search(
        query=request.query,
        top_k=request.top_k
    )
    
    return SearchResult(
        results=results,
        total=len(results)
    )


@router.get("/search", response_model=SearchResult)
def semantic_search_get(
    q: str = Query(..., description="搜尋關鍵字"),
    top_k: int = Query(10, ge=1, le=50)
):
    """語義搜尋 (GET 版本)"""
    return semantic_search(SearchRequest(query=q, top_k=top_k))


@router.post("/index/{book_id}")
def index_book(book_id: str):
    """索引單一書籍到 FAISS"""
    rag = get_rag_service()
    
    result = rag.index_book(book_id)
    
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@router.post("/index-all", response_model=IndexResult)
def index_all_books(force: bool = Query(False, description="是否強制重新建立 AI 索引")):
    """索引所有已提取 OCR 的書籍"""
    rag = get_rag_service()
    
    result = rag.index_all_books(force=force)
    
    # 更新資料庫中的索引狀態
    if result["books_indexed"] > 0:
        from ..models.database import SessionLocal, Book
        db = SessionLocal()
        try:
            # 將所有 OCR 已提取的書籍標記為已索引
            db.query(Book).filter(
                Book.ocr_extracted == True
            ).update({Book.faiss_indexed: True})
            db.commit()
        finally:
            db.close()
    
    return IndexResult(
        books_indexed=result["books_indexed"],
        chunks_indexed=result["chunks_indexed"],
        errors=result["errors"]
    )
