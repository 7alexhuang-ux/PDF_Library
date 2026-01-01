# 書籍管理 API 規格

此文件定義了與書籍掃描、匯入及結構展示相關的端點。

## 端點列表

| 方法 | 路徑 | 說明 |
|------|------|------|
| GET  | /api/books/ | 列出所有書籍 (支援分頁與過濾) |
| GET  | /api/books/tree | 取得資料夾階層樹狀結構 |
| GET  | /api/books/{id} | 取得單一書籍詳情 |
| POST | /api/books/scan | 掃描磁碟目錄中的 PDF |
| POST | /api/books/import | 匯入掃描到的書籍到資料庫 |

## 詳細說明

### GET /api/books/tree

**說明**: 將所有書籍的 `file_path` 解析為樹狀結構，用於前端資料夾視圖。

**回應樣式**:
```json
[
  {
    "name": "建築設計",
    "full_path": "C:\\Books\\建築設計",
    "type": "folder",
    "children": [
      {
        "name": "作品集.pdf",
        "full_path": "C:\\Books\\建築設計\\作品集.pdf",
        "type": "book",
        "book_id": "book_00001",
        "ocr_extracted": true,
        "quality_score": 95.5,
        "children": []
      }
    ]
  }
]
```

### GET /api/books/

**參數**:
- `skip` (int): 跳過筆數，預設 0
- `limit` (int): 取得筆數，預設 100
- `ocr_extracted` (bool): 是否已提取 OCR 的過濾

---
*最後更新: 2026-01-01*
