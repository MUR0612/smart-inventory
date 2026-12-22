# DCMS Phase 1A：舊系統基準驗證報告

- 日期：2026-12-22
- 驗證版本：`main` @ `d51ad5e`
- 環境：Windows 11、Docker 28.5.1、Compose 2.40.0、主機 Python 3.14.7、Node 24.19.0、服務容器 Python 3.12
- 範圍：只做驗證與文件，沒有修改應用程式、架構或既有資料庫。

## 1. 摘要

| 項目 | 結果 |
|---|---|
| 目前檔案與 `main` 歷史的秘密掃描 | 無發現 |
| 本機舊歷史 | 4 筆命中（資料庫密碼） |
| 舊系統啟動、migration、健康檢查 | 通過（隔離環境） |
| 後端單元、整合、故障注入、升級、smoke、前端測試 | 全部通過 |
| **瀏覽器實際操作前端** | **失敗：登入後主畫面全部空白**（確定缺陷） |

舊系統後端可作為可靠的基準；前端目前無法使用，而既有測試沒有抓到。

## 2. Repository 與安全狀態

### 2.1 Git

- 開始時 `main` 與 `origin/main` 一致，工作目錄乾淨。
- 本次只新增本報告（未 commit、未 push）。
- 本機的 `master`、`fix/brief-remediation` 保留含密碼的舊歷史，**不可推送**。
- `.gitignore` 排除 `.env`、`.env.*`、`*.credentials`、`dist/`、`*.zip`。**沒有排除 `*.xlsx`、`*.xls`、`*.csv`**，真實 Excel 清單若放進專案目錄，可能被誤提交。

### 2.2 Gitleaks v8.28.0

| 範圍 | Exit | 結果 |
|---|---|---|
| 工作檔案（`bash scripts/secret-scan.sh`） | 0 | 無發現 |
| `main` 歷史（1 commit） | 0 | 無發現 |
| 所有本機 ref（18 commits） | 1 | 4 筆，全在舊 commit `8e22b62` |

4 筆位置：`POWERSHELL_TESTING_GUIDE.md:13`、`k8s/configmap.yaml:15, 21, 22`。這不是完整清單，[SECURITY.md](SECURITY.md) 另列有其他曾含密碼的舊檔案。

### 2.3 環境範本與本機設定

- `.env.example` 的秘密欄位全是 `CHANGE_ME`。`config.py` 與 `migrate.py` 有拒絕此佔位值的程式碼。
- 專案內沒有 `.env`。主機環境變數沒有 `DB_*`、`MYSQL_*`、`AUTH_*`、`SERVICE_TOKEN`。
- 本機相關映像的內建環境變數沒有密碼類欄位。
- `kubectl` 沒有列出任何 context。

### 2.4 尚未解決（需 Frank 確認）

- **舊 volume `smart-inventory_mysql-data` 仍存在**（建立於 2025-10-15）。推測仍使用舊密碼，也可能有舊資料。本次沒有掛載或讀取。
- 本機有 `gcr.io/...` 的舊服務映像，表示過去可能部署到 GCP。雲端叢集、資料庫或映像是否仍存在，**未驗證**。
- 舊資料庫密碼是否輪替：未確認。
- API 憑證：Frank 表示已撤銷（未獨立驗證）。

## 3. 執行期驗證

### 3.1 隔離方式

- Compose 專案 `smart-inventory-test` 與 `si-upgrade-*`，使用 `init_env.py` 產生的合成憑證。
- 對外只開 gateway，綁 `127.0.0.1`（18080、18181、18182）。執行前這些 port 沒有衝突，也沒有任何既有容器。
- 結束後容器數為 0，volume 清單與執行前完全相同。

### 3.2 結果

| 檢查 | 結果 |
|---|---|
| Compose 建置與啟動 | 通過 |
| 資料庫初始化與 migration 1、2 | 通過，7 張資料表 |
| 應用帳號權限 | 只有 SELECT、INSERT、UPDATE、DELETE |
| MySQL、Redis、兩個服務健康檢查 | healthy |
| Gateway 連線 | 通過（沒有定義容器 healthcheck） |
| 對外 port | 只有 `127.0.0.1:18080` |
| 前端呼叫後端（瀏覽器、viewer 帳號） | 登入與各 API 回 200，console 無錯誤 |
| 前端畫面 | **失敗**，見 3.3 |

服務 log 有 11 行 error，內容是上游拒絕連線、登入限流、資料庫中斷後的重試，和故障注入測試相符。

### 3.3 確定缺陷

**D1（阻斷）：登入後所有頁面空白。**
- `frontend/styles.css:31-37` 把 `.content-section` 設為 `display: none`，只有 `.active` 才顯示。
- `frontend/app.js` 的 `showSection()` 只切換 `hidden` 屬性，從未加上 `.active`。
- 在瀏覽器記憶體中暫時加上 `.active` 後，Dashboard、Products、Inventory、Orders、Reports 都能顯示資料。檔案沒有修改。
- 既有 jsdom 測試不套用樣式，smoke test 只檢查 HTML 內容，所以都沒抓到。

**D2（輕微）：側欄使用者資訊與登出按鈕幾乎看不見。**
`.user-box` 是白字（`styles.css:168`），側欄背景是淺灰（`styles.css:5`）。

staff 帳號的畫面操作（新增、編輯、刪除表單）**未驗證**。

## 4. 測試指令與結果

| # | 指令 | Exit | 通過 | 失敗 | 略過 |
|---|---|---|---|---|---|
| 1 | `bash scripts/test-unit.sh`（inventory） | 0 | 36 | 0 | 0 |
| 2 | 同上（order） | 同上 | 30 | 0 | 0 |
| 3 | 同上（frontend，`npm test`） | 同上 | 2 | 0 | 0 |
| 4 | `KEEP=1 bash scripts/test-compose.sh`（smoke） | 0 | 17 項檢查 | 0 | 0 |
| 5 | 同上（integration 與 fault） | 同上 | 29 | 0 | 0 |
| 6 | `bash tests/upgrade/run_upgrade_test.sh legacy_compose 18181` | 0 | 7 項升級檢查＋17 項 smoke | 0 | 0 |
| 7 | `bash tests/upgrade/run_upgrade_test.sh legacy_k8s 18182` | 0 | 7 項升級檢查＋17 項 smoke | 0 | 0 |

- 指令 4 至 7 設定 `PYTHON` 指向 scratchpad 的臨時 venv（安裝 `tests/requirements.txt`）。
- `KEEP=1` 保留環境做瀏覽器檢查，之後以 `docker compose -p smart-inventory-test ... down -v` 清除。
- 單元測試各有 1 個 Starlette 棄用警告（`httpx` 搭配 `TestClient`）。
- 單元測試在容器內下載鎖定版本套件；`npm ci` 重建了被忽略的 `tests/frontend/node_modules`。
- 測試建置的映像（`smart-inventory-test-*`、`si-upgrade-*`）與 build cache 仍留在本機。

**未執行**
- Kubernetes 部署與 `deploy/deploy.sh`：需要叢集，不在本次範圍。
- `scripts/traffic_check.py`、`scripts/package.sh`：不是基準測試。
- Lint、CI：專案沒有設定。
- 備份與還原：專案沒有相關流程。

## 5. 架構依賴

### 5.1 現況

| 元件 | 職責 | 依賴 |
|---|---|---|
| Inventory Service | 登入、商品、庫存、庫存預留 | MySQL（必要）、Redis（快取與事件，可降級）、shared |
| Order Service | 訂單流程、狀態、對帳重試 | MySQL、Inventory HTTP API（service token）、Redis 訂閱、shared |
| MySQL 8.4 | 唯一持久資料 | volume；schema 只由 `db/migrate.py` 管理 |
| Redis 7.4 | 商品快取、示範用事件 Pub/Sub | 無持久需求 |
| Nginx | 靜態前端、路由、CSP 等安全標頭、登入限流、移除外部 `X-Service-Token`、64 KB 上限 | 兩個服務的固定主機名 |
| Kubernetes manifests | base、local 與 GKE overlays、migrate job、HPA | 上述所有元件；**未做叢集驗證** |
| Frontend | 原生 JS、Bootstrap 5.3.3、Chart.js 4.4.4、Font Awesome（CDN） | `/api/auth`、`/api/inventory`、`/api/orders` |

### 5.2 改成單一 FastAPI 時要處理

1. 靜態檔案服務改由 FastAPI 提供。
2. CSP、安全標頭、登入限流、請求大小上限要在應用內重做或明確捨棄。
3. 登入路由目前在 Inventory Service，需搬入新應用（若保留登入）。
4. 移除訂單時：`inventory_client`、service token、庫存預留、對帳迴圈、`/api/orders` 呼叫、Dashboard 訂單卡片、Orders 頁、報表中的訂單部分一起移除。
5. Redis：快取與事件在單機收藏情境沒有明顯需求。
6. 整合、smoke、升級測試都依賴訂單與 gateway，需重寫。

### 5.3 建議遷移順序（提案，未執行）

1. 修 D1、D2，讓舊系統可作為畫面參照（也可決定不修，直接重做前端）。
2. 核准資料模型與第 6 節的待決事項。
3. 決定舊 volume：備份、保留或刪除。
4. 建單一 FastAPI 骨架，沿用 `shared/` 的設定、log 與 migration 作法。新資料庫、新 volume，不改舊 schema。
5. 收藏 CRUD、搜尋、篩選、排序，附單元與 API 測試。
6. 預購到貨與願望標記。
7. 備份與還原，並實際演練。
8. Excel 匯入與預覽（在備份可用之後才匯入真實資料）。
9. 前端完成後，移除 Order Service、Redis、Nginx、Kubernetes manifests 與舊測試。

## 6. Phase 1 需求缺口

以下是待確認事項，`DCMS_PHASE_1.md` 沒有被修改。

### 6.1 模型識別與重複偵測
- 「同款」由哪些欄位決定沒有定義。候選：模型製造商＋產品編號＋比例＋塗裝＋版本；產品編號缺漏時改用真車品牌＋車型。
- 塗裝、版本是選填。MySQL 的唯一索引把 NULL 視為彼此不同，需用空字串或其他規則。
- 需定義比對前的正規化：大小寫、全形半形、空白、連字號。
- 編輯某列後和另一列變成相同時，要阻擋還是合併？

### 6.2 品牌與國家
- 品牌國家以何者為準（創立地或現在母公司）？例如品牌被跨國收購。
- 聯名、虛構車款、無法歸類的品牌怎麼處理？
- 建議品牌獨立成表，國家掛在品牌上。

### 6.3 數量、到貨、願望
- 兩種數量都是 0 且沒勾願望時，該列不屬於任何檢視。要自動刪除、禁止，或提供「全部」檢視？
- 已收藏數量減少（售出、遺失、送人）和預購取消沒有定義。
- 到貨登記沒有防重送、撤銷或歷史紀錄。
- 是否需要記錄預購店家、訂購日、預計發售時間？

### 6.4 Excel 匯入
- 檔案格式未定。解析 `.xlsx` 很可能需要新增依賴，須經核准。
- 重複匯入同一檔案可能讓數量加倍。
- 檔內重複、或與既有列重複時，是加總、覆蓋還是略過？
- 「編號」若在 Excel 中是數值格式，前導零在匯入前就已遺失。
- 要整批成功或整批取消？
- 現有 gateway 上限 64 KB，上傳檔案可能超過。
- 目前只描述「已擁有」清單；是否有預購或願望清單也要匯入？

### 6.5 單機操作
- `init_env.py` 與 `.env.example` 預設 `GATEWAY_BIND=0.0.0.0`，區網可連入。單機應改 `127.0.0.1`。
- 前端資源來自 CDN，離線時畫面會壞。
- 是否仍需要登入與 viewer／staff 角色？
- 資料只在 Docker volume，`down -v` 會刪除全部資料。

### 6.6 與專案指令的差異
`DCMS_Project_Instructions.md` 的候選項目中，以下沒有出現在草案：排序、備份與匯出、取得日期、收藏位置、備註、系列與自訂標籤。需確認是延後還是遺漏。建議把備份列入第一版。

## 7. 設計與前端 Skills

本次只盤點名稱與說明，沒有執行任何設計 Skill。

| Skill（`~/.claude/skills`） | 用途 | 對本專案 |
|---|---|---|
| `ui-ux-pro-max` | UI/UX 規則、版面、表單、無障礙 | **建議**作為主要設計參考，支援多種技術 |
| `web-design-guidelines` | 依 Web Interface Guidelines 審查 UI 程式 | **建議**用於驗收 |
| `design-system` | token 與元件規格 | 適合定義色彩、間距、字級，可用 CSS 變數實作 |
| `design` | 品牌、logo、簡報等綜合設計 | 範圍過廣，暫不需要 |
| `ui-styling` | shadcn/ui 與 Tailwind | 需改用 React／Tailwind，**需要新依賴並重寫前端** |
| `design-taste-frontend` | 公司形象網站風格 | 不適合資料管理介面 |
| `image-to-code` | 先生成設計圖再實作 | 不建議 |
| `playwright-cli` | 瀏覽器自動化測試 | 可補上目前缺少的畫面測試（需評估依賴） |

另有 `~/.agents/skills` 的 `hallmark`（新頁面設計）與 `modern-web-guidance`（前端最佳實務查詢），供其他代理工具使用，未出現在本次 Claude Code 的可用清單。可用的內建 plugin 另有 `design:accessibility-review`。

**建議的介面方向（需 Frank 確認）**
- 沿用原生 JS 與 Bootstrap 5.3，不加框架或建置工具。
- 以高密度表格為主，上方固定搜尋與篩選列。
- 已收藏、預購中、願望清單用分頁切換；新增與編輯用側邊面板或對話框。
- 伺服器端搜尋、排序、分頁。
- CDN 檔案改為本地提供，支援離線。
- 加一個真正套用 CSS 的瀏覽器冒煙測試，避免再出現 D1。

## 8. 新增或修改的檔案

- 新增 `docs/DCMS_BASELINE_REPORT.md`（本檔）。
- 沒有修改其他受版控檔案。

## 9. 風險與阻礙

| 風險 | 等級 | 處置 |
|---|---|---|
| D1：前端無法使用 | 高 | 核准修正或決定重做前端 |
| 舊 volume 與可能殘留的雲端資源 | 中 | Frank 確認 |
| 誤推舊歷史分支 | 中 | 不使用 `git push --all`；可考慮另存後刪除舊分支 |
| 真實 Excel 被提交 | 中 | 檔案放在專案目錄外，或加入 ignore 規則 |
| 預設對區網開放 | 中 | 改為 `127.0.0.1` |
| 沒有備份流程 | 中 | 匯入真實資料前完成 |
| 沒有 CI，畫面缺陷無測試 | 中 | Phase 4 前先補瀏覽器冒煙測試 |

本次沒有被環境阻擋的測試。

## 10. 需要 Frank 決定

1. D1、D2 要現在修，還是留到新前端一起處理？
2. 舊 volume 要備份、保留還是刪除？GCP 上是否還有資源？
3. 訂單模組是否整個移除？
4. 是否改為單一 FastAPI，並移除 Redis、Nginx、Kubernetes？MySQL 是否沿用？
5. 是否保留登入與角色？
6. 「同款」的判定欄位。
7. 第一版是否納入排序、備份與匯出、備註、取得日期、收藏位置、標籤？
8. Excel 的格式、重複匯入規則，以及解析套件是否核准。
