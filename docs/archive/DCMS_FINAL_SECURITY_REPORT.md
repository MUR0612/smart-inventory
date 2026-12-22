# DCMS Phase 1A.2：最終安全收尾

- 日期：2026-12-22
- 起始基準：`main` @ `d51ad5e`（與 `origin/main` 一致，私有儲存庫）
- 先前報告（保留原樣）：[基準](DCMS_BASELINE_REPORT.md)、[1A.1 收尾](DCMS_SECURITY_CLOSEOUT.md)
- 設計階段：Phase 1E。Phase 1D 已核准並凍結至 ADR-064；決策登記將另行提供，本次沒有推測或實作任何 1D／1E 內容。

## 1. 摘要

- 本機舊 Git 歷史、舊 Compose MySQL volume、28 個專案映像參照已移除。
- 忽略規則與 Docker build context 已加強，並有可重跑的檢查腳本。
- 回歸測試與秘密掃描全部通過。
- **發現先前未列出的舊資源**：本機 Docker Desktop Kubernetes 的 `smart-inventory` 部署仍以停止的容器存在，含舊 MySQL 資料目錄。它不在本次授權範圍，**沒有刪除**。
- 建議：Phase 1A 技術驗收通過，安全收尾**尚未完全結案**。

## 2. 已核准決策

| 編號 | 決策 | 狀態 |
|---|---|---|
| A-FINAL-01 | 移除舊 Git 歷史，不保留 bundle | 完成（本儲存庫） |
| A-FINAL-02 | 刪除 `smart-inventory_mysql-data` | 完成 |
| A-FINAL-03 | 移除 Smart Inventory 映像 | 部分完成：2 個因被舊容器引用而保留 |
| A-FINAL-04 | GCP 狀態 | **CLOSED — Owner Verified** |
| A-FINAL-05 | 加強 repository 與 build context 保護 | 完成 |
| A-FINAL-06 | commit 並推送到 `origin/main` | 驗證通過後執行；結果見 Git 紀錄 |

## 3. Git 歷史清理

前置檢查：`master` 與 `fix/brief-remediation` 都在 `e6a2901`；沒有 tag、stash、額外 worktree 或 lock 檔；`master` 沒有任何 `main` 缺少的路徑，兩者差異只有 `main` 多出的兩份文件。

執行：`git branch -D master fix/brief-remediation`、`git reflog expire --expire=now --all`、刪除 `.git/ORIG_HEAD`、`git gc --prune=now`。沒有建立 bundle 或副本，沒有改寫 `main`，沒有 force push。

| 驗證 | 結果 |
|---|---|
| `git cat-file -e "8e22b62^{commit}"` | exit 128 |
| 同上：`b0c4bc7`、`a69c3e3`、`fc52084`、`e6a2901`、`528b039` | 全部 exit 128 |
| 本機物件庫中的 commit 數 | 1 |
| `main`、`origin/main` | 清理前後皆為 `d51ad5e` |
| reflog | 清理後為空 |

清理歷史**不會撤銷任何憑證**，也無法保證移除本儲存庫以外的副本。`docs/SECURITY.md` 仍描述舊歷史中的檔案位置，那些 commit 已不在本儲存庫。

## 4. 秘密掃描（Gitleaks v8.28.0，`--redact`）

| 範圍 | 指令 | 清理後結果 |
|---|---|---|
| 工作檔案 | `bash scripts/secret-scan.sh` | exit 0，無發現 |
| 歷史 | `bash scripts/secret-scan.sh --history` | exit 0，1 commit，無發現 |
| 所有 refs | `gitleaks git /repo --log-opts=--all --redact` | exit 0，1 commit，無發現 |

commit 與推送後會再掃描一次。

## 5. 舊 MySQL volume

刪除前：`driver=local`、建立於 `2025-10-15T00:13:54Z`、Compose project `smart-inventory`、volume `mysql-data`、220 MB、沒有容器引用。

`docker volume rm smart-inventory_mysql-data` exit 0；之後 `docker volume inspect` 回報不存在。volume 總數 39 → 38。沒有掛載、匯出或備份，沒有刪除其他 volume。

## 6. Docker 映像

### 6.1 已移除（28 個參照）

- `smart-inventory-inventory-service`、`smart-inventory-order-service`（2025-10）
- `gcr.io/<project>/inventory-service`、`order-service`（2025-10）
- `smart-inventory/` 下的 `gateway`、`inventory-service`、`order-service`、`db-migrate`（`:local`）
- `si-test-*`、`si-upgrade-legacy-compose-*`、`si-upgrade-legacy-k8s-*`、`smart-inventory-test-*`、`dcms-closeout-*`（各服務與 migrate）

歸屬依 Compose 標籤，或與舊／現行 Dockerfile 的 COPY、port、啟動指令比對。沒有使用 force 或任何 prune。刪除本機映像**不代表**遠端 registry 有任何變更。

### 6.2 保留

| 映像 | 原因 |
|---|---|
| `inventory-service:latest`（`78729392510d`） | 被停止的 Kubernetes 容器 `0ad667227018` 引用 |
| `order-service:latest`（`629a5487ebf3`） | 被停止的 Kubernetes 容器 `f85ee1ad4d9c` 引用 |
| 其餘 29 個 | Python、MySQL、Redis、Nginx 基底映像、Kubernetes 系統映像、Gitleaks、kubeconform、k3s 等 |

### 6.3 未預期的舊 Kubernetes 資源（未處理）

Docker Desktop 會在 `docker ps -a` 中隱藏 Kubernetes 容器。實際上有 47 個已停止容器，其中 `smart-inventory` namespace 有 10 個（含 5 個 pause 容器），於 2026-10-26 停止：

- `inventory-service`、`order-service`、`mysql`、`redis`。
- `mysql` 容器仍掛著 `/var/lib/mysql`（`emptyDir`）與 init ConfigMap 目錄，**可能含舊資料與舊密碼**。沒有讀取內容。
- 本機叢集的 etcd 資料可能仍保存該 namespace 的 ConfigMap／Secret；未查核。
- Redis 使用匿名 volume，有 2 個匿名 volume 顯示使用中。

**更正**：1A 與 1A.1 報告中的「容器 0」只反映 `docker ps -a` 的輸出，是不完整的。

## 7. Repository 保護

`.gitignore`
- 副檔名以字元類別比對，不分大小寫：Excel、ODS、CSV、TSV、SQL、dump、備份、資料庫檔、壓縮檔、log、金鑰、env、credentials。
- 任何層級的 `backups/ imports/ exports/ data/ private/ private-data/ runtime/`。
- 例外只有：`db/migrations/NNN_*.sql`、兩個升級 fixture、`tests/fixtures/synthetic_*.{csv,xlsx,sql}`、`.env.example`。

驗證：38 個應忽略路徑（含大小寫混合）與 10 個應保留路徑全部符合；沒有已追蹤檔案符合忽略規則。

## 8. Docker build context

`.dockerignore` 改為允許清單：先排除全部，只放行四個 Dockerfile 實際 `COPY` 的檔案。`frontend/` 逐一列出三個檔案，因此放入該目錄的其他檔案不會進入 gateway 映像。新增映像需要的檔案時必須同步更新清單。

`bash scripts/check-repo-protection.sh`（exit 0）：放入 8 個合成 canary 檔案後建置探針映像；context 有 39 個檔案，全部是已追蹤檔案，沒有 canary，沒有缺少必要檔案。腳本結束時移除 canary 與探針映像。

## 9. Localhost 設定

| 情況 | 對外綁定 |
|---|---|
| `init_env.py` 產生的 env | `127.0.0.1` |
| 未設 `GATEWAY_BIND` | `127.0.0.1` |
| 明確設 `0.0.0.0` | `0.0.0.0` |
| 加上 debug compose 檔 | `127.0.0.1` |

隔離啟動（`dcms-final`，port 18096，使用未設定值的預設）：只有 gateway 對外；`127.0.0.1` 與 `localhost` 回 200；本機區網 IP 連線失敗（curl exit 7）；smoke 17 項通過。沒有從另一台裝置測試。

## 10. 回歸測試

| 指令 | Exit | 結果 |
|---|---|---|
| `bash scripts/test-unit.sh` | 0 | 36＋30 單元、2 前端通過，0 失敗、0 略過 |
| `bash scripts/test-compose.sh` | 0 | smoke 17 項、integration 與 fault 29 項通過 |
| `bash tests/upgrade/run_upgrade_test.sh legacy_compose 18181` | 0 | 24 項通過 |
| `bash tests/upgrade/run_upgrade_test.sh legacy_k8s 18182` | 0 | 24 項通過，未部署 Kubernetes |
| `docker compose ... config --format json`（4 種情況） | 0 | 見第 9 節 |

- 警告：2 個 `StarletteDeprecationWarning`（兩組單元測試各一）。
- 專案名稱 `smart-inventory-test`、`si-upgrade-*` 由既有腳本固定，加上 `dcms-final`；都與舊預設專案分開。合成憑證與資料。
- 測試前後：volume 38／38、映像 31／31、網路 3／3、容器總數 47／47，清單無差異。測試新建的 16 個映像已移除。build cache 未清除。
- D1、D2 為已接受的舊前端缺陷，未修。

## 11. GCP 與舊憑證狀態

**A-FINAL-04：CLOSED — Owner Verified**

| 項目 | 內容 |
|---|---|
| 確認日期 | 2026-12-22 |
| 確認來源 | 專案負責人 Frank |
| 舊 GCP 資源 | 已刪除 |
| 舊 GCP 資料 | 已刪除 |
| 額外的 GCP 認證或清查 | 不需要 |

以上是負責人的確認，本次沒有獨立查核，也**不代表帳單結清或憑證撤銷已經驗證**。

| 憑證 | 狀態 |
|---|---|
| API 憑證 | Frank 表示已撤銷；未獨立驗證 |
| 舊資料庫密碼 | 輪替**未確認**。刪除本機 volume 不代表密碼在各處都失效；本機 Kubernetes 殘留可能仍保存 |

## 12. 剩餘限制與風險

- 舊本機 Kubernetes 資源（6.3）尚未處理。
- `git add -f` 可以繞過忽略規則；`.dockerignore` 無法阻止已寫在允許清單檔案內的私有內容。
- `.json`、`.txt`、照片等放在受忽略目錄之外時不會被擋。`data/`、`exports/` 等名稱的未來原始碼目錄也會被忽略，需要時調整規則。
- 專案外的舊資料夾、ZIP、雲端同步與其他工具快取沒有查核。
- 38 個 volume 中的匿名 volume 歸屬未逐一確認。
- 前端畫面仍是空白（D1），沒有 CI。

## 13. 修改的檔案

- 修改：`.gitignore`、`.dockerignore`、`.env.example`、`docker-compose.yml`、`scripts/init_env.py`、`README.md`、`docs/SECURITY.md`
- 新增：`scripts/check-repo-protection.sh`、`docs/DCMS_BASELINE_REPORT.md`、`docs/DCMS_SECURITY_CLOSEOUT.md`、`docs/DCMS_FINAL_SECURITY_REPORT.md`

## 14. Phase 1A 驗收建議

**建議：技術工作驗收通過，可進行後續規格整合；安全收尾保留 2 個開放項目。**

1. 舊本機 Kubernetes 資源與 2 個保留映像的處置（需 Frank 核准）。可在 Docker Desktop 重設 Kubernetes 叢集（會清除整個本機叢集），或啟用後只刪除 `smart-inventory` namespace。
2. 確認舊資料庫密碼沒有在任何地方繼續使用。

---

# 附錄：Final Closeout Addendum（2026-12-22）

本附錄是 Phase 1A.2 的補充。以上第 1 至 14 節保留原樣；有差異時以本附錄為準。執行前 `main` 與 `origin/main` 都是 `58b3d80`，工作目錄乾淨。

**結果：A-FINAL-07 受阻（本機 Kubernetes API 未啟用），沒有刪除任何 Kubernetes、Docker 映像或 volume 資源。建議 Phase 1A 有條件結案。**

## A1. 核准紀錄

核准人：Frank（專案負責人），2026-12-22。

| 編號 | 內容 | 狀態 |
|---|---|---|
| A-FINAL-07 | 只刪除本機 Docker Desktop 的 `smart-inventory` namespace | **受阻，未執行** |
| A-FINAL-08 | 確認舊資料庫密碼沒有在其他系統重複使用 | **CLOSED — Owner Verified** |
| A-FINAL-09 | 移除剩餘確認的專案資源、更新報告、commit、push、驗證 | 部分完成：剩餘資源仍被引用而保留 |

## A2. 叢集身分驗證

| 檢查 | 結果 |
|---|---|
| Docker context | `desktop-linux`（本機 named pipe），Server 28.5.1 |
| Docker Desktop 設定 | `KubernetesEnabled=False` |
| `kubectl config get-contexts` | 沒有任何 context；`KUBECONFIG` 未設定 |
| 本機 6443 port | 沒有監聽 |

沒有可驗證的叢集 API，因此依授權第 4.1 節停止 Task 1。沒有啟用 Kubernetes，沒有啟動舊工作負載，沒有發出任何刪除指令，沒有操作 GCP、GKE 或其他遠端叢集。

## A3. Namespace 清查

無法透過 API 清查，因此 Deployment、Service、ConfigMap、Secret、PVC、PV、NetworkPolicy 與叢集層級資源**都未清查**，也沒有保存基準可供刪除後比對。以下只來自容器中繼資料：

| 容器 | 映像 | 掛載 |
|---|---|---|
| `inventory-service`（`0ad667227018`） | `78729392510d` | 無資料掛載 |
| `order-service`（`f85ee1ad4d9c`） | `629a5487ebf3` | 無資料掛載 |
| `mysql`（`7bf5cee0bfa6`） | `4a8843ef1c30`（`mysql:8.0`） | init 目錄、`/var/lib/mysql`（主機路徑掛載） |
| `redis`（`b3aa49c14fa2`） | `3b73847e7287`（`redis:7-alpine`） | volume `797f1f87…` → `/data` |
| `redis`（`320255dc02eb`，較舊的一次啟動） | 同上 | volume `75a602ca…` → `/data` |

另有 5 個 pause 容器。沒有讀取資料內容、環境變數或設定內容。

## A4. 保留的其他 Kubernetes 資源

47 個停止的容器全部保留（含 `smart-inventory` 的 10 個與 `kube-system` 的 37 個），前後數量相同。

## A5. Docker 映像

本次沒有移除。

| 映像 | 歸屬 | 保留原因 |
|---|---|---|
| `inventory-service:latest`（`78729392510d`） | Smart Inventory | 仍被 `0ad667227018` 引用 |
| `order-service:latest`（`629a5487ebf3`） | Smart Inventory | 仍被 `f85ee1ad4d9c` 引用 |

`mysql:8.0`、`redis:7-alpine` 是一般基底映像，不列為刪除目標。

## A6. 匿名 volume

本次沒有移除。

| Volume | 歸屬 | 保留原因 |
|---|---|---|
| `797f1f878442…`（建於 2025-10-28） | Smart Inventory Redis，只被 `b3aa49c14fa2` 引用 | 容器仍存在 |
| `75a602ca3713…`（建於 2025-10-27） | Smart Inventory Redis，只被 `320255dc02eb` 引用 | 容器仍存在 |

其他匿名 volume 沒有容器引用（含隱藏容器），歸屬未確認，全部保留。`docker ps --filter volume=…` 看不到 Kubernetes 容器的引用，判斷引用須用 `docker inspect`。

## A7. 憑證與 GCP 狀態

| 項目 | 狀態 | 依據 |
|---|---|---|
| 舊資料庫密碼 | **CLOSED — Owner Verified**：未在其他系統重複使用 | Frank，2026-12-22 |
| A-FINAL-04 GCP 資源與資料 | **CLOSED — Owner Verified**：已刪除 | Frank，2026-12-22 |
| API 憑證 | Frank 表示已撤銷 | 未獨立驗證 |

本次沒有獨立驗證 GCP 帳單結清或憑證撤銷，也不主張舊憑證的所有副本已實體抹除。新的 DCMS 環境必須使用新產生的憑證，不得沿用舊 Smart Inventory 密碼。

## A8. 最終安全驗證

| 檢查 | Exit | 結果 |
|---|---|---|
| `bash scripts/secret-scan.sh` | 0 | 無發現 |
| `bash scripts/secret-scan.sh --history` | 0 | 2 commits，無發現 |
| `gitleaks git /repo --log-opts=--all --redact` | 0 | 2 commits，無發現 |
| `bash scripts/check-repo-protection.sh` | 0 | 38 個應忽略、10 個可追蹤；build context 39 檔；canary 未進入映像 |
| `git cat-file -e`（6 個舊 commit） | 128 | 全部無法讀取 |
| `docker volume inspect smart-inventory_mysql-data` | 1 | 不存在 |

Refs 只有 `main`、`origin/main`、`origin/HEAD`。驗證前後 volume、映像、網路清單與容器總數（47）相同。

**沒有重跑**：單元、整合、升級與 smoke 測試。本次只修改本文件，沒有改應用程式、Compose、Dockerfile 或 build context 規則，沿用第 10 節的結果。

## A9. 剩餘限制與風險

- 舊 Kubernetes 部署仍在本機，含舊 MySQL 資料目錄與可能的 etcd 紀錄。
- 若日後啟用 Docker Desktop Kubernetes（kubeadm 模式）並沿用舊叢集狀態，舊工作負載預期會重新啟動。啟用前應先知道這一點。
- 密碼未重複使用，降低了舊資料外洩時影響其他系統的風險；舊資料本身是否敏感，未查核。
- 即使刪除 namespace，也不能證明 etcd 紀錄、snapshot 或磁碟區塊已實體抹除。
- 第 12 節其他限制仍適用。

## A10. Phase 1A 驗收建議

**建議：有條件結案。** 技術基準、儲存庫保護、歷史清理、憑證與 GCP 狀態均已處理。

唯一阻礙是本機舊 Kubernetes 部署（含 2 個映像、2 個匿名 volume）。解除方式：Frank 核准暫時啟用 Docker Desktop Kubernetes，確認本機叢集身分後立即刪除 `smart-inventory` namespace，再移除映像與 volume。啟用期間舊服務可能短暫啟動。

此殘留只在本機且目前沒有執行，不影響後續需求與規格工作。

## A11. 後續執行：啟用 Kubernetes 與清理完成（2026-12-22）

A1 至 A10 記錄啟用前的狀態，保留原樣；有差異時以本節為準。Frank 在對話中核准暫時啟用本機 Kubernetes 並刪除舊部署。

### 重要偏差：舊叢集被整個重置

啟用後 Docker Desktop **建立了全新叢集**，沒有沿用舊叢集。這超出授權範圍（只核准刪除 `smart-inventory` namespace，原任務禁止叢集重置），事前沒有預期到；A9 對「舊工作負載會重新啟動」的推測是錯的。

- 舊叢集的 47 個停止容器全部消失，包含 `kube-system` 的元件與 `metrics-server`。
- 舊叢集中不以容器呈現的物件（其他 namespace、ConfigMap、Secret 等）事前無法清查，也一併不在新叢集中；無法確認是否曾有其他專案的內容。
- 舊服務沒有重新啟動的跡象。沒有發出任何 `kubectl delete` 指令。

### 叢集身分與清理結果

| 檢查 | 結果 |
|---|---|
| Context 與 API | `docker-desktop`，`https://kubernetes.docker.internal:6443` 解析到 `127.0.0.1`，由 `com.docker.backend` 監聽 |
| 節點 | 單一節點 `docker-desktop`，v1.34.1 |
| `smart-inventory` namespace | NotFound |
| 舊 MySQL pod 目錄（只檢查是否存在） | 不存在 |
| 專案相關叢集層級資源 | 無 |
| `inventory-service:latest`、`order-service:latest` | 確認無引用後 `docker image rm`，未使用 force |
| 匿名 volume `797f1f87…`、`75a602ca…` | 確認無引用後逐一 `docker volume rm` |
| 清理後 | volume 36、映像 30、專案映像 0、專案容器 0 |

清理後 Kubernetes 已改回停用（原始設定），6443 沒有監聽。新叢集留下 18 個停止的系統容器。

### 停用時的 Docker Desktop 啟動故障

重啟後 Docker Desktop 兩次啟動失敗，原因是過期且無法刪除的 socket 檔。把 `%LOCALAPPDATA%\Docker\run` 與 `%LOCALAPPDATA%\docker-secrets-engine` 改名後恢復正常，沒有刪除檔案，映像、volume 與網路不受影響。改名後的舊資料夾（`run.stale-20261222`、`run.stale2-20261222`、`docker-secrets-engine.stale-20261222`）仍保留。

### 狀態更新與建議

| 編號 | 最終狀態 |
|---|---|
| A-FINAL-03 | 完成 |
| A-FINAL-07 | 完成（結果達成，但方式是叢集重置，不是只刪 namespace） |
| A-FINAL-09 | 完成 |

`bash scripts/check-repo-protection.sh` 重跑 exit 0。沒有修改應用程式，回歸測試未重跑。

**建議：Phase 1A 完全結案。** 剩餘限制：舊 etcd 紀錄與磁碟區塊是否實體抹除無法證明；GCP、API 憑證與舊密碼狀態來自負責人確認；本儲存庫以外的副本未查核。
