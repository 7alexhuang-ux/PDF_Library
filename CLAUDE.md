# PDF Library 知識庫 - AI 協作最高指導原則

> **本文件說明**
> 這是 AI 協作的「憲法」，定義最高層原則。詳細規格請參考 `docs/` 目錄。

## 專案概述

可搜尋 5000 本建築 PDF 的知識庫系統：
- **精確搜尋**: Meilisearch 全文搜尋 + 頁碼定位
- **AI 分析**: FAISS 向量索引 + Ollama/OpenAI RAG
- **OCR 清理**: 可自訂規則的 OCR 雜訊處理

## 溝通風格

- 使用繁體中文回覆
- 技術術語保持英文原文（FAISS, Meilisearch, RAG, OCR）
- 解釋複雜架構時，使用 `/explain` 指令取得圖表式說明

## 程式碼風格

| 語言 | 命名規則 | 範例 |
|------|----------|------|
| Python | snake_case | `extract_ocr_text()` |
| JavaScript | camelCase | `loadBookList()` |

- API JSON 格式: `{ "status": "success/error", "data": ..., "message": "..." }`
- API 路由前綴: `/api/{module}/`

## 核心開發原則

1. **資料可攜性**: 所有索引存放在 `data/` 目錄
2. **OCR 配置**: 清理規則集中於 `config/ocr_cleaning_rules.yaml`
3. **分層架構**: API → Services → Models（不可跨層）
4. **安全第一**: 使用者輸入必須驗證

## 關鍵檔案索引

| 需求 | 位置 |
|------|------|
| 資料庫模型 | `backend/models/database.py` |
| PDF 提取 | `backend/services/pdf_extractor.py` |
| OCR 清理 | `backend/services/ocr_cleaner.py` |
| 全文搜尋 | `backend/services/meilisearch_indexer.py` |
| RAG 服務 | `backend/services/rag_service.py` |
| 清理規則 | `config/ocr_cleaning_rules.yaml` |

## 常見陷阱（/lessons 累積區）

<!-- 使用 /lessons 指令自動追加新經驗 -->

- Stats API 必須返回前端需要的所有欄位（如 `meilisearch_indexed`, `faiss_indexed`），否則 UI 會顯示 `undefined` (2026-01-01)
- 索引操作完成後必須同步更新資料庫狀態，否則進度追蹤會失效 (2026-01-01)
- 背景任務（BackgroundTasks）完成後不會自動更新主記錄，需顯式寫入資料庫 (2026-01-01)
- Meilisearch 必須明確指定 `primaryKey='id'`，若欄位包含多個 ID 可能導致自動推斷失敗而無法索引文件 (2026-01-01)
- 中文搜尋建議使用 OpenCC 將索引內容與查詢同步轉換為繁體（或簡體），以解決匹配失敗問題 (2026-01-01)
- 提供「強制重建立索引」功能時，應包含 `delete_index` 操作以確保徹底清除損壞的結構 (2026-01-01)
