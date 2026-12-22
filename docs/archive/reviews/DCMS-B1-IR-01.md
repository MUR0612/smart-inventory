# DCMS-B1-IR-01 獨立工程審查

## 1. Executive Summary

**最終結論：FAIL。現階段不建議 Frank 授權本機 Commit。**

確認有兩項驗收不符。第一，正常 Compose build 的允許規則會納入 `db/migrations/` 下額外的 `.sql` 檔，即使 Git 已忽略該檔，現有 canary 也測不到這條路徑。第二，標籤刪除遇到關聯數變動時，`STALE_DATA_VERSION` 回應缺少 CP-5 規定的 `current_updated_at`，現有測試還把缺欄位的回應固定成預期值。

分支、HEAD、兩種清單回應、三組 Golden Vectors、七張業務表的 DDL，以及 MySQL migration 中途失敗的處理均與已定位的規格相符。原始 JUnit 和 coverage 檔支持 **572 項測試通過及 96.3% 後端覆蓋率**，但沒有足夠資訊把該次執行綁定到目前未提交檔案的完整內容。

## 2. M2.01–M2.04 驗收矩陣

| 里程碑 | 獨立核對 | 判定 |
|---|---|---|
| **M2.01 後端骨架與安全** | Router、service、repository、DB 職責清楚。Compose 只常駐 `app`、`db`，應用程式只發布至 loopback，DB 無主機連接埠。查核了 Host／Origin、請求大小限制、錯誤與紀錄邊界、依賴鎖定及測試隔離設定。正常 build 的私有資料排除規則有缺口。 | **FAIL** |
| **M2.02 Schema 與 migrations** | 七張業務表 DDL 與 CP-1 一致。Seed 有 249 個不重複國碼。應用程式帳號採表級權限，國家與 migration registry 只讀。中途失敗保留未完成標記，readiness 拒絕服務。 | **已核對條件符合** |
| **M2.03 Identity、交易與併發** | 三組 Golden Vectors 獨立重算通過。核對了 maker 排他鎖、固定鎖序、鎖內 revision 驗證、精確重複的唯一約束、潛在重複的重新確認，以及不確定提交結果的處理。併發與故障測試包含獨立 MySQL 連線。 | **已核對條件符合** |
| **M2.04 收藏與分類 API** | Model 分頁、分類完整清單、國家唯讀及主要 CRUD 契約相符。標籤刪除的衝突回應不符合 CP-5。 | **FAIL** |

M2.02、M2.03 的判定限於可核對的正式條件。未定位獨立的 Phase 2 Development Plan，無法確認其中是否另列硬性關卡。

## 3. Findings

| ID | 嚴重程度 | 證據與影響 |
|---|---|---|
| **IR-01** | **P1 高，阻擋驗收** | **PF-03 未完整修正。** `.dockerignore` 允許整個 `db/migrations/*.sql`，Dockerfile 又將該目錄複製進映像。Git 忽略的本機 SQL 備份仍符合 Docker 的允許規則。檢查腳本先透過 `git ls-files` 建立暫存副本，因此待驗證的 Git 忽略檔在 Docker 接手前就已被移除。以合成檔名唯讀比對規則，沒有讀取實際備份或確認任何資料外洩。[.dockerignore](D:/smart-inventory/.dockerignore:12) · [Dockerfile](D:/smart-inventory/Dockerfile:25) · [canary 腳本](D:/smart-inventory/scripts/check-repo-protection.sh:43) · [Docker build context 規則](https://docs.docker.com/build/concepts/context/#dockerignore-files) |
| **IR-02** | **P2 中，阻擋 CP-5 驗收** | **標籤刪除衝突少回傳欄位。** CP-5 規定分類 `STALE_DATA_VERSION` 帶 `details.current_updated_at`。當標籤關聯數已變，服務只回傳 `current_model_count`。整合測試以完整物件相等斷言接受這個回應，現有綠燈因此無法證明此條契約成立。[CP-5](D:/smart-inventory/docs/contracts/BATCH1_CONTRACT.md:267) · [服務](D:/smart-inventory/backend/app/services/catalog.py:98) · [整合測試](D:/smart-inventory/tests/backend/integration/test_catalog.py:119) |
| **IR-03** | **P2 中，驗收證據缺口** | **測試產物可核算，來源無法精確對應。** Run 記錄只有基準 HEAD 與 98 個未提交檔案的數量。內容改變後，這兩個值仍可能相同。報告列為 PASS 的 `TC-SEC-001` 至 `004` 也沒有對應的原始掃描紀錄或 exit code 可在該 run 核對。[run.json](D:/smart-inventory/test-evidence/f951056e/run.json:5) · [產物生成程式](D:/smart-inventory/scripts/run_tests.py:432) · [TEST_EVIDENCE](D:/smart-inventory/docs/TEST_EVIDENCE.md:22) |
| **IR-04** | **P2 中，正式來源缺口** | **未定位獨立的 Phase 2 Development Plan、原始批次授權及 M2.01 前置審查紀錄。** 已讀專案指令、協作流程、凍結九份文件、Batch 1 contract、決策、進度與測試證據。RTM 和 Golden Vectors 都位於凍結的 `TEST_PLAN.md`。未找到 `D:\smart-inventory` 自身的 `AGENTS.md`。依 `FREEZE-01` 採 Repo 封存文件為準，沒有用 Reconciled 歷史副本推定缺少的驗收標準。[專案指令](D:/smart-inventory/DCMS_Project_Instructions.md) · [協作流程](D:/AI_COLLABORATIVE_ENGINEERING_WORKFLOW.md:40) · [FREEZE-01](D:/smart-inventory/docs/DECISIONS.md:186) · [RTM](D:/smart-inventory/docs/TEST_PLAN.md:453) |

## 4. 規格與 API 契約一致性

- **分頁差異正確。** `GET /models` 回傳 `{items, pagination: {page, page_size, total_items, total_pages}}`，預設每頁 50，可選 25、50、100。國家、車廠、模型製造商及標籤清單回傳完整的 `{items, total}`。這項區別在程式、契約、現有 OpenAPI 和原始測試快照一致。[Models API](D:/smart-inventory/backend/app/api/v1/models.py:24) · [Catalog API](D:/smart-inventory/backend/app/api/v1/catalog.py:25) · [CP-5](D:/smart-inventory/docs/contracts/BATCH1_CONTRACT.md:234)
- **AMD-01、AMD-02 有本機正式決策紀錄。** `DECISIONS.md` 記載 Frank 核准 CP-1 至 CP-8，其中 CP-7 對應 AMD-01，CP-6 對應 AMD-02。核准紀錄目前在未提交 diff，未取得獨立的原始授權可核對。程式有 `/system/live`，寫入故障證據涵蓋 `not_committed` 與 `unknown`，國家 API 僅有讀取路由，資料庫應用程式帳號也只有讀取權限。[決策紀錄](D:/smart-inventory/docs/DECISIONS.md:194) · [API 修訂](D:/smart-inventory/docs/API_SPEC.md:58) · [表級授權](D:/smart-inventory/backend/app/db/migrations.py:33)
- **Migration 失敗處理符合 MySQL 8.4。** Runner 先持久化 `applied_at = NULL` 再執行語句。現有測試斷言第二條 DDL 失敗後，第一張表仍存在、readiness 失敗、後續執行拒絕繼續。MySQL 的 atomic DDL 保證單條受支援 DDL 的原子性，無法將前面已成功的 DDL 一併回滾。[Runner](D:/smart-inventory/backend/app/db/migrations.py:149) · [中斷測試](D:/smart-inventory/tests/backend/integration/test_migrations.py:102) · [MySQL 8.4 Reference Manual](https://dev.mysql.com/doc/refman/8.4/en/atomic-ddl.html)

## 5. 實際驗證指令與結果

| 指令 | 結果 |
|---|---|
| `git rev-parse --show-toplevel --abbrev-ref HEAD`、`git rev-parse HEAD`、`git status --porcelain=v1 -uall` | Repo、分支、HEAD 符合基準。盤點 11 個 tracked 修改及 87 個未追蹤檔。 |
| `git diff --check 24f69cc`、`git diff --cached --name-only`、`git ls-files -o --exclude-standard` | Tracked diff 無空白格式錯誤，有 Git 換行轉換提示。暫存區為空，另列未追蹤檔納入審查範圍。 |
| `git check-ignore --no-index --stdin -z`、`git ls-files -ci --exclude-standard` | 使用既有腳本的合成路徑重驗，56 個應忽略和 24 個應保留的路徑全部符合，沒有 tracked 檔匹配 ignore 規則。 |
| `python -B -X utf8 -`，從 stdin 執行唯讀核對 | 解析 71 個 Python 檔的語法。比對七張表的 DDL、249 個 seed 國碼、三組 Golden Vectors、JUnit、coverage、案例映射與 OpenAPI。三組向量均與 `git show 24f69cc:docs/TEST_PLAN.md` 中原始 UTF-8 位元組及預期摘要一致。 |
| `docker version --format '{{.Server.Version}}'`、Git Bash `-n` | Docker named pipe 和 Git Bash 初始化均被環境拒絕存取。Docker 整合套件、build canary 與 Gitleaks 沒有獨立重跑。 |

## 6. 測試證據與 RTM 判定

- **572 項可核算。** `f951056e` 的 isolated JUnit 有 416 項，shared JUnit 有 156 項，兩份均為零失敗、零錯誤、零跳過。另有 15 個通過的主機檢查。由 coverage JSON 重算 statements 加 branches，後端 **96.3%**、services **99.8%**、identity **100%**，均達已列門檻。覆蓋範圍是已實作的 Batch 1 後端，且有 IR-03 的來源對應限制。[pytest 原始輸出](D:/smart-inventory/test-evidence/f951056e/pytest.txt) · [Coverage JSON](D:/smart-inventory/test-evidence/f951056e/coverage.json)
- **併發測試使用實際獨立連線。** 請求由 barrier 同步觸發，UoW 向 engine pool 取出各自的連線。鎖逾時和 deadlock 測試另以直接 MySQL 連線持鎖，能確認第二個資料庫 session 確實參與。這些測試支持已測場景的行為，無法證明所有排程均無 deadlock。[併發測試](D:/smart-inventory/tests/backend/integration/test_concurrency.py:22) · [獨立持鎖連線](D:/smart-inventory/tests/backend/integration/test_concurrency.py:119) · [UoW](D:/smart-inventory/backend/app/db/uow.py:75)
- **338 個規劃案例重算為 113 PASS、16 PARTIAL、209 NOT RUN。** `TC-ARC-007` 原列缺少人工架構審查，本次已補做。`TC-CAT-010` 含本批必要的 API 行為，刪除及 revision 更新已有證據，但衝突回應仍有 IR-02。`TC-SEC-004` 雖列 PASS，正常 build 的排除條件仍有 IR-01。`TC-ARC-006`、`TC-ARC-015`、`TC-SEC-005` 及 `TC-GATE-003–005` 涵蓋本批已有的依賴、建置、資料排除或追溯義務，仍欠完整證據。實際 React、瀏覽器流程、合併、改裝、匯入與還原的缺項依現有範圍保留為後續工作。未取得 Phase 2 Development Plan 前，無法將所有其餘缺項正式判為本批豁免。[凍結驗證計畫](D:/smart-inventory/docs/TEST_PLAN.md:39) · [案例證據](D:/smart-inventory/docs/TEST_EVIDENCE.md:38)

## 7. PF-01～PF-05 與未解決風險

| 項目 | 審查判定 |
|---|---|
| **PF-01、PF-02** | Git ignore 的現有正反案例已獨立驗證，80 個合成路徑全部符合。 |
| **PF-03** | **未完整修正。** 正常 Compose build 與測試副本的輸入集合不同，見 IR-01。 |
| **PF-04** | 修正存在。最外層攔截未處理例外，回傳安全錯誤並記錄受限欄位。原始案例映射含 canary 通過紀錄。[請求邊界](D:/smart-inventory/backend/app/api/middleware/boundary.py:51) · [紀錄格式](D:/smart-inventory/backend/app/core/logging.py:44) |
| **PF-05** | 已核對映像 digest 固定、`--network none`、遮罩及合成 token 控制。控制測試把任何非零退出都視為偵測成功，無法單獨區分「找到 token」與「掃描器執行失敗」。本次也缺少工作樹及全 refs 掃描的原始結果。[Gitleaks 腳本](D:/smart-inventory/scripts/secret-scan.sh:10) |

執行期 DB 連線使用 TLS，依賴內部 Compose 網路作為隔離邊界，未驗證 DB 伺服器身分。依賴和映像採固定版本及雜湊。版本清單可查，本批所需的新依賴核准、授權條款及乾淨建置證據仍未完整對應。既有測試 runner 有專案名、run ID 及資源標籤檢查，歷史紀錄報告其他資源未變，本次未操作 Docker 資料卷。[TLS 設定](D:/smart-inventory/backend/app/db/engine.py:28) · [資源檢查](D:/smart-inventory/scripts/run_tests.py:148)

## 8. 最終 Git 狀態

- Repo 為 `D:\smart-inventory`，分支為 `dcms/batch-1-core-foundation`，HEAD 為 `24f69cc46c2a648730666c76843f04233db4f2f3`。
- **11 個 tracked 修改、87 個未追蹤檔、0 個暫存變更。** 相對本機記錄的 `origin/main` 為 `0/0`。本機 reflog 未見基準後的 Batch 1 commit。
- 目前 diff 和 OpenAPI 未見 M2.05 實作。審查期間未修改產品、測試或規格，未執行 Git 寫入、安裝依賴或使用真實收藏資料。

## 9. Commit 建議

**不建議 Frank 現在授權本機 Commit。** 重新送審需先修正 PF-03 的正常 build 路徑與 CP-5 衝突回應，並補齊正式批次驗收依據，以及能對應到送審工作樹的回歸與安全證據。本次審查到此結束。