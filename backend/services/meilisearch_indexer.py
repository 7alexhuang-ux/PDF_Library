"""
PDF Library Knowledge Base System
Meilisearch Indexer Service
"""
import time
from typing import List, Dict, Optional
from datetime import datetime

import meilisearch
from sqlalchemy.orm import Session

from ..models.database import SessionLocal, Book, Page, SyncStatus

from ..utils.chinese_converter import convert_to_traditional, convert_to_simplified


class MeilisearchIndexer:
    """Meilisearch 索引服務"""
    
    def __init__(self, host: str = "http://127.0.0.1:7700", api_key: Optional[str] = None):
        """
        初始化 Meilisearch 連線
        
        Args:
            host: Meilisearch 伺服器地址
            api_key: API 金鑰（生產環境需要）
        """
        self.host = host
        self.api_key = api_key
        self.client = meilisearch.Client(host, api_key)
        self.index_name = "pages"
    
    def is_healthy(self) -> bool:
        """檢查 Meilisearch 是否正常運作"""
        try:
            self.client.health()
            return True
        except Exception:
            return False
    
    def setup_index(self, delete_existing: bool = False):
        """設定索引結構"""
        try:
            # 如果要求刪除現有索引
            if delete_existing:
                try:
                    self.client.delete_index(self.index_name)
                    print(f"Index '{self.index_name}' deleted for reset.")
                except:
                    pass

            # 建立或取得索引，明確指定 primary key 為 'id'
            try:
                self.client.create_index(self.index_name, {'primaryKey': 'id'})
            except:
                # 已存在則忽略
                pass
            
            index = self.client.index(self.index_name)
            
            # 設定可搜尋欄位
            index.update_searchable_attributes([
                "clean_content",
                "book_title"
            ])
            
            # 設定可篩選欄位
            index.update_filterable_attributes([
                "book_id",
                "page_number",
                "quality_score"
            ])
            
            # 設定排序欄位
            index.update_sortable_attributes([
                "page_number",
                "quality_score"
            ])
            
            # 設定中文分詞器 (使用 CJK 模式)
            index.update_settings({
                "faceting": {
                    "maxValuesPerFacet": 1000
                }
            })
            
            print(f"Index '{self.index_name}' configured successfully")
            return True
            
        except Exception as e:
            print(f"Failed to setup index: {e}")
            return False
    
    def index_book(self, book_id: str, db: Optional[Session] = None) -> Dict:
        """
        索引單一書籍的所有頁面
        
        Args:
            book_id: 書籍 ID
            db: 資料庫 session
            
        Returns:
            索引結果
        """
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
        
        try:
            book = db.query(Book).filter(Book.id == book_id).first()
            if not book:
                return {"error": "Book not found"}
            
            pages = db.query(Page).filter(Page.book_id == book_id).all()
            
            if not pages:
                return {"error": "No pages to index"}
            
            # 準備文件
            documents = []
            for page in pages:
                # 使用清理後的內容，如果有 AI 清理則優先使用
                content = page.ai_clean_content or page.clean_content or page.raw_content or ""
                
                if not content.strip():
                    continue
                
                # 將簡體轉換為繁體（統一索引格式）
                content_traditional = convert_to_traditional(content)
                book_title_traditional = convert_to_traditional(book.title)
                
                documents.append({
                    "id": page.id,
                    "book_id": book.id,
                    "book_title": book_title_traditional,
                    "page_number": page.page_number,
                    "file_path": book.file_path,
                    "clean_content": content_traditional,
                    "quality_score": page.quality_score or 0,
                    "total_pages": book.total_pages or 0
                })
            
            if not documents:
                return {"indexed": 0, "message": "No content to index"}
            
            # 索引文件
            index = self.client.index(self.index_name)
            task = index.add_documents(documents)
            
            # 等待任務完成
            self.client.wait_for_task(task.task_uid, timeout_in_ms=60000)
            
            # 更新書籍狀態
            book.meilisearch_indexed = True
            db.commit()
            
            return {
                "indexed": len(documents),
                "book_id": book_id,
                "message": f"Successfully indexed {len(documents)} pages"
            }
            
        except Exception as e:
            print(f"Failed to index book {book_id}: {e}")
            return {"error": str(e)}
        finally:
            if close_db:
                db.close()
    
    def index_all_books(self, db: Optional[Session] = None, force: bool = False) -> Dict:
        """
        索引所有已提取 OCR 的書籍
        
        Args:
            db: 資料庫 session
            force: 是否強制重新索引已索引過的書籍
            
        Returns:
            索引結果統計
        """
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
        
        try:
            # 建立查詢
            query = db.query(Book).filter(Book.ocr_extracted == True)
            
            # 如果不是強制重刷，只找未索引的
            if not force:
                query = query.filter(Book.meilisearch_indexed == False)
            
            books = query.all()
            
            total_indexed = 0
            total_books = 0
            errors = []
            
            for book in books:
                result = self.index_book(book.id, db)
                if "error" in result:
                    errors.append(f"{book.id}: {result['error']}")
                else:
                    total_indexed += result.get("indexed", 0)
                    total_books += 1
            
            # 更新同步狀態
            sync = db.query(SyncStatus).filter(SyncStatus.target == "meilisearch").first()
            if not sync:
                sync = SyncStatus(target="meilisearch")
                db.add(sync)
            
            sync.last_synced_at = datetime.utcnow()
            sync.books_synced = total_books
            sync.pages_synced = total_indexed
            sync.status = "synced" if not errors else "partial"
            db.commit()
            
            return {
                "books_indexed": total_books,
                "pages_indexed": total_indexed,
                "errors": errors
            }
            
        finally:
            if close_db:
                db.close()
    
    def search(self, query: str, 
               book_id: Optional[str] = None,
               limit: int = 20,
               offset: int = 0) -> Dict:
        """
        搜尋文件
        
        Args:
            query: 搜尋關鍵字
            book_id: 限定特定書籍
            limit: 結果數量限制
            offset: 結果偏移量
            
        Returns:
            搜尋結果
        """
        try:
            index = self.client.index(self.index_name)
            
            # 將搜尋關鍵字轉換為繁體（與索引格式一致）
            query_traditional = convert_to_traditional(query)
            
            search_params = {
                "limit": limit,
                "offset": offset,
                "attributesToHighlight": ["clean_content"],
                "highlightPreTag": "<mark>",
                "highlightPostTag": "</mark>",
                "attributesToCrop": ["clean_content"],
                "cropLength": 100,
                "showMatchesPosition": True
            }
            
            if book_id:
                search_params["filter"] = f"book_id = '{book_id}'"
            
            results = index.search(query_traditional, search_params)
            
            return {
                "query": query,
                "hits": results["hits"],
                "total": results["estimatedTotalHits"],
                "processing_time_ms": results["processingTimeMs"]
            }
            
        except Exception as e:
            print(f"Search failed: {e}")
            return {"error": str(e), "hits": [], "total": 0}
    
    def delete_book_pages(self, book_id: str) -> Dict:
        """
        從索引中刪除書籍的所有頁面
        
        Args:
            book_id: 書籍 ID
            
        Returns:
            刪除結果
        """
        try:
            index = self.client.index(self.index_name)
            
            # 先搜尋找出所有文件 ID
            results = index.search("", {
                "filter": f"book_id = '{book_id}'",
                "limit": 10000
            })
            
            doc_ids = [hit["id"] for hit in results["hits"]]
            
            if doc_ids:
                task = index.delete_documents(doc_ids)
                self.client.wait_for_task(task.task_uid)
            
            return {"deleted": len(doc_ids)}
            
        except Exception as e:
            print(f"Delete failed: {e}")
            return {"error": str(e)}
    
    def get_stats(self) -> Dict:
        """取得索引統計資訊"""
        try:
            index = self.client.index(self.index_name)
            stats = index.get_stats()
            return {
                "number_of_documents": stats.number_of_documents,
                "is_indexing": stats.is_indexing,
                "field_distribution": stats.field_distribution
            }
        except Exception as e:
            return {"error": str(e)}


# 單例模式
_indexer = None

def get_indexer() -> MeilisearchIndexer:
    """取得 Meilisearch 索引器單例"""
    global _indexer
    if _indexer is None:
        _indexer = MeilisearchIndexer()
    return _indexer
