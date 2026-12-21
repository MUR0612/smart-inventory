# DCMS Phase 1A.1：安全整改與收尾

- 日期：2026-12-22
- 基準：`main` @ `d51ad5e`，本次修改尚未 commit
- 原始基準報告：[DCMS_BASELINE_REPORT.md](DCMS_BASELINE_REPORT.md)（保留原樣）
- Phase 1D 暫停，未開始 Phase 2。

## 1. 摘要

- 忽略規則已涵蓋 Excel、CSV、資料庫備份、匯入匯出和執行期資料。
- 舊系統預設只綁 `127.0.0.1`，回歸測試全部通過。
- 舊 Git 歷史可以安全移除（不會遺失原始碼），清理指令已備妥，**尚未執行**。
- GCP 資源**無法查核**：本機 `gcloud` 的登入憑證已失效。
- Phase 1A 可以做技術收尾，但**不能完全結案**，原因見第 11 節。

## 2. 已核准的 A-CLOSE 決策

專案內沒有決策登記檔，故記錄於此。ADR-001 至 ADR-044 不在本機，沒有推測補寫；請提供核准版本。

| 編號 | 決策 | 狀態 |
|---|---|---|
| A-CLOSE-01 | 不修舊前端缺陷 D1、D2，於未來實作階段以新前端取代 | 已記錄，前端未修改 |
| A-CLOSE-02 | 私有收藏資料不得進版本控制 | 本次完成（限制見第 3 節） |
| A-CLOSE-03 | 檢查含秘密的舊 refs，準備安全清理 | 盤點完成，清理待核准 |
| A-CLOSE-04 | DCMS 預設只綁 localhost | 舊系統設定完成；新系統須沿用 |
| A-CLOSE-05 | 未來前端資源本地提供，不依賴 CDN | **未來實作需求**，未實作 |
| A-CLOSE-06 | 未來前端須通過真實瀏覽器驗收測試 | **未來實作需求**，未實作 |
| A-CLOSE-07 | 取得日期與預購批次追蹤延後 | **未來需求**（延後），未實作 |

## 3. Repository 保護

`.gitignore` 新增：
- `*.env`（`.env.example` 例外）。
- `*.xls *.xlsx *.xlsm *.xlsb *.ods *.csv *.tsv`。
- `*.sql *.sql.gz *.dump *.bak *.db *.sqlite *.sqlite3 *.tar *.tar.gz *.tgz *.log`。
- 根目錄的 `backups/ imports/ exports/ data/ private/ runtime/`。
- 例外：`db/`、`migrations/`、`tests/` 下的 `.sql`，以及 `tests/fixtures/` 下的合成 `.csv`、`.xlsx`。

驗證（`git check-ignore -q --no-index`）：22 個應忽略的範例路徑全部被忽略，9 個應保留的路徑全部可追蹤。`git ls-files -ci --exclude-standard` 沒有輸出。

已追蹤的資料類檔案只有 `tests/upgrade/legacy_compose.sql` 與 `legacy_k8s.sql`（升級測試用資料）。Remote URL 與 `.git/config` 沒有內嵌憑證。

**限制**
- 忽略規則擋不住 `git add -f`。
- 本機 `core.ignorecase=true`，`.XLSX` 會被忽略；在區分大小寫的系統上不會。
- 上述目錄之外的 `.json`、`.txt` 匯出檔和照片沒有涵蓋。
- `.dockerignore` 未修改。Dockerfile 只複製指定路徑，但 `frontend/` 整個目錄會進 gateway 映像並可被下載，勿在其中放資料。
- `migrations/` 等例外目錄內的 `.sql` 不會被忽略，勿存放備份。

最可靠的作法仍是把真實清單放在專案資料夾之外。

## 4. 舊 Git 歷史

### 4.1 Refs

| Ref | Commit | 含舊歷史 |
|---|---|---|
| `refs/heads/master` | `e6a2901` | 是（18 commits） |
| `refs/heads/fix/brief-remediation` | `e6a2901` | 是（同一個 commit） |
| `refs/heads/main`、`refs/remotes/origin/main`、`origin/HEAD` | `d51ad5e` | 否 |

沒有 tag、stash 或額外 worktree。

### 4.2 會不會遺失工作

- `master` 與 `fix/brief-remediation` 完全相同。
- 與 `main` 相比，`main` 只多 `DCMS_Project_Instructions.md` 與 `docs/DCMS_PHASE_1.md`，沒有缺任何原始碼。
- 移除後會失去 18 個 commit 的逐步紀錄與訊息。

### 4.3 其他保留舊物件的地方

- reflog：`HEAD`、`master`、`fix/brief-remediation`，以及 `origin/main`、`origin/HEAD` 的舊紀錄。
- `.git/ORIG_HEAD` 指向舊 commit `a69c3e3`。
- 一個無法到達的 commit `528b039`，是本次 `main` 修訂前的版本，屬乾淨歷史。
- 本機 opencode 的 snapshot 庫中查不到舊 commit。snapshot 以檔案樹儲存，**檔案內容未檢查**。
- 專案資料夾以外的其他副本（舊資料夾、ZIP、雲端同步）**未驗證**。

### 4.4 建議清理指令（待 Frank 核准，未執行）

```powershell
git -C D:\smart-inventory branch -D master fix/brief-remediation
```

```powershell
git -C D:\smart-inventory reflog expire --expire=now --all
```

```powershell
Remove-Item D:\smart-inventory\.git\ORIG_HEAD
```

```powershell
git -C D:\smart-inventory gc --prune=now
```

清理後驗證（第一個指令應失敗，第二個應無發現）：

```powershell
git -C D:\smart-inventory cat-file -e "8e22b62^{commit}"
```

```powershell
bash scripts/secret-scan.sh --history
```

此操作**無法復原**。若要保留工程歷史，需先做 `git bundle`；bundle 同樣含密碼，必須放在專案外並加密保存。建議不保留，因為原始碼沒有差異。清理歷史不等於輪替密碼。

## 5. 憑證狀態

| 項目 | 狀態 |
|---|---|
| API 憑證 | Frank 表示已撤銷；未獨立驗證 |
| 舊資料庫密碼是否輪替 | **未確認** |
| 舊 volume 使用的密碼 | 推測為舊密碼；未驗證，也沒有嘗試登入 |
| GCP 上是否有服務仍使用舊密碼 | **無法查核** |
| 專案內 `.env` | 不存在 |

## 6. Docker 與 GCP 資源

### 6.1 Docker

| 資源 | 內容 |
|---|---|
| `smart-inventory_mysql-data` | 2025-10-15 建立，220 MB，沒有容器使用。未掛載、未讀取 |
| 匿名 volume | 38 個（34 個建於 2025-10，4 個建於 2026-10），歸屬未確認 |
| 容器 | 0 |
| 網路 | 只有預設的 `bridge`、`host`、`none` |
| 舊映像（2025-10） | `inventory-service`、`order-service`、`smart-inventory-*`、`gcr.io/<project>/*` |
| 較新映像 | `smart-inventory/*:local`、`si-test-*`（2026-10）；Phase 1A 的測試映像（2026-12-22） |

**重要：舊 volume 的誤用風險。** Compose 專案名稱固定為 `smart-inventory`。在專案根目錄依 README 執行 `docker compose up`，會掛上這個舊 volume；`docker compose down -v` 會刪除它。處置決定前請勿執行，需要啟動時一律用 `-p` 指定其他專案名稱。

### 6.2 GCP

- `gcloud` 543.0.0 有 1 個已設定的帳號，目前設定的專案為 `lucky-airship-…`（與舊映像的 registry 專案相同）。
- `gcloud projects list` 回傳 `invalid_grant`，憑證已失效。依任務限制沒有重新登入。
- GKE、Compute Engine、Cloud SQL、Artifact Registry、舊 registry 儲存、磁碟、負載平衡器、外部 IP：**全部無法查核**。
- `kubectl` 沒有任何 context。這不代表叢集不存在。

## 7. Localhost 設定變更

| 檔案 | 變更 |
|---|---|
| `scripts/init_env.py` | 產生的 `GATEWAY_BIND` 改為 `127.0.0.1` |
| `docker-compose.yml` | 未設定時的預設值改為 `127.0.0.1` |
| `.env.example` | 範本值與註解 |
| `README.md`、`docs/SECURITY.md` | 說明更新 |

既有 `.env` 的值不受影響；明確設 `GATEWAY_BIND=0.0.0.0` 仍可開放區網。服務在容器內仍監聽 `0.0.0.0`，這是容器互連所需。Kubernetes manifests 未修改。

## 8. 驗證結果

### 8.1 秘密掃描（Gitleaks v8.28.0）

| 範圍 | 指令 | Exit | 結果 |
|---|---|---|---|
| 工作檔案 | `bash scripts/secret-scan.sh` | 0 | 無發現 |
| `main` 歷史 | `gitleaks git /repo --log-opts=main --redact` | 0 | 1 commit，無發現 |
| 所有 refs | 同上，`--log-opts=--all` | 1 | 18 commits，4 筆已知舊發現 |

4 筆與基準報告相同：commit `8e22b62` 的 `POWERSHELL_TESTING_GUIDE.md:13`、`k8s/configmap.yaml:15, 21, 22`。

### 8.2 Compose 與綁定

以 `docker compose config --format json` 檢查：

| 情況 | 對外綁定 |
|---|---|
| `init_env.py` 產生的 env | `127.0.0.1` |
| env 沒有 `GATEWAY_BIND` | `127.0.0.1` |
| 明確設 `0.0.0.0` | `0.0.0.0` |
| 加上 `docker-compose.debug.yml` | 全部 `127.0.0.1` |

隔離啟動（專案 `dcms-closeout`，port 18095，使用產生的預設值）：
- `up --wait` exit 0；只有 gateway 有對外 port，MySQL 與 Redis 沒有。
- `127.0.0.1` 與 `localhost` 回 200；本機區網 IP 連線失敗（curl exit 7）。沒有從另一台裝置測試。
- `tests/smoke_test.py` exit 0，17 項通過。

### 8.3 回歸測試

| 指令 | Exit | 結果 |
|---|---|---|
| `bash scripts/test-unit.sh` | 0 | 36＋30 單元、2 前端通過；0 失敗、0 略過 |
| `bash scripts/test-compose.sh` | 0 | smoke 17 項、integration 與 fault 29 項通過 |
| `bash tests/upgrade/run_upgrade_test.sh legacy_compose 18181` | 0 | 24 項檢查通過 |
| `bash tests/upgrade/run_upgrade_test.sh legacy_k8s 18182` | 0 | 24 項檢查通過 |

- 警告：兩組單元測試各 1 個 Starlette 棄用警告。
- `test-compose.sh` 與升級腳本自己會把綁定改成 `127.0.0.1`，所以預設值由 8.2 驗證。
- 合成憑證與資料，測試後容器為 0，volume 清單與測試前相同。
- 未驗證：Kubernetes、staff 帳號畫面操作。D1 依 A-CLOSE-01 未修，前端畫面仍是空白。

## 9. 修改的檔案

- 修改：`.gitignore`、`.env.example`、`docker-compose.yml`、`scripts/init_env.py`、`README.md`、`docs/SECURITY.md`
- 新增：`docs/DCMS_SECURITY_CLOSEOUT.md`
- 未 commit、未 push。

## 10. 待 Frank 核准或處理

| # | 動作 | 性質 |
|---|---|---|
| 1 | 依 4.4 移除舊分支、reflog 與舊物件 | 破壞性，無法復原 |
| 2 | 舊 volume：備份到專案外、保留或刪除 | 刪除無法復原；備份需另行核准掛載 |
| 3 | 刪除舊映像與測試映像 | 破壞性；匿名 volume 歸屬未明，不建議直接 prune |
| 4 | 自行執行 `gcloud auth login` 後查核雲端資源，或在 Console 檢查帳單與資源 | 需要登入 |
| 5 | 確認舊資料庫密碼沒有任何地方在使用 | 確認事項 |
| 6 | commit 本次修改與兩份報告，並決定是否 push | 需核准 |

## 11. Phase 1A 收尾建議

**建議：有條件收尾，暫不完全結案。**

已完成：基準驗證、A-CLOSE-02 與 04 的設定變更、A-CLOSE-03 的盤點、其餘決策的記錄。

完全結案前仍需：
1. 舊歷史清理（執行，或明確決定保留）。
2. GCP 資源查核。
3. 舊資料庫密碼與舊 volume 的處置。
4. 本次修改 commit。

前三項不影響 Phase 1 的需求設計。在匯入真實收藏資料前必須完成第 2 與第 3 項的決定。
