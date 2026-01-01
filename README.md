# 📚 PDF Library 知識庫系統

可搜尋 5000 本建築 PDF 的知識庫系統，支援精確搜尋與 AI 智能分析。

---

## ✨ 功能特色

| 功能 | 說明 |
|------|------|
| 📄 **頁面預覽** | 點擊搜尋結果即可預覽 PDF 頁面圖片 |
| 📂 **資料夾視圖** | 支援還原磁碟目錄結構，階層化管理檔案 |
| 🤖 **AI 分析** | FAISS + Ollama/OpenAI 跨書籍 RAG (支援繁簡轉換) |
| 🧹 **OCR 清理** | 自動過濾亂碼行，並支援自訂規則的雜訊處理 |
| 📊 **品質管理** | **0-100% 百分制**品質評分與統計 |

---

## 🏗️ 系統架構

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (HTML/JS)                    │
│  Dashboard │ Search │ AI Analysis │ Cleaning │ Books        │
└──────────────────────────┬──────────────────────────────────┘
                           │ REST API
┌──────────────────────────┴──────────────────────────────────┐
│                     Backend (FastAPI)                        │
│  /api/books │ /api/search │ /api/rag │ /api/cleaning        │
└──────────────────────────┬──────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   SQLite     │  │  Meilisearch │  │    FAISS     │
│   書籍資料    │  │   全文索引    │  │   向量索引   │
└──────────────┘  └──────────────┘  └──────────────┘
```

---

## 🚀 快速開始

### 1. 環境需求

- Python 3.9+
- Windows 10/11

### 2. 安裝依賴

```bash
cd c:\Project\PDF_Library
pip install -r requirements.txt
```

### 3. 啟動服務

```bash
# 終端機 1: 啟動 Meilisearch（精確搜尋用）
.\meilisearch.exe

# 終端機 2: 啟動後端
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### 4. 開啟瀏覽器

```
http://localhost:8000
```

---

## 📖 使用流程

### 第一次使用

```
1. 掃描目錄    →  總覽頁面 → 📂 掃描目錄 → 輸入 PDF 路徑
2. 匯入書籍    →  確認掃描結果 → 匯入
3. 提取 OCR   →  書籍管理 → 點擊「提取 OCR」（新系統會自動過濾亂碼行）
4. 目錄切換    →  書籍管理 → 點擊「📂 資料夾」切換階層視圖
5. 建立索引
   ├── 精確搜尋: 搜尋頁面會自動使用 Meilisearch
   └── AI 分析:  AI 分析頁面 → 📥 建立向量索引
```

### 日常使用

| 需求 | 操作 |
|------|------|
| 關鍵字搜尋 | 搜尋頁面 → 輸入關鍵字 → 點擊結果跳轉 |
| AI 問答 | AI 分析 → 輸入問題 → 選擇 LLM → 詢問 AI |
| 查看品質 | 清理管理 → 查看品質統計 |
| 新增規則 | 清理管理 → 新增規則 |

---

## 📁 專案結構

```
PDF_Library/
├── CLAUDE.md                 ← AI 協作規則（總綱領）
├── requirements.txt          ← Python 依賴
├── meilisearch.exe           ← Meilisearch 執行檔
│
├── backend/
│   ├── CLAUDE.md             ← 後端專屬規則
│   ├── main.py               ← FastAPI 入口
│   ├── api/                  ← API 路由
│   │   ├── books.py          ← 書籍管理
│   │   ├── search.py         ← 全文搜尋
│   │   ├── rag.py            ← RAG 分析
│   │   └── cleaning.py       ← 清理管理
│   ├── services/             ← 業務邏輯
│   │   ├── pdf_extractor.py  ← PDF OCR 提取
│   │   ├── ocr_cleaner.py    ← OCR 清理
│   │   ├── meilisearch_indexer.py
│   │   └── rag_service.py    ← RAG 服務
│   └── models/
│       └── database.py       ← SQLite 模型
│
├── frontend/
│   ├── CLAUDE.md             ← 前端專屬規則
│   ├── index.html
│   ├── css/
│   │   ├── style.css
│   │   └── tree_view.css     ← 樹狀視圖專用樣式
│   └── js/app.js
│
├── config/
│   └── ocr_cleaning_rules.yaml ← 清理規則配置
│
├── data/                     ← 資料目錄（可攜帶）
│   ├── library.db            ← SQLite 資料庫
│   ├── meili_data/           ← Meilisearch 索引
│   └── vector_index/         ← FAISS 向量索引
│
├── docs/                     ← 規格文件
│   ├── api-specs/
│   └── architecture/
│
└── .claude/
    └── commands/             ← 自訂 AI 指令
        ├── lessons.md        ← /lessons
        ├── explain.md        ← /explain
        ├── review-claude.md  ← /review-claude
        └── review-doc.md     ← /review-doc
```

---

## 🛠️ AI 協作系統

本專案採用 **Context Engineering** 方法論，透過階層式規則檔與 AI 高效協作。

### 自訂指令

| 指令 | 用途 |
|------|------|
| `/lessons` | 從對話萃取經驗，追加到規則檔 |
| `/explain` | 用圖表解釋複雜概念 |
| `/review-claude` | 審計規則檔，分離規則與規格 |
| `/review-doc` | 檢查文件與程式碼同步 |

---

## ⚙️ 配置說明

### OCR 清理規則

編輯 `config/ocr_cleaning_rules.yaml`：

```yaml
custom_rules:
  corrections:
    - wrong: "霸求"
      correct: "需求"
      note: "常見 OCR 錯誤"
```

### LLM 設定

- **Ollama（本地）**: 確保已安裝並執行 `ollama serve`
- **OpenAI**: 設定環境變數 `OPENAI_API_KEY`

---

## 📦 複製到其他電腦

只需複製以下目錄：

```
config/           ← 清理規則
data/             ← 所有索引資料
backend/          ← 後端程式
frontend/         ← 前端程式
requirements.txt
meilisearch.exe
```

在新電腦執行：

```bash
pip install -r requirements.txt
.\meilisearch.exe          # 終端機 1
python -m uvicorn backend.main:app  # 終端機 2
```

---

## 🛑 服務控制與重啟

### 如何關閉服務
在執行服務的「終端機」中按下 `Ctrl + C` 即可停止後端或 Meilisearch。

### 如何重啟服務
若您修改了 Python 程式碼，請依照以下步驟重啟：
1. 關閉服務（Ctrl + C）
2. 重新執行啟動指令：
   ```bash
   python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```

### 熱重載配置（不需重啟）
若您只是修改了 `config/ocr_cleaning_rules.yaml` 中的規則：
- 前往 **「設定」** 頁面
- 點擊 **「🔄 重新載入配置」** 按鈕
- 系統會立即套用新規則，不需要關閉終端機。

---

## 📄 授權

MIT License

---

## 🙋 常見問題

<details>
<summary><b>搜尋頁面顯示 503 錯誤</b></summary>

Meilisearch 未啟動。請開啟新終端機並執行：
```bash
.\meilisearch.exe
```
</details>

<details>
<summary><b>修改了 OCR 規則但沒有生效</b></summary>

1. 請確認已在「設定」頁面點擊「重新載入配置」。
2. 若規則涉及邏輯變動，請對該書籍點擊「重新提取 OCR」。
</details>

<details>
<summary><b>AI 分析無回應</b></summary>

1. 確認已建立向量索引（AI 分析頁面 → 📥 建立向量索引）
2. 確認 Ollama 已啟動（在終端機執行 `ollama serve`）
</details>

<details>
<summary><b>如何直接從 UI 開啟 PDF？</b></summary>

點擊任何搜尋結果後，會彈出頁面預覽視窗。點擊視窗右下角的 **「📂 在電腦開啟」** 按鈕，系統就會使用您電腦上預設的 PDF 閱覽程式開啟該檔案。
</details>

<details>
<summary><b>為什麼搜尋不到我知道存在的關鍵字？</b></summary>

1. **繁簡轉換問題**：系統目前統一將索引轉為繁體。如果您剛修改過轉換設定，請在「設定」或「AI 分析」頁面點擊 **「建立索引」** 並選擇 **「確定」** 以強制重新索引。
2. **OCR 品質**：如果內容過於模糊，OCR 可能未能正確識別。可在「清理管理」中新增校正規則。
</details>

<details>
<summary><b>PDF 預覽圖片無法載入</b></summary>

1. 請確認後端服務已啟動。
2. 檢查是否已安裝 `pymupdf` 依賴：`pip install pymupdf`。
</details>
```
