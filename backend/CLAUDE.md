# PDF Library Backend - 開發規則

> 繼承 `../CLAUDE.md` 的所有原則

## API 開發規範

- 使用 FastAPI Router 組織路由
- Pydantic Model 進行請求/回應驗證
- 錯誤處理統一使用 `HTTPException`
- 背景任務使用 `BackgroundTasks`

```python
# 範例結構
@router.post("/endpoint")
def handler(request: RequestModel, background_tasks: BackgroundTasks):
    # 驗證 → 處理 → 回應
    return {"status": "success", "data": result}
```

## 資料庫規範

- ORM: SQLAlchemy
- Session 管理:
  ```python
  db = SessionLocal()
  try:
      # 操作
  finally:
      db.close()
  ```
- 查詢優先: `db.query(Model).filter(...)`

## 服務層規範

- 單例模式: `get_xxx_service()` 函式
- 服務間不互相呼叫，透過 API 層協調

## 常見陷阱

- Meilisearch 未啟動時 API 返回 503
- FAISS 向量必須是 `float32` 格式
- pdfplumber 頁碼是 0-indexed，資料庫存 1-indexed
- SQLite 不支援並發寫入，需加鎖
