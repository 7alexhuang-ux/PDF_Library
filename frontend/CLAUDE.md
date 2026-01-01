# PDF Library Frontend - 開發規則

> 繼承 `../CLAUDE.md` 的所有原則

## JavaScript 風格

- 變數命名: camelCase
- 函式: 動詞開頭 (`loadBooks`, `performSearch`)
- 常數: UPPER_SNAKE_CASE
- 使用 `async/await` 處理非同步

## API 呼叫規範

統一使用 `apiGet` 和 `apiPost` 函式：

```javascript
// 正確
const result = await apiGet('/books/');

// 錯誤 - 不要直接用 fetch
const result = await fetch('/api/books/');
```

## UI 元件規範

- 使用 CSS 變數（定義在 `:root`）
- 互動元素需有 hover 效果
- 載入狀態顯示 `.loading` spinner
- 錯誤訊息使用 `.error-message` 樣式

## 頁面結構

| 頁面 | ID | 載入函式 |
|------|-----|---------|
| 總覽 | page-dashboard | `loadStats()` |
| 搜尋 | page-search | `performSearch()` |
| AI 分析 | page-ai-analysis | `loadRAGStats()` |
| 清理 | page-cleaning | `loadCleaningOverview()` |
| 書籍 | page-books | `loadBooks()` |

## 常見陷阱

- PDF 路徑包含反斜線需轉義: `path.replace(/\\/g, '\\\\')`
- 瀏覽器無法直接開啟本地 PDF 到指定頁碼
- API 呼叫失敗時顯示友善錯誤訊息
