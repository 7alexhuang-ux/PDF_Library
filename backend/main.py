"""
PDF Library Knowledge Base System
FastAPI Main Application
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from .api import books, search, cleaning, rag
from .models.database import init_db

# 初始化資料庫
init_db()

# 建立 FastAPI 應用
app = FastAPI(
    title="PDF Library Knowledge Base",
    description="可搜尋的建築書籍 PDF 知識庫系統",
    version="1.0.0"
)

# CORS 設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 註冊 API 路由
app.include_router(books.router)
app.include_router(search.router)
app.include_router(cleaning.router)
app.include_router(rag.router)

# 靜態檔案服務
frontend_path = Path(__file__).parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_path)), name="static")


@app.get("/")
async def root():
    """首頁 - 返回前端 HTML"""
    index_path = frontend_path / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "PDF Library Knowledge Base API", "docs": "/docs"}


@app.get("/health")
async def health_check():
    """健康檢查"""
    return {"status": "ok"}


@app.post("/api/system/reload")
async def reload_configuration():
    """
    熱重載配置（無需重啟服務）
    - 重新載入 OCR 清理規則
    - 清除服務單例快取
    """
    reloaded = []
    errors = []
    
    # 重載 OCR 清理規則
    try:
        from .services.ocr_cleaner import get_cleaner
        cleaner = get_cleaner()
        cleaner.reload_config()
        reloaded.append("OCR 清理規則")
    except Exception as e:
        errors.append(f"OCR 清理規則: {e}")
    
    # 清除 Meilisearch indexer 快取（下次使用時重新建立）
    try:
        from .services import meilisearch_indexer
        meilisearch_indexer._indexer = None
        reloaded.append("Meilisearch 索引器")
    except Exception as e:
        errors.append(f"Meilisearch: {e}")
    
    # 清除 RAG service 快取
    try:
        from .services import rag_service
        rag_service._rag_service = None
        reloaded.append("RAG 服務")
    except Exception as e:
        errors.append(f"RAG 服務: {e}")
    
    return {
        "status": "success" if not errors else "partial",
        "reloaded": reloaded,
        "errors": errors,
        "message": f"已重載 {len(reloaded)} 個組件"
    }


@app.get("/api/system/status")
async def get_system_status():
    """取得系統狀態"""
    from .services.meilisearch_indexer import get_indexer
    
    meilisearch_healthy = False
    try:
        indexer = get_indexer()
        meilisearch_healthy = indexer.is_healthy()
    except:
        pass
    
    return {
        "backend": "running",
        "meilisearch": "running" if meilisearch_healthy else "stopped",
        "version": "1.0.0"
    }


@app.get("/api/system/ollama-models")
async def get_ollama_models():
    """從 Ollama API 取得已安裝的模型列表"""
    import requests
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            return {"models": [m["name"] for m in models]}
        return {"models": [], "error": f"Ollama returned {response.status_code}"}
    except Exception as e:
        return {"models": [], "error": str(e)}
