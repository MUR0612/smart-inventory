# DCMS — 模型車收藏管理系統

管理私人模型車收藏的本機 Web 應用程式：持有、預購、願望清單，支援 Excel 匯入匯出、備份還原，介面有繁體中文、日文、英文。

> **English:** A self-hosted web app for managing a diecast model car collection (FastAPI · React · TypeScript · MySQL 8.4 ·
> Docker Compose). Assisted data entry with a built-in car catalog, Excel import with preview, verified backup/restore,
> and three UI languages.

![收藏總覽](docs/images/overview.png)

| 車庫檢視 | 快速輸入：查詢車款資料 |
|---|---|
| ![車庫檢視](docs/images/garage.png) | ![快速輸入](docs/images/quick-entry.png) |

淺色主題與日文介面：

![表格檢視（日文、淺色主題）](docs/images/table-ja.png)

<sub>畫面中的收藏是合成資料，封面是為本專案程式繪製的示意插圖。車廠名稱與標誌屬各權利人所有，僅用於辨識
（[標誌來源與授權](docs/V1_1_LOGO_CREDITS.md)）。</sub>

## 功能

- **收藏管理**：持有、預購（可分批到貨）、願望清單；搜尋、多條件篩選、表格與車庫兩種檢視。
- **減少手動輸入**：內建車廠、模型製造商與改裝品牌清單；內建 240 個車款（25 個車廠）的世代資料，輸入車款名稱即可帶出生產期間；依車廠自動帶入市場國。
- **資料交換**：Excel／CSV 匯入（欄位對應 → 名稱對照 → 預覽核對 → 提交），匯出 XLSX／CSV／JSON。
- **防止重複**：完全相同的品項不能重複建立；相似的要比較確認；重複的兩筆可預覽後合併。
- **封面照片**：上傳後自動縮放、重新壓縮，不保存原始檔。
- **備份與還原**：還原到新的資料庫磁碟區，檢查過後才切換，原資料保留。
- **線上查詢（預設關閉）**：開啟後只把車廠與車款名稱送到 Wikidata／Wikimedia，不傳收藏內容。

## 架構

```mermaid
flowchart LR
    B["瀏覽器<br/>React 19 + TypeScript"] -->|"127.0.0.1:8080<br/>REST /api/v1"| A["app 容器<br/>FastAPI（同時提供前端靜態檔）"]
    A -->|內部網路| D[("db 容器<br/>MySQL 8.4")]
    A -.->|"預設關閉"| W["Wikidata／Wikimedia"]
```

單一後端（模組化單體）加一個資料庫，兩個容器，沒有多餘的中介服務。前端在映像建置時編譯，執行時不需要 Node.js。

| 層 | 技術 |
|---|---|
| 前端 | React 19、TypeScript、Vite、React Router、手寫 CSS；API 型別由 OpenAPI 自動產生 |
| 後端 | Python 3.12、FastAPI、Pydantic、Pillow、openpyxl |
| 資料庫 | MySQL 8.4，以編號的 SQL 檔做版本遷移 |
| 部署 | Docker Compose，多階段建置，映像以 digest 固定版本 |
| 測試 | pytest、Vitest、Testing Library、Playwright、axe-core |

## 工程上的處理

- **交易與併發**：每次寫入是一個資料庫交易，依固定順序鎖列；以版本號擋下過期的覆寫。
- **匯入安全**：先預覽再提交；有錯誤的列不寫入；預覽後資料若被改過，要求重新預覽。
- **資料庫遷移**：每個遷移檔記錄 SHA-256，內容被改過或版本不認得就中止，服務不會就緒。
- **復原**：備份包建立後會驗證；升級與退回舊版的流程以合成資料演練過。
- **本機安全**：只綁定 `127.0.0.1`、檢查 Host 與 Origin、CSP；資料庫不開對外連接埠，應用程式與遷移使用不同帳號；
  app 容器唯讀並移除 Linux capabilities。
- **外部資料**：只連固定的 Wikimedia 主機、限 HTTPS；沒有確認授權的素材不放進專案。

## 測試

V1.1 的結果（2026-12-25）：後端單元測試 680 項、整合測試 325 項（使用一次性環境裡的真實 MySQL）、前端測試 411 項通過。

```bash
python scripts/run_tests.py             # 後端全部測試，使用拋棄式 MySQL
cd frontend && npm ci --ignore-scripts && npm test
```

## 快速開始

需要 Docker（在 Windows 的 Docker Desktop 上驗證）與 Python 3。

```bash
python scripts/init_env.py              # 建立 .env（隨機密碼，不會覆蓋既有檔案）
docker compose build app
docker compose run --rm migrate         # 建立資料庫結構
docker compose up -d --wait             # 完成後開 http://127.0.0.1:8080/
```

在「系統設定」按「加入內建車廠與模型製造商」即可開始使用。停止用 `docker compose stop`；
**不要執行 `docker compose down -v`**，那會刪除收藏。升級、備份還原與疑難排解見 [操作與維護手冊](docs/OPERATIONS.md)。

## 開發方式

這個專案由我主導、AI 代理協作完成：我決定需求與取捨、實際操作驗收；Claude Code 負責主要實作，Codex 做唯讀的獨立審查。
流程上要求每批工作有授權範圍、時間上限與可查的測試證據（[工作流程](docs/AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md)、
[決策紀錄](docs/DECISIONS.md)、[經驗教訓](docs/ENGINEERING_LESSONS_LEARNED_V3.0.md)）。

## 已知限制

- 沒有登入機制，設計給單人在自己的電腦上使用，不可對外開放。
- 備份檔沒有加密。
- 只在 Chrome（主要）與 Edge 驗證；Firefox、Safari、手機與螢幕閱讀器未驗證。
- 部分車廠沒有可用授權的標誌，以文字代替。

## 文件

[架構](docs/ARCHITECTURE.md) · [資料模型](docs/DATA_MODEL.md) · [API 契約](docs/API_SPEC.md) ·
[資料交換與復原](docs/DATA_EXCHANGE.md) · [V1.1 報告](docs/V1_1_REPORT.md) · [進度紀錄](docs/PROGRESS.md)
