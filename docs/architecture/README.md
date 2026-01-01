# 架構文件

此目錄存放系統架構設計文件。

## 檔案結構

```
architecture/
├── system-overview.md    ← 系統架構總覽
├── data-flow.md          ← 資料流程圖
├── indexing-pipeline.md  ← 索引建立流程
└── database-schema.md    ← 資料庫結構
```

## 使用 /explain 指令

當需要建立新的架構文件時，可使用：

```bash
/explain [架構主題]
```

AI 會以圖表優先的方式產生說明，可直接存入此目錄。
