"""
PDF Library Knowledge Base System
Books API Router
"""
import os
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks, Response
from sqlalchemy.orm import Session
from pydantic import BaseModel
import fitz  # PyMuPDF
import io

from ..models.database import get_db, Book, Page, init_db
from ..services.pdf_extractor import get_extractor
from ..services.ocr_cleaner import get_cleaner
from ..utils.chinese_converter import convert_to_traditional

router = APIRouter(prefix="/api/books", tags=["books"])


# ============================================================
# Pydantic Models
# ============================================================

class BookInfo(BaseModel):
    id: str
    title: str
    file_path: str
    file_size: Optional[int] = None
    total_pages: Optional[int] = None
    category: Optional[str] = None
    quality_score: Optional[float] = None
    ocr_extracted: bool = False
    basic_cleaned: bool = False
    ai_cleaned: bool = False
    meilisearch_indexed: bool = False
    faiss_indexed: bool = False
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class PageContent(BaseModel):
    id: str
    book_id: str
    page_number: int
    raw_content: Optional[str] = None
    clean_content: Optional[str] = None
    quality_score: Optional[float] = None
    
    class Config:
        from_attributes = True


class ScanRequest(BaseModel):
    directory: str


class ScanResult(BaseModel):
    total_found: int
    new_books: int
    existing_books: int
    books: List[dict]


class ExtractRequest(BaseModel):
    book_id: str


class ExtractResult(BaseModel):
    book_id: str
    total_pages: int
    extracted_pages: int
    status: str


class StatsResponse(BaseModel):
    total_books: int
    total_pages: int
    ocr_extracted: int
    basic_cleaned: int
    meilisearch_indexed: int
    faiss_indexed: int
    quality_scores: dict


class FolderNode(BaseModel):
    name: str
    full_path: str
    type: str  # 'folder' or 'book'
    book_id: Optional[str] = None
    children: List['FolderNode'] = []
    ocr_extracted: bool = False
    basic_cleaned: bool = False
    meilisearch_indexed: bool = False
    faiss_indexed: bool = False
    quality_score: Optional[float] = None


FolderNode.update_forward_refs()


# ============================================================
# API Endpoints
# ============================================================

@router.get("/", response_model=List[BookInfo])
def list_books(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    category: Optional[str] = None,
    ocr_extracted: Optional[bool] = None,
    db: Session = Depends(get_db)
):
    """列出所有書籍"""
    query = db.query(Book)
    
    if category:
        query = query.filter(Book.category == category)
    if ocr_extracted is not None:
        query = query.filter(Book.ocr_extracted == ocr_extracted)
    
    books = query.offset(skip).limit(limit).all()
    return books


@router.get("/stats", response_model=StatsResponse)
def get_stats(db: Session = Depends(get_db)):
    """取得統計資訊"""
    total_books = db.query(Book).count()
    total_pages = db.query(Page).count()
    ocr_extracted = db.query(Book).filter(Book.ocr_extracted == True).count()
    basic_cleaned = db.query(Book).filter(Book.basic_cleaned == True).count()
    meilisearch_indexed = db.query(Book).filter(Book.meilisearch_indexed == True).count()
    faiss_indexed = db.query(Book).filter(Book.faiss_indexed == True).count()
    
    # 品質分佈
    quality_scores = {
        "excellent": db.query(Book).filter(Book.quality_score >= 4).count(),
        "good": db.query(Book).filter(Book.quality_score >= 3, Book.quality_score < 4).count(),
        "fair": db.query(Book).filter(Book.quality_score >= 2, Book.quality_score < 3).count(),
        "poor": db.query(Book).filter(Book.quality_score < 2).count(),
        "unknown": db.query(Book).filter(Book.quality_score == None).count(),
    }
    
    return StatsResponse(
        total_books=total_books,
        total_pages=total_pages,
        ocr_extracted=ocr_extracted,
        basic_cleaned=basic_cleaned,
        meilisearch_indexed=meilisearch_indexed,
        faiss_indexed=faiss_indexed,
        quality_scores=quality_scores
    )


@router.get("/tree")
def get_book_tree(db: Session = Depends(get_db)):
    """取得書籍的目錄樹狀結構"""
    books = db.query(Book).all()
    if not books:
        return []

    root_nodes = {}

    for book in books:
        path = Path(book.file_path)
        parts = path.parts
        
        current_level = root_nodes
        
        for i, part in enumerate(parts):
            # 建立當前節點的完整路徑
            # 使用 Path 重新組成，避免手動拼接斜線錯誤
            sub_path = Path(*parts[:i+1])
            current_path = str(sub_path)
            
            is_file = (i == len(parts) - 1)
            
            if part not in current_level:
                node = {
                    "name": part,
                    "full_path": current_path,
                    "type": "folder" if not is_file else "book",
                    "children": {}
                }
                if is_file:
                    node["book_id"] = book.id
                    node["ocr_extracted"] = book.ocr_extracted
                    node["basic_cleaned"] = book.basic_cleaned
                    node["meilisearch_indexed"] = book.meilisearch_indexed
                    node["faiss_indexed"] = book.faiss_indexed
                    node["quality_score"] = book.quality_score
                
                current_level[part] = node
            
            current_level = current_level[part]["children"]

    # 2. 將字典嵌套轉換為列表嵌套 (遞迴)
    def dict_to_list(d):
        result = []
        # 將 key 排序，確保顯示順序一致 (資料夾優先，接著按名稱)
        sorted_keys = sorted(d.keys(), key=lambda x: (d[x]["type"] != "folder", x))
        
        for key in sorted_keys:
            node = d[key]
            children_dict = node.pop("children")
            node["children"] = dict_to_list(children_dict)
            result.append(node)
        return result

    return dict_to_list(root_nodes)


@router.get("/{book_id}", response_model=BookInfo)
def get_book(book_id: str, db: Session = Depends(get_db)):
    """取得單一書籍詳情"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    # 確保返回繁體標題
    book.title = convert_to_traditional(book.title)
    return book


@router.get("/{book_id}/pages", response_model=List[PageContent])
def get_book_pages(
    book_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """取得書籍的頁面列表"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    pages = db.query(Page).filter(Page.book_id == book_id)\
        .order_by(Page.page_number)\
        .offset(skip).limit(limit).all()
    
    # 即時轉換為繁體顯示給前端
    for page in pages:
        page.raw_content = convert_to_traditional(page.raw_content)
        page.clean_content = convert_to_traditional(page.clean_content)
        if hasattr(page, 'ai_clean_content') and page.ai_clean_content:
            page.ai_clean_content = convert_to_traditional(page.ai_clean_content)
            
    return pages


@router.get("/{book_id}/chunks")
def get_book_chunks(book_id: str, db: Session = Depends(get_db)):
    """取得書籍的 RAG 分塊預覽"""
    from ..services.rag_service import get_rag_service
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    rag = get_rag_service()
    chunks = rag.get_book_chunks(book_id)
    return chunks


@router.get("/{book_id}/pages/{page_number}", response_model=PageContent)
def get_page(book_id: str, page_number: int, db: Session = Depends(get_db)):
    """取得單一頁面內容"""
    page = db.query(Page).filter(
        Page.book_id == book_id,
        Page.page_number == page_number
    ).first()
    
    if not page:
        raise HTTPException(status_code=404, detail="頁面不存在")
    
    return page


@router.post("/scan", response_model=ScanResult)
def scan_directory(request: ScanRequest, db: Session = Depends(get_db)):
    """掃描目錄中的 PDF 檔案"""
    extractor = get_extractor()
    
    try:
        pdf_files = extractor.scan_directory(request.directory)
    except FileNotFoundError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    new_books = []
    existing_count = 0
    
    for pdf_info in pdf_files:
        file_path = pdf_info["file_path"]
        
        # 檢查是否已存在
        existing = db.query(Book).filter(Book.file_path == file_path).first()
        if existing:
            existing_count += 1
            continue
        
        # 取得詳細資訊
        try:
            detail = extractor.get_pdf_info(file_path)
            
            # 產生 ID
            book_count = db.query(Book).count()
            book_id = f"book_{book_count + len(new_books) + 1:05d}"
            
            new_books.append({
                "id": book_id,
                "title": detail["title"],
                "file_path": file_path,
                "file_size": detail["file_size"],
                "total_pages": detail["total_pages"],
            })
        except Exception as e:
            print(f"無法讀取 PDF 資訊: {file_path}, 錯誤: {e}")
    
    return ScanResult(
        total_found=len(pdf_files),
        new_books=len(new_books),
        existing_books=existing_count,
        books=new_books
    )


@router.post("/import")
def import_books(books: List[dict], db: Session = Depends(get_db)):
    """匯入書籍到資料庫"""
    imported = 0
    
    for book_data in books:
        # 檢查是否已存在
        existing = db.query(Book).filter(Book.file_path == book_data["file_path"]).first()
        if existing:
            continue
        
        book = Book(
            id=book_data["id"],
            title=book_data["title"],
            file_path=book_data["file_path"],
            file_size=book_data.get("file_size"),
            total_pages=book_data.get("total_pages"),
            ocr_extracted=False,
            basic_cleaned=False
        )
        db.add(book)
        imported += 1
    
    db.commit()
    
    return {"imported": imported, "message": f"成功匯入 {imported} 本書籍"}


def _extract_book_task(book_id: str):
    """背景任務：提取書籍 OCR"""
    from ..models.database import SessionLocal
    
    db = SessionLocal()
    try:
        book = db.query(Book).filter(Book.id == book_id).first()
        if not book:
            return
        
        extractor = get_extractor()
        cleaner = get_cleaner()
        
        total_quality = 0
        page_count = 0
        
        for page_data in extractor.extract_pages(book.file_path):
            page_num = page_data["page_number"]
            raw_content = page_data["content"]
            
            # 清理文字
            clean_content = cleaner.clean_text(raw_content)
            
            # 將提取內容存入資料庫前先轉為繁體
            raw_content_trad = convert_to_traditional(raw_content)
            clean_content_trad = convert_to_traditional(clean_content)
            
            # 計算品質
            quality, _ = cleaner.calculate_quality_score(raw_content)
            
            # 建立頁面記錄
            page_id = f"{book_id}_page_{page_num:04d}"
            
            existing_page = db.query(Page).filter(Page.id == page_id).first()
            if existing_page:
                existing_page.raw_content = raw_content_trad
                existing_page.clean_content = clean_content_trad
                existing_page.quality_score = quality
            else:
                page = Page(
                    id=page_id,
                    book_id=book_id,
                    page_number=page_num,
                    raw_content=raw_content_trad,
                    clean_content=clean_content_trad,
                    quality_score=quality,
                    clean_version=1
                )
                db.add(page)
            
            total_quality += quality
            page_count += 1
        
        # 更新書籍狀態
        book.ocr_extracted = True
        book.basic_cleaned = True
        if page_count > 0:
            book.quality_score = total_quality / page_count
        
        db.commit()
        
    except Exception as e:
        print(f"提取失敗: {book_id}, 錯誤: {e}")
        db.rollback()
    finally:
        db.close()


@router.post("/{book_id}/extract", response_model=ExtractResult)
def extract_book(
    book_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """提取書籍的 OCR 文字（背景執行）"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    # 加入背景任務
    background_tasks.add_task(_extract_book_task, book_id)
    
    return ExtractResult(
        book_id=book_id,
        total_pages=book.total_pages or 0,
        extracted_pages=0,
        status="processing"
    )


@router.post("/extract-all")
def extract_all_books(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """提取所有未處理書籍的 OCR"""
    books = db.query(Book).filter(Book.ocr_extracted == False).all()
    
    for book in books:
        background_tasks.add_task(_extract_book_task, book.id)
    
    return {
        "message": f"已排程 {len(books)} 本書籍的 OCR 提取",
        "book_ids": [b.id for b in books]
    }


def _turbo_process_all_task():
    """背景任務：一鍵全自動索引 (OCR -> Meilisearch -> FAISS)"""
    from ..models.database import SessionLocal, Book
    from ..services.meilisearch_indexer import get_indexer
    from ..services.rag_service import get_rag_service
    
    db = SessionLocal()
    try:
        # 1. 提取 OCR (針對所有未提取書籍)
        books_to_extract = db.query(Book).filter(Book.ocr_extracted == False).all()
        print(f"[Turbo] 開始提取 {len(books_to_extract)} 本書籍的 OCR...")
        for book in books_to_extract:
            _extract_book_task(book.id)
            
        # 重新整理資料庫連線或物件狀態
        db.expire_all()
        
        # 2. 全文搜尋索引 (Meilisearch)
        print("[Turbo] 開始同步 Meilisearch 索引...")
        indexer = get_indexer()
        if indexer.is_healthy():
            indexer.setup_index(delete_existing=True) 
            indexer.index_all_books(force=True)
            db.query(Book).filter(Book.ocr_extracted == True).update({Book.meilisearch_indexed: True})
            db.commit()

        # 3. AI 向量索引 (FAISS)
        print("[Turbo] 開始同步 AI 向量索引 (FAISS)...")
        rag = get_rag_service()
        rag.index_all_books(force=True)
        db.query(Book).filter(Book.ocr_extracted == True).update({Book.faiss_indexed: True})
        db.commit()
        
        print("[Turbo] 一鍵全自動索引任務完成！")
        
    except Exception as e:
        print(f"[Turbo] 任務執行失敗: {e}")
    finally:
        db.close()


@router.post("/turbo-all")
def turbo_process_all(background_tasks: BackgroundTasks):
    """啟動一鍵全自動索引 (OCR + 搜尋索引 + AI 索引)"""
    background_tasks.add_task(_turbo_process_all_task)
    return {"message": "🚀 任務已向排程遞交：將依序執行 OCR、搜尋索引與 AI 索引。請在後台等待完成。"}


@router.delete("/{book_id}")
def delete_book(book_id: str, db: Session = Depends(get_db)):
    """刪除書籍（包含所有頁面）"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    # 刪除關聯的頁面
    db.query(Page).filter(Page.book_id == book_id).delete()
    db.delete(book)
    db.commit()
    
    return {"message": f"已刪除書籍 {book_id}"}


@router.get("/{book_id}/preview/{page_number}")
def get_page_preview(book_id: str, page_number: int, db: Session = Depends(get_db)):
    """獲取 PDF 指定頁面的圖片預覽"""
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    file_path = Path(book.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"找不到 PDF 檔案: {book.file_path}")
    
    try:
        # 開啟 PDF
        doc = fitz.open(str(file_path))
        
        # 頁碼是 1-indexed, fitz 是 0-indexed
        if page_number < 1 or page_number > len(doc):
            doc.close()
            raise HTTPException(status_code=400, detail=f"頁碼超出範圍 (1-{len(doc)})")
        
        page = doc.load_page(page_number - 1)
        
        # 渲染為圖片 (300 DPI 比較清晰)
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        img_data = pix.tobytes("png")
        
        doc.close()
        
        return Response(content=img_data, media_type="image/png")
        
    except Exception as e:
        print(f"渲染 PDF 預覽失敗: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class OpenFileRequest(BaseModel):
    page_number: int = 1

@router.post("/{book_id}/open")
def open_local_file(book_id: str, request: OpenFileRequest, db: Session = Depends(get_db)):
    """在伺服器端使用預設程式開啟本地 PDF 檔案"""
    import os
    import platform
    import subprocess
    
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="書籍不存在")
    
    file_path = Path(book.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"找不到 PDF 檔案: {book.file_path}")
    
    try:
        # 根據作業系統使用不同方式開啟
        if platform.system() == "Windows":
            # Windows 下開啟 PDF 並跳頁的幾種嘗試方式
            success = False
            
            # 方式 1: 嘗試使用 Acrobat 參數語句 (最適用於 Acrobat / Foxit)
            try:
                # 注意：start "" "路徑" 參數，後面帶參數
                # 語法：start "" "C:\test.pdf" /A "page=5"
                subprocess.run(['cmd', '/c', 'start', '', str(file_path), '/A', f'page={request.page_number}'], check=True)
                success = True
            except Exception as e:
                print(f"嘗試 Acrobat 參數開啟失敗: {e}")

            if not success:
                # 方式 2: 使用 os.startfile 直接開啟 (不支援跳頁，但最保險)
                os.startfile(str(file_path))
                return {"message": "已開啟檔案 (您的 PDF 閱讀器可能不支援自動跳頁參數)"}
            
            return {"message": f"已嘗試開啟檔案並跳轉至第 {request.page_number} 頁"}
            
        elif platform.system() == "Darwin":  # macOS
            # macOS 的 open 命令支援 --args，但大多數 PDF 閱讀器不配合
            subprocess.run(["open", str(file_path)])
            return {"message": "已開啟檔案 (macOS 暫不支援自動跳頁)"}
        else:  # Linux
            subprocess.run(["xdg-open", str(file_path)])
            return {"message": "已開啟檔案"}
            
    except Exception as e:
        print(f"開啟 PDF 失敗: {e}")
        raise HTTPException(status_code=500, detail=f"無法開啟檔案: {str(e)}")
