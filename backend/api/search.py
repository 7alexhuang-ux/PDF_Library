"""
PDF Library Knowledge Base System
Search API Router
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..services.meilisearch_indexer import get_indexer


router = APIRouter(prefix="/api/search", tags=["search"])


# ============================================================
# Pydantic Models
# ============================================================

class SearchQuery(BaseModel):
    query: str
    book_id: Optional[str] = None
    limit: int = 20
    offset: int = 0


class SearchHit(BaseModel):
    id: str
    book_id: str
    book_title: str
    page_number: int
    file_path: str
    clean_content: str
    quality_score: float
    total_pages: int
    highlighted_content: Optional[str] = None


class SearchResult(BaseModel):
    query: str
    hits: list
    total: int
    processing_time_ms: int


class IndexResult(BaseModel):
    books_indexed: int
    pages_indexed: int
    errors: list


class MeilisearchStatus(BaseModel):
    healthy: bool
    stats: dict


# ============================================================
# API Endpoints
# ============================================================

@router.get("/status", response_model=MeilisearchStatus)
def get_meilisearch_status():
    """檢查 Meilisearch 狀態"""
    indexer = get_indexer()
    healthy = indexer.is_healthy()
    
    stats = {}
    if healthy:
        stats = indexer.get_stats()
    
    return MeilisearchStatus(healthy=healthy, stats=stats)


@router.post("/setup")
def setup_meilisearch_index():
    """設定 Meilisearch 索引結構"""
    indexer = get_indexer()
    
    if not indexer.is_healthy():
        raise HTTPException(
            status_code=503,
            detail="Meilisearch 服務未啟動，請先執行 meilisearch.exe"
        )
    
    success = indexer.setup_index()
    
    if not success:
        raise HTTPException(status_code=500, detail="設定索引失敗")
    
    return {"message": "索引設定完成"}


@router.post("/", response_model=SearchResult)
def search(request: SearchQuery):
    """執行全文搜尋"""
    indexer = get_indexer()
    
    if not indexer.is_healthy():
        raise HTTPException(
            status_code=503,
            detail="Meilisearch 服務未啟動"
        )
    
    result = indexer.search(
        query=request.query,
        book_id=request.book_id,
        limit=request.limit,
        offset=request.offset
    )
    
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    
    # 處理高亮顯示
    hits = []
    for hit in result["hits"]:
        highlighted = hit.get("_formatted", {}).get("clean_content", "")
        hits.append({
            **hit,
            "highlighted_content": highlighted
        })
    
    return SearchResult(
        query=result["query"],
        hits=hits,
        total=result["total"],
        processing_time_ms=result["processing_time_ms"]
    )


@router.get("/", response_model=SearchResult)
def search_get(
    q: str = Query(..., description="搜尋關鍵字"),
    book_id: Optional[str] = Query(None, description="限定書籍 ID"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """執行全文搜尋 (GET 版本)"""
    return search(SearchQuery(
        query=q,
        book_id=book_id,
        limit=limit,
        offset=offset
    ))


@router.post("/index-all", response_model=IndexResult)
def index_all_books(force: bool = Query(False, description="是否強制重新索引所有書籍")):
    """索引所有已提取 OCR 的書籍"""
    from sqlalchemy.orm import Session
    from ..models.database import get_db, Book
    
    indexer = get_indexer()
    
    if not indexer.is_healthy():
        raise HTTPException(
            status_code=503,
            detail="Meilisearch 服務未啟動，請先執行 meilisearch.exe"
        )
    
    # 如果是強制重刷，先跑一次 setup_index 確保結構正確
    if force:
        indexer.setup_index(delete_existing=True)
    
    result = indexer.index_all_books(force=force)
    
    # 更新資料庫中的索引狀態
    if result["books_indexed"] > 0:
        from ..models.database import SessionLocal
        db = SessionLocal()
        try:
            # 將所有 OCR 已提取的書籍標記為已索引
            db.query(Book).filter(
                Book.ocr_extracted == True
            ).update({Book.meilisearch_indexed: True})
            db.commit()
        finally:
            db.close()
    
    return IndexResult(
        books_indexed=result["books_indexed"],
        pages_indexed=result["pages_indexed"],
        errors=result["errors"]
    )


@router.post("/index/{book_id}")
def index_book(book_id: str):
    """索引單一書籍"""
    indexer = get_indexer()
    
    if not indexer.is_healthy():
        raise HTTPException(
            status_code=503,
            detail="Meilisearch 服務未啟動"
        )
    
    result = indexer.index_book(book_id)
    
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@router.delete("/index/{book_id}")
def delete_book_from_index(book_id: str):
    """從索引中刪除書籍"""
    indexer = get_indexer()
    
    if not indexer.is_healthy():
        raise HTTPException(
            status_code=503,
            detail="Meilisearch 服務未啟動"
        )
    
    result = indexer.delete_book_pages(book_id)
    
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result
