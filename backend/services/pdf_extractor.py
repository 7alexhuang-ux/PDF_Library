"""
PDF Library Knowledge Base System
PDF OCR Extractor Service
"""
import os
from pathlib import Path
from typing import List, Dict, Optional, Generator
from datetime import datetime

import pdfplumber

from ..models.database import SessionLocal, Book, Page


class PDFExtractor:
    """PDF OCR 提取服務"""
    
    def __init__(self):
        self.supported_extensions = ['.pdf']
    
    def scan_directory(self, directory: str) -> List[Dict]:
        """
        掃描目錄中的所有 PDF 檔案
        
        Args:
            directory: 要掃描的目錄路徑
            
        Returns:
            PDF 檔案資訊列表
        """
        pdf_files = []
        dir_path = Path(directory)
        
        if not dir_path.exists():
            raise FileNotFoundError(f"目錄不存在: {directory}")
        
        for file_path in dir_path.rglob("*.pdf"):
            try:
                stat = file_path.stat()
                pdf_files.append({
                    "file_path": str(file_path),
                    "file_name": file_path.name,
                    "file_size": stat.st_size,
                    "modified_time": datetime.fromtimestamp(stat.st_mtime)
                })
            except Exception as e:
                print(f"無法讀取檔案資訊: {file_path}, 錯誤: {e}")
        
        return pdf_files
    
    def get_pdf_info(self, file_path: str) -> Dict:
        """
        取得 PDF 基本資訊
        
        Args:
            file_path: PDF 檔案路徑
            
        Returns:
            PDF 資訊字典
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"檔案不存在: {file_path}")
        
        with pdfplumber.open(file_path) as pdf:
            return {
                "file_path": str(path.absolute()),
                "file_name": path.name,
                "file_size": path.stat().st_size,
                "total_pages": len(pdf.pages),
                "title": path.stem  # 預設使用檔名作為書名
            }
    
    def extract_page(self, file_path: str, page_number: int) -> Optional[str]:
        """
        提取單一頁面的文字
        
        Args:
            file_path: PDF 檔案路徑
            page_number: 頁碼 (1-indexed)
            
        Returns:
            頁面文字內容
        """
        try:
            with pdfplumber.open(file_path) as pdf:
                if page_number < 1 or page_number > len(pdf.pages):
                    return None
                
                page = pdf.pages[page_number - 1]
                text = page.extract_text()
                return text or ""
        except Exception as e:
            print(f"提取頁面失敗: {file_path} 第 {page_number} 頁, 錯誤: {e}")
            return None
    
    def extract_pages(self, file_path: str, 
                     start_page: int = 1, 
                     end_page: Optional[int] = None) -> Generator[Dict, None, None]:
        """
        批次提取多個頁面的文字
        
        Args:
            file_path: PDF 檔案路徑
            start_page: 起始頁碼 (1-indexed)
            end_page: 結束頁碼 (包含)，None 表示到最後一頁
            
        Yields:
            每頁的內容字典
        """
        try:
            with pdfplumber.open(file_path) as pdf:
                total_pages = len(pdf.pages)
                
                if end_page is None:
                    end_page = total_pages
                else:
                    end_page = min(end_page, total_pages)
                
                for page_num in range(start_page, end_page + 1):
                    try:
                        page = pdf.pages[page_num - 1]
                        text = page.extract_text() or ""
                        
                        yield {
                            "page_number": page_num,
                            "content": text,
                            "char_count": len(text)
                        }
                    except Exception as e:
                        print(f"提取第 {page_num} 頁失敗: {e}")
                        yield {
                            "page_number": page_num,
                            "content": "",
                            "char_count": 0,
                            "error": str(e)
                        }
        except Exception as e:
            print(f"開啟 PDF 失敗: {file_path}, 錯誤: {e}")
    
    def extract_full_book(self, file_path: str) -> Dict:
        """
        提取整本書的所有頁面
        
        Args:
            file_path: PDF 檔案路徑
            
        Returns:
            包含書籍資訊和所有頁面的字典
        """
        info = self.get_pdf_info(file_path)
        pages = list(self.extract_pages(file_path))
        
        return {
            **info,
            "pages": pages,
            "extracted_at": datetime.utcnow().isoformat()
        }


# 單例模式
_extractor = None

def get_extractor() -> PDFExtractor:
    """取得 PDF 提取器單例"""
    global _extractor
    if _extractor is None:
        _extractor = PDFExtractor()
    return _extractor
