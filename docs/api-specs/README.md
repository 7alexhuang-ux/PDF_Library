# API 規格文件

此目錄存放從 CLAUDE.md 分離出來的詳細 API 規格。

## 檔案結構

```
api-specs/
├── books-api.md        ← 書籍管理 API
├── search-api.md       ← 搜尋 API
├── rag-api.md          ← RAG 分析 API
└── cleaning-api.md     ← 清理管理 API
```

## 新增規格

當 `/review-claude` 指令建議將內容遷移至此時，請按以下格式建立：

```markdown
# [API 名稱] 規格

## 端點列表

| 方法 | 路徑 | 說明 |
|------|------|------|
| GET  | /api/xxx/ | 取得列表 |
| POST | /api/xxx/ | 新增項目 |

## 詳細說明

### GET /api/xxx/

**請求參數**:
- `param1` (string): 說明

**回應**:
```json
{
  "status": "success",
  "data": []
}
```
```
