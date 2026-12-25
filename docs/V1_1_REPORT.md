# DCMS V1.1 — Smart Catalog & Assisted Entry: integration report

Batch DCMS-V1.1-01, 2026-12-25. Baseline `48bd1ba`, branch `dcms/v1.1-smart-catalog`.
狀態：Owner 已於 2026-12-25 驗收並授權 commit 與更新正式版（D49）。缺少可用授權的 Logo 留空，之後找到授權再補。正式版已於同日升級為 V1.1（schema 4）；下方「候選版本／正式版尚未升級」等敘述為升級前的紀錄。以下皆為實作方自己的檢查；Codex 參與了後端實作，它的審查不是完整的獨立審查。
契約：[contracts/V1_1_SMART_CATALOG.md](contracts/V1_1_SMART_CATALOG.md)。Logo 署名：[V1_1_LOGO_CREDITS.md](V1_1_LOGO_CREDITS.md)。

## 驗收回饋批次 DCMS-V1.1-03（2026-12-25）
以下取代本報告其他段落中的車廠 Logo 與改裝品牌數量。

- **市場國：**在表單選擇或更換真車品牌時，自動帶入該品牌的來源國；使用者自己選過的市場國不覆寫。Excel 匯入與既有收藏不自動填。
- **車廠 Logo：**115 → 122（新增 Alpine、Bentley 1919 版、Cadillac、Caterham、De Tomaso、Iso、Zastava，皆逐張目視）。其餘 30 個在 Commons 未找到可用授權且正確的標誌，包含 Abarth、Alfa Romeo、Lotus。
- **改裝品牌：**67 → 116（日本 81），資料依模型一般知識整理，未逐一查證；別名現在可在輸入建議中搜尋。
- **驗證：**前端 411/411、typecheck、lint、ruff、repo 保護通過；資料測試與備份還原演練 PASSED（`test-evidence/3019e2bb`，之後只改前端與 `tuners.json` 一筆合併）；8091 實測市場國、輸入建議、分類頁 122 張 Logo 無破圖。
- **Codex：**初審 FAIL（2 B、1 C），複審關閉手選市場國與 Amuse 重複；**仍開放**：在表單內剛新增品牌、清單尚未重新載入時按「儲存並繼續新增」，下一筆若立刻儲存會沒有市場國，或在自動帶入後取消會多問一次是否捨棄。

以下取代本報告其他段落中「無資料庫結構變更」「車輛年份不補入」的敘述。

**Owner 變更：**車輛年份即生產期間（`1984-1989`，仍在生產寫 `2025-`）；發售年份是模型的發售年份並如此標示；不需要車型版本資料。

**內容：**migration 004 新增 `diecast_models.vehicle_year_end`（0 表示仍在生產；Identity v1 只用起始年份，不變）；表單、清單、詳情、Excel 匯入匯出與補全支援期間；查詢候選顯示將補入的內容；你填的世代與候選不完全相同時不補入。車款資料 39 筆依公開資料（多為英文 Wikipedia）查證年份；Ferrari 296 GTB 停產年份來源不一致，留空。

**分工：**Claude Sonnet agent：後端、前端、車款年份查證；Lead：整合與修正；Codex：唯讀審查兩次。

**驗證：**完整測試 PASSED（unit 680、integration 325、備份還原演練；`test-evidence/d5fbd7c3`），之後的修正只動前端、`fetch_logos.py` 與文件；修正後前端 410/410、typecheck、lint、ruff、repo 保護通過。8091 瀏覽器實測：查詢補入、存檔、Excel 匯入補全、世代不同提示。

**Codex：**初審 FAIL（1 A、4 B、2 C），複審關閉 A、1 B、2 C；其餘 3 個 B（回復步驟、世代比對、PNG 檢查）在複審後修正或寫明限制，**未經 Codex 再確認**。

**限制：**仍在生產的標示多依 Wikipedia「present」；992 GT3 RS 可信度低；舊資料中只有起始年份的項目不會自動改成期間；同起始年份、不同結束年份的兩筆會被視為可能重複；未執行 Playwright e2e、覆蓋率與相依掃描；回復舊版未實際演練。

## 1. 分工
| Agent | 執行者 | 交付 |
|---|---|---|
| 01 車廠資料 | Claude Sonnet | `car_brands.json`、`vehicles.json` |
| 02 車廠 Logo | Claude Sonnet | `assets/logos/car`、`logos_car.json` |
| 03 模型製造商 | Claude Sonnet | `manufacturers.json`、Logo |
| 04 改裝品牌 | Claude Sonnet | `tuners.json`、Logo |
| 05 前端 | Claude Sonnet | Quick Entry、車款查詢、參考照片、匯入補全、內建資料匯入 |
| 06 後端 | Codex gpt-6.2-sol (high)，隔離 worktree | Reference 模組與 API、`RowChoice.fill`、快取 volume |
| 07 整合 | Claude Sonnet | 前後端對齊、資料檢查、OpenAPI、測試、候選版本 |

## 2–7. 資料與授權
| 類別 | 筆數 | 有 Logo | 無 Logo（顯示文字縮寫） |
|---|---|---|---|
| 真車品牌 | 152 | 115 | 37 |
| 模型製造商 | 64 | 13 | 51 |
| 改裝品牌（只作輸入建議） | 67 | 17 | 50 |

- 車款代表資料 306 筆（196 筆有 Wikidata ID，可取參考照片）。
- 來源：Wikidata、Wikimedia Commons。Logo 只收 Commons 中繼資料標明 PD、CC0、CC BY、CC BY-SA 的檔案；商標權仍屬各公司。
- **資料可信度**：別名、國家代碼、世代、生產年份，以及製造商／改裝品牌的部分條目，來自模型的一般知識，未逐一查證。使用時發現錯誤可直接改 JSON。
- Logo 只做了抽查目視；多數只以檔案結構與來源標題核對。

## 8. 程式與契約差異
- 新增 `/api/v1/reference/*`（目錄、車款查詢、照片預覽／確認、批次補全）。只增不改。
- 匯入 `RowChoice` 新增 `fill`（只補空白的世代與車型版本，納入 Preview Token）。
- 無 Schema 變更、無新服務、無新相依套件。新增可重建的 `reference_cache` volume（不在備份內）。
- `dcms_backup.py`：還原用的暫時專案改用記憶體掛載快取，避免留下多餘 volume。
- `run_tests.py`：一個還原演練原本取「排序第一的品牌」，會取到前一演練建立、備份裡沒有的 `later`（V1.0 就有的順序缺陷）；改為排除它，斷言不變。

## 9–11. 操作成果
- 品牌／製造商可用別名搜尋（日產 → Nissan、京商 → Kyosho）。打字只過濾清單，Enter 或點選才變更。
- 「儲存並繼續新增」保留品牌、製造商、比例，游標回到車款名稱。
- 「查詢車款資料」列出世代候選；「補入空白欄位」不覆寫已輸入內容，不把生產年份填成年份欄位。
- 參考照片：預覽、顯示作者與授權、確認後在沒有自己封面的品項上顯示。
- Excel 匯入預覽可選用補全，重新產生 Preview Token 後走原本的原子提交。
- 設定頁「加入內建車廠與模型製造商」：只新增缺少的名稱，可重跑。
- 線上查詢預設**關閉**；開啟後只送車廠與車款名稱。

## 12. 驗證
- `python scripts/run_tests.py`：第一次 FAIL（封面序列化 1 項、上述演練順序），修正後第二次 **PASSED**。第二次開跑後才做的審查修正只動前端、`fetch_logos.py` 與 `compose.yaml` 一行。
- ruff check／format、`check-repo-protection.sh`：通過（最終工作樹）。
- 前端 377/377，typecheck、lint 通過。
- 候選版瀏覽器實操：別名搜尋、車款查詢與補入、儲存並繼續新增、內建資料匯入（新增 151＋63，略過已存在 2）、115 個車廠 Logo 載入、console 0 錯誤。
- Codex 唯讀交叉審查：FAIL（1 A、5 B）→ 全部修正。針對性複審：A 與 3 個 B CLOSED，2 個 B OPEN、另 1 新 B、1 C → 已修正，**這最後一輪修正沒有經過 Codex 再確認**。
- **未做**：Playwright e2e 套件、`verify_batch.py`（覆蓋率、相依與秘密掃描）、三語雙主題的逐頁目視、瀏覽器內的 Excel 補全與參考照片流程（照片與匯入只經 HTTP 檢查）。
- **已知限制**：Wikimedia 對本工具的一般性 User-Agent 會限流（429），線上查詢或照片偶爾失敗，稍後重試。沒有 A–Z 名稱的品牌沒有 Logo。匯入補全每次最多 200 列。

## 13. 操作指南
**先試用候選版**（合成資料，與正式資料完全分開）：<http://127.0.0.1:8091>
1. 設定 → 「加入內建車廠與模型製造商」。
2. 要查 Wikidata 或參考照片時，打開「允許線上查詢車款資料」。
3. 我的收藏 → 新增：選品牌、製造商、比例，輸入車款名稱，按「查詢車款資料」，再按「儲存並繼續新增」。
- 停止：`docker stop dcms-v11-app-1 dcms-v11-db-1`；啟動：`docker start dcms-v11-db-1 dcms-v11-app-1`。

**正式版尚未升級。** 桌面捷徑只啟動現有容器，仍是 V1.0。目前 `D:\smart-inventory` 放的是未提交的 V1.1 程式碼：驗收前**不要**在此資料夾執行 `docker compose build` 或 `up`。

**驗收通過並授權後的升級步驟**（在專案資料夾；DCMS-V1.1-02 起**有**資料庫結構變更，schema 3 → 4）：
1. `python scripts/dcms_backup.py backup --output C:\Users\user\DCMS-backups`（記下產生的備份檔）
2. `docker tag dcms-app:local dcms-app:v10`（保留舊版映像）
3. `docker compose build app`
4. `docker compose stop app`，然後 `docker compose run --rm migrate`
5. `docker compose up -d --wait`

**回復舊版**：舊版映像無法使用升級後的資料庫，必須還原升級前的備份；升級後新增的資料不會在其中。
1. `docker tag dcms-app:v10 dcms-app:local`
2. `python scripts/dcms_backup.py restore --input <升級前的備份檔> --output C:\Users\user\DCMS-backups`
3. 依畫面提示執行 `python scripts/dcms_backup.py switch <新 volume> --confirm`

**限制：**若第 4 步中途中斷（之後顯示 version 4 was interrupted），上述還原會拒絕執行，因為它要先備份目前資料；此時不要自行操作，需先人工修正遷移紀錄（該次 `ALTER` 只有一句，不是全部套用就是完全沒套用）。

2026-12-25 以合成資料在獨立 Compose 專案完整演練通過：V1.0 備份 → 升級到 schema 4（舊資料一致）→ 用舊映像還原並 `switch`（回到 V1.0 資料）。上述「遷移中途中斷」情況未演練。
