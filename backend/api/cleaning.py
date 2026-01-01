"""
PDF Library Knowledge Base System
Cleaning Management API Router
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from ..models.database import get_db, Book, Page
from ..services.ocr_cleaner import get_cleaner


router = APIRouter(prefix="/api/cleaning", tags=["cleaning"])


# ============================================================
# Pydantic Models
# ============================================================

class QualityOverview(BaseModel):
    total_books: int
    quality_distribution: dict
    needs_cleaning: int
    good_quality: int


class BookQualityInfo(BaseModel):
    id: str
    title: str
    total_pages: int
    quality_score: Optional[float]
    ocr_extracted: bool
    basic_cleaned: bool
    ai_cleaned: bool


class PageComparison(BaseModel):
    page_number: int
    raw_content: str
    clean_content: str
    ai_clean_content: Optional[str]
    quality_score: Optional[float]


class CleaningRule(BaseModel):
    wrong: str
    correct: str
    note: Optional[str] = ""


class AddRuleRequest(BaseModel):
    wrong: str
    correct: str
    note: Optional[str] = ""


# ============================================================
# API Endpoints
# ============================================================

@router.get("/overview", response_model=QualityOverview)
def get_quality_overview(db: Session = Depends(get_db)):
    """取得品質總覽"""
    total_books = db.query(Book).filter(Book.ocr_extracted == True).count()
    
    # 品質分佈
    excellent = db.query(Book).filter(Book.quality_score >= 4).count()
    good = db.query(Book).filter(Book.quality_score >= 3, Book.quality_score < 4).count()
    fair = db.query(Book).filter(Book.quality_score >= 2, Book.quality_score < 3).count()
    poor = db.query(Book).filter(Book.quality_score < 2).count()
    unknown = db.query(Book).filter(Book.quality_score == None, Book.ocr_extracted == True).count()
    
    return QualityOverview(
        total_books=total_books,
        quality_distribution={
            "excellent": excellent,
            "good": good,
            "fair": fair,
            "poor": poor,
            "unknown": unknown
        },
        needs_cleaning=poor + fair,
        good_quality=excellent + good
    )


@router.get("/books", response_model=List[BookQualityInfo])
def list_books_by_quality(
    quality: Optional[str] = Query(None, description="Filter: excellent/good/fair/poor"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """依品質列出書籍"""
    query = db.query(Book).filter(Book.ocr_extracted == True)
    
    if quality == "excellent":
        query = query.filter(Book.quality_score >= 4)
    elif quality == "good":
        query = query.filter(Book.quality_score >= 3, Book.quality_score < 4)
    elif quality == "fair":
        query = query.filter(Book.quality_score >= 2, Book.quality_score < 3)
    elif quality == "poor":
        query = query.filter(Book.quality_score < 2)
    
    # 按品質排序（低到高）
    query = query.order_by(Book.quality_score.asc().nullsfirst())
    
    books = query.offset(skip).limit(limit).all()
    
    return [
        BookQualityInfo(
            id=b.id,
            title=b.title,
            total_pages=b.total_pages or 0,
            quality_score=b.quality_score,
            ocr_extracted=b.ocr_extracted,
            basic_cleaned=b.basic_cleaned,
            ai_cleaned=b.ai_cleaned
        ) for b in books
    ]


@router.get("/books/{book_id}/compare", response_model=List[PageComparison])
def compare_cleaning(
    book_id: str,
    page_start: int = Query(1, ge=1),
    page_end: Optional[int] = Query(None),
    db: Session = Depends(get_db)
):
    """比較清理效果"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    query = db.query(Page).filter(Page.book_id == book_id)
    query = query.filter(Page.page_number >= page_start)
    
    if page_end:
        query = query.filter(Page.page_number <= page_end)
    
    pages = query.order_by(Page.page_number).limit(10).all()
    
    return [
        PageComparison(
            page_number=p.page_number,
            raw_content=p.raw_content or "",
            clean_content=p.clean_content or "",
            ai_clean_content=p.ai_clean_content,
            quality_score=p.quality_score
        ) for p in pages
    ]


@router.get("/rules", response_model=List[CleaningRule])
def get_cleaning_rules():
    """取得所有清理規則"""
    cleaner = get_cleaner()
    rules = cleaner.get_corrections_list()
    
    return [
        CleaningRule(
            wrong=r.get("wrong", ""),
            correct=r.get("correct", ""),
            note=r.get("note", "")
        ) for r in rules
    ]


@router.post("/rules")
def add_cleaning_rule(request: AddRuleRequest):
    """新增清理規則"""
    cleaner = get_cleaner()
    
    success = cleaner.add_correction(
        wrong=request.wrong,
        correct=request.correct,
        note=request.note or ""
    )
    
    if not success:
        raise HTTPException(status_code=500, detail="新增規則失敗")
    
    return {"message": f"已新增規則: {request.wrong} → {request.correct}"}


@router.post("/rules/reload")
def reload_cleaning_rules():
    """重新載入清理規則"""
    cleaner = get_cleaner()
    cleaner.reload_config()
    return {"message": "規則已重新載入"}


@router.post("/books/{book_id}/reclean")
def reclean_book(book_id: str, db: Session = Depends(get_db)):
    """重新清理書籍（使用最新規則）"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    cleaner = get_cleaner()
    pages = db.query(Page).filter(Page.book_id == book_id).all()
    
    total_quality = 0
    count = 0
    
    for page in pages:
        if page.raw_content:
            page.clean_content = cleaner.clean_text(page.raw_content)
            quality, _ = cleaner.calculate_quality_score(page.raw_content)
            page.quality_score = quality
            page.clean_version += 1
            total_quality += quality
            count += 1
    
    if count > 0:
        book.quality_score = total_quality / count
    
    book.basic_cleaned = True
    db.commit()
    
    return {
        "message": f"已重新清理 {count} 頁",
        "new_quality_score": book.quality_score
    }


@router.post("/books/{book_id}/ai-clean")
def ai_clean_book(book_id: str, db: Session = Depends(get_db)):
    """AI 進階清理（模擬，實際需要 LLM）"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    # TODO: 實際的 AI 清理需要整合 LLM
    # 這裡先標記狀態
    
    return {
        "message": "AI 清理功能將在 Phase 4 整合 LLM 後完整實作",
        "note": "目前可使用基本清理規則"
    }
