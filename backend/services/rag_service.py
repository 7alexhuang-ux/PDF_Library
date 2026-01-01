"""
PDF Library Knowledge Base System
RAG (Retrieval Augmented Generation) Service
"""
import os
import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from ..models.database import SessionLocal, Book, Page

from ..utils.chinese_converter import convert_to_traditional



# FAISS 索引儲存路徑
INDEX_PATH = Path(__file__).parent.parent.parent / "data" / "vector_index"


class RAGService:
    """RAG 服務 - FAISS 向量索引 + LLM"""
    
    def __init__(self, 
                 embedding_model: str = "paraphrase-multilingual-MiniLM-L12-v2",
                 index_path: Optional[Path] = None):
        """
        初始化 RAG 服務
        
        Args:
            embedding_model: Sentence Transformers 模型名稱
            index_path: 索引儲存路徑
        """
        self.embedding_model_name = embedding_model
        self.index_path = index_path or INDEX_PATH
        self.index_path.mkdir(parents=True, exist_ok=True)
        
        self._embedder = None
        self._index = None
        self._docstore = {}
        
        # 嘗試載入現有索引
        self._load_index()
    
    @property
    def embedder(self):
        """延遲載入 embedding 模型"""
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer
            self._embedder = SentenceTransformer(self.embedding_model_name)
        return self._embedder
    
    def _load_index(self):
        """載入現有的 FAISS 索引"""
        index_file = self.index_path / "index.faiss"
        docstore_file = self.index_path / "docstore.json"
        
        if index_file.exists() and docstore_file.exists():
            try:
                import faiss
                self._index = faiss.read_index(str(index_file))
                with open(docstore_file, 'r', encoding='utf-8') as f:
                    self._docstore = json.load(f)
                print(f"Loaded FAISS index with {self._index.ntotal} vectors")
            except Exception as e:
                print(f"Failed to load index: {e}")
                self._index = None
                self._docstore = {}
    
    def _save_index(self):
        """儲存 FAISS 索引"""
        if self._index is None:
            return
        
        try:
            import faiss
            index_file = self.index_path / "index.faiss"
            docstore_file = self.index_path / "docstore.json"
            
            faiss.write_index(self._index, str(index_file))
            with open(docstore_file, 'w', encoding='utf-8') as f:
                json.dump(self._docstore, f, ensure_ascii=False, indent=2)
            
            print(f"Saved FAISS index with {self._index.ntotal} vectors")
        except Exception as e:
            print(f"Failed to save index: {e}")
    
    def _chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        將文字分割成小塊
        
        Args:
            text: 原始文字
            chunk_size: 每塊的字數
            overlap: 重疊字數
            
        Returns:
            文字塊列表
        """
        if not text or len(text) < chunk_size:
            return [text] if text else []
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            chunks.append(chunk)
            start = end - overlap
        
        return chunks
    
    def index_book(self, book_id: str, db: Optional[Session] = None) -> Dict:
        """
        將書籍索引到 FAISS
        
        Args:
            book_id: 書籍 ID
            db: 資料庫 session
            
        Returns:
            索引結果
        """
        import faiss
        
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
            
            vectors = []
            doc_ids = []
            
            for page in pages:
                content = page.ai_clean_content or page.clean_content or page.raw_content or ""
                if not content.strip():
                    continue
                
                # 繁簡轉換（統一為繁體以提升匹配率）
                content_traditional = convert_to_traditional(content)
                book_title_traditional = convert_to_traditional(book.title)
                
                # 分塊
                chunks = self._chunk_text(content_traditional)
                
                for i, chunk in enumerate(chunks):
                    if not chunk.strip():
                        continue
                    
                    # 產生 embedding
                    embedding = self.embedder.encode(chunk)
                    vectors.append(embedding)
                    
                    # 儲存文件資訊
                    doc_id = f"{page.id}_chunk_{i}"
                    self._docstore[doc_id] = {
                        "book_id": book.id,
                        "book_title": book_title_traditional,
                        "page_number": page.page_number,
                        "file_path": book.file_path,
                        "content": chunk,
                        "total_pages": book.total_pages or 0
                    }
                    doc_ids.append(doc_id)
            
            if not vectors:
                return {"indexed": 0, "message": "No content to index"}
            
            # 建立或更新 FAISS 索引
            vectors_array = np.array(vectors).astype('float32')
            dimension = vectors_array.shape[1]
            
            if self._index is None:
                self._index = faiss.IndexFlatL2(dimension)
            
            self._index.add(vectors_array)
            
            # 更新書籍狀態
            book.faiss_indexed = True
            db.commit()
            
            # 儲存索引
            self._save_index()
            
            return {
                "indexed": len(vectors),
                "book_id": book_id,
                "message": f"Successfully indexed {len(vectors)} chunks"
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
            force: 是否強制清除現有索引重新建立
            
        Returns:
            索引結果統計
        """
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
        
        try:
            if force:
                # 強制重新索引時，清除現有索引和狀態
                import faiss
                self._index = None
                self._docstore = {}
                db.query(Book).update({Book.faiss_indexed: False})
                db.commit()
            
            # 建立查詢
            query = db.query(Book).filter(Book.ocr_extracted == True)
            
            # 如果不是強制重刷，只找未索引的
            if not force:
                query = query.filter(Book.faiss_indexed == False)
            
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
            
            return {
                "books_indexed": total_books,
                "chunks_indexed": total_indexed,
                "errors": errors
            }
            
        finally:
            if close_db:
                db.close()
    
    def search(self, query: str, top_k: int = 10, mode: str = "hybrid") -> List[Dict]:
        """
        搜尋（支援向量搜尋與混合搜尋）
        
        Args:
            query: 查詢文字
            top_k: 返回結果數量
            mode: 搜尋模式 (hybrid, vector)
            
        Returns:
            搜尋結果列表
        """
        if self._index is None or self._index.ntotal == 0:
            return []
        
        try:
            query_traditional = convert_to_traditional(query)
            results = []
            seen_pages = set()
            
            # 1. 關鍵字搜尋 (Meilisearch) - 優先執行以確保精確度
            keyword_results = []
            if mode == "hybrid":
                try:
                    # 深度優化查詢：從長問句中提取核心實體
                    noise_words = [
                        "是誰", "在哪", "什麼", "請問", "如何", "為何", "的", "了", 
                        "哪些", "哪些作品", "介紹", "描述", "關於", "問題", "回答", "建築師"
                    ]
                    ms_query = query_traditional
                    for word in noise_words:
                        ms_query = ms_query.replace(word, " ")
                    
                    for char in ["？", "?", "：", ":", "，", ",", "。", "."]:
                        ms_query = ms_query.replace(char, " ")
                    
                    parts = [p.strip() for p in ms_query.split() if len(p.strip()) >= 2]
                    if parts:
                        ms_query = max(parts, key=len)
                    
                    from .meilisearch_indexer import get_indexer
                    indexer = get_indexer()
                    if indexer.is_healthy():
                        ms_results = indexer.search(ms_query, limit=top_k * 2) 
                        for hit in ms_results.get("hits", []):
                            page_key = (hit.get("book_id"), hit.get("page_number"))
                            if page_key not in seen_pages:
                                keyword_results.append({
                                    "doc_id": f"ms_{hit['id']}",
                                    "score": 0.0,
                                    "source_type": "keyword",
                                    "book_id": hit.get("book_id"),
                                    "book_title": hit.get("book_title"),
                                    "page_number": hit.get("page_number"),
                                    "file_path": hit.get("file_path"),
                                    "content": hit.get("clean_content"),
                                    "total_pages": hit.get("total_pages", 0)
                                })
                                seen_pages.add(page_key)
                except Exception as ms_err:
                    print(f"Meilisearch hybrid search failed: {ms_err}")

            # 2. 向量搜尋 (FAISS) - 作為補全
            vector_results = []
            # 產生查詢 embedding
            query_vector = self.embedder.encode(query_traditional).reshape(1, -1).astype('float32')
            
            # 搜尋 (多搜一點備用)
            distances, indices = self._index.search(query_vector, top_k * 3)
            doc_ids = list(self._docstore.keys())
            
            for i, idx in enumerate(indices[0]):
                if idx < 0 or idx >= len(doc_ids):
                    continue
                
                doc_id = doc_ids[idx]
                doc = self._docstore.get(doc_id, {})
                page_key = (doc.get("book_id"), doc.get("page_number"))
                
                if page_key not in seen_pages:
                    vector_results.append({
                        "doc_id": doc_id,
                        "score": float(distances[0][i]),
                        "source_type": "vector",
                        **doc
                    })
                    seen_pages.add(page_key)

            # 3. 領域知識感知的重排序 (Reranking)
            all_unsorted = keyword_results + vector_results
            
            def calculate_rank_score(res):
                content_text = res.get("content", "")
                r_score = 100
                
                # 1. 關鍵字來源基礎加分
                if res.get("source_type") == "keyword":
                    r_score += 100
                
                # 2. 建築設計事實標籤補償 (Architecture Fact Markers)
                # 建築書刊中，正確事實通常伴隨著特定的標記字詞
                architect_markers = ["設計：", "設計:", "Design:", "事務所", "Architects", "建築事務所", "主持建築師", "設計單位"]
                for marker in architect_markers:
                    if marker in content_text:
                        r_score += 250  # 大幅提權，這類頁面極大概率是項目的第一頁，包含正確建築師資訊
                        break
                
                # 3. 內容深度懲罰
                # 版權頁、目錄頁（通常在 1-10 頁）經常包含所有人名，容易產生噪聲，若非目錄問題則降權
                if res.get("page_number", 99) <= 10:
                    r_score -= 50
                
                return r_score

            # 根據得分重排序
            sorted_results = sorted(all_unsorted, key=calculate_rank_score, reverse=True)
            
            # 返回更多內容供 AI 二次過濾
            return sorted_results[:top_k * 5]
            
        except Exception as e:
            print(f"Search failed: {e}")
            return []
    
    def ask(self, 
            question: str, 
            llm_provider: str = "ollama", 
            model: str = "llama2", 
            top_k: int = 5,
            search_mode: str = "hybrid",
            custom_prompt: Optional[str] = None) -> Dict:
        """
        RAG 問答
        
        Args:
            question: 問題
            llm_provider: LLM 提供者 (ollama/openai)
            model: 模型名稱
            top_k: 檢索結果數量
            search_mode: 搜尋模式 (hybrid, vector)
            custom_prompt: 自訂 System Prompt
            
        Returns:
            回答和來源
        """
        # 檢索相關內容
        search_results = self.search(question, top_k=top_k, mode=search_mode)
        
        if not search_results:
            return {
                "answer": "找不到相關資料。請確保已建立向量索引。",
                "sources": []
            }
        
        # 組合上下文
        context_parts = []
        sources = []
        
        for result in search_results:
            context_parts.append(f"【{result['book_title']} 第{result['page_number']}頁】\n{result['content']}")
            sources.append({
                "book_id": result['book_id'],
                "book_title": result['book_title'],
                "page_number": result['page_number'],
                "file_path": result['file_path']
            })
        
        context = "\n\n---\n\n".join(context_parts)
        
        # 建立 prompt
        if custom_prompt:
            # 支援簡單的佔位符替換
            prompt = custom_prompt.replace("{context}", context).replace("{question}", question)
            # 如果自訂 prompt 中沒有佔位符，則傳統拼接
            if "{context}" not in custom_prompt and "{question}" not in custom_prompt:
                prompt = f"{custom_prompt}\n\n內容：\n{context}\n\n問題：{question}"
        else:
            prompt = f"""根據以下書籍內容回答問題。如果內容中沒有相關資訊，請說明找不到相關內容。
            
書籍內容：
{context}

問題：{question}

請用繁體中文回答："""
        
        # 呼叫 LLM
        try:
            if llm_provider == "ollama":
                answer = self._call_ollama(prompt, model)
            elif llm_provider == "openai":
                answer = self._call_openai(prompt, model)
            else:
                answer = "不支援的 LLM 提供者"
        except Exception as e:
            answer = f"呼叫 LLM 失敗: {str(e)}"
        
        return {
            "answer": answer,
            "sources": sources,
            "context_used": len(search_results)
        }
    
    def _call_ollama(self, prompt: str, model: str) -> str:
        """呼叫 Ollama API"""
        import requests
        
        try:
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json().get("response", "")
            else:
                return f"Ollama 錯誤: {response.status_code}"
        except requests.exceptions.ConnectionError:
            return "無法連接到 Ollama。請確保 Ollama 正在執行。"
    
    def _call_openai(self, prompt: str, model: str) -> str:
        """呼叫 OpenAI API"""
        api_key = os.environ.get("OPENAI_API_KEY")
        
        if not api_key:
            return "請設定 OPENAI_API_KEY 環境變數"
        
        import requests
        
        try:
            response = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.7
                },
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()["choices"][0]["message"]["content"]
            else:
                return f"OpenAI 錯誤: {response.status_code}"
        except Exception as e:
            return f"OpenAI 請求失敗: {str(e)}"
    
    def get_stats(self) -> Dict:
        """取得索引統計資訊"""
        return {
            "total_vectors": self._index.ntotal if self._index else 0,
            "total_documents": len(self._docstore),
            "embedding_model": self.embedding_model_name,
            "index_path": str(self.index_path)
        }


    def get_book_chunks(self, book_id: str, db: Optional[Session] = None) -> List[Dict]:
        """
        模擬分塊邏輯並回傳區塊預覽 (不實際儲存到索引)
        """
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True
        
        try:
            pages = db.query(Page).filter(Page.book_id == book_id).order_by(Page.page_number).all()
            results = []
            
            for page in pages:
                content = page.ai_clean_content or page.clean_content or page.raw_content or ""
                if not content.strip():
                    continue
                
                content_traditional = convert_to_traditional(content)
                chunks = self._chunk_text(content_traditional)
                
                for i, chunk in enumerate(chunks):
                    results.append({
                        "page_number": page.page_number,
                        "chunk_index": i,
                        "content": chunk,
                        "length": len(chunk)
                    })
            
            return results
        finally:
            if close_db:
                db.close()


# 單例模式
_rag_service = None

def get_rag_service() -> RAGService:
    """取得 RAG 服務單例"""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service
