"""
PDF Library Knowledge Base System
SQLite Database Models
"""
from datetime import datetime
from pathlib import Path
from sqlalchemy import create_engine, Column, Integer, String, Text, Boolean, DateTime, Float, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

# 資料庫路徑
DB_PATH = Path(__file__).parent.parent.parent / "data" / "library.db"
DB_URL = f"sqlite:///{DB_PATH}"

# SQLAlchemy 設定
engine = create_engine(DB_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Book(Base):
    """書籍元資料"""
    __tablename__ = "books"
    
    id = Column(String, primary_key=True)  # book_0001
    title = Column(String, nullable=False)
    file_path = Column(String, nullable=False, unique=True)
    file_size = Column(Integer)
    total_pages = Column(Integer)
    category = Column(String)
    
    # 品質評分 (1-5)
    quality_score = Column(Float)
    
    # 處理狀態
    ocr_extracted = Column(Boolean, default=False)
    basic_cleaned = Column(Boolean, default=False)
    ai_cleaned = Column(Boolean, default=False)
    meilisearch_indexed = Column(Boolean, default=False)
    faiss_indexed = Column(Boolean, default=False)
    
    # 時間戳記
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 關聯
    pages = relationship("Page", back_populates="book", cascade="all, delete-orphan")


class Page(Base):
    """頁面內容"""
    __tablename__ = "pages"
    
    id = Column(String, primary_key=True)  # book_0001_page_042
    book_id = Column(String, ForeignKey("books.id"), nullable=False)
    page_number = Column(Integer, nullable=False)
    
    # 內容層級
    raw_content = Column(Text)           # 原始 OCR 文字
    clean_content = Column(Text)         # 基本清理後
    ai_clean_content = Column(Text)      # AI 進階清理後
    
    # 版本控制
    clean_version = Column(Integer, default=1)
    
    # 品質評分
    quality_score = Column(Float)
    
    # 索引版本追蹤
    meilisearch_content_version = Column(Integer, default=0)
    faiss_content_version = Column(Integer, default=0)
    
    # 關聯
    book = relationship("Book", back_populates="pages")


class SyncStatus(Base):
    """索引同步狀態"""
    __tablename__ = "sync_status"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    target = Column(String, nullable=False)  # 'meilisearch' 或 'faiss'
    last_synced_at = Column(DateTime)
    books_synced = Column(Integer, default=0)
    pages_synced = Column(Integer, default=0)
    status = Column(String, default="pending")  # synced, pending, error
    error_message = Column(Text)


def init_db():
    """初始化資料庫"""
    # 確保 data 目錄存在
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    # 建立所有表格
    Base.metadata.create_all(bind=engine)
    print(f"Database initialized at {DB_PATH}")


def get_db():
    """取得資料庫 session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
