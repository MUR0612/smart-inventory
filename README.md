# DCMS — Diecast Collection Management System

A local web application for a private diecast model collection. In development: the specification is frozen
([progress and open risks](docs/PROGRESS.md)). The backend (Phase 2) is accepted and closed; the seven workspaces of the frontend are implemented (Phase 3 Batch 04) and accepted. Use synthetic data only; the Chinese operating guide is [below](#使用與維護繁體中文).

```bash
python scripts/init_env.py                    # creates .env with random secrets, never overwrites one
docker compose build app
docker compose stop app                       # before an upgrade: a schema change waits for open transactions
docker compose run --rm migrate               # creates or upgrades the database; repeat after every update
docker compose up -d --wait                   # then open http://127.0.0.1:8080/
python scripts/run_tests.py                   # all tests, in a disposable stack with its own MySQL
python scripts/run_frontend_tests.py          # the page in Chrome and Edge, against a disposable stack
bash scripts/check-repo-protection.sh         # ignore rules and build context
bash scripts/secret-scan.sh                   # Gitleaks
python scripts/verify_batch.py                # all of the above plus audit, bound to a tree fingerprint
python scripts/benchmark.py                   # response times with 10,000 synthetic items; run it on its own
```

Daily use: `docker compose stop` ends it and `docker compose up -d --wait` starts it again; the collection stays in the
database volume. If something is wrong:

| What you see | What to do |
|---|---|
| The API answers 503 | `docker compose ps`; if `db` is healthy, the migration is missing: `docker compose run --rm migrate` |
| `app` stops at once with exit code 78 | A setting is missing or still a placeholder: `docker compose logs app` names it |
| The port is taken | Change `DCMS_HOST_PORT` in `.env`, then `docker compose up -d --wait` |
| Writes answer 503, reads work | A restore closed the database: `python scripts/dcms_backup.py status`, then `resume` or `switch` |
| A write answers 403 | The `Origin` header does not match the address, see below |

Until the migration has run, the API answers 503. If a migration fails, it says how to continue; MySQL cannot roll back
schema changes, so take a backup before an upgrade once there is real data.

Two containers run: `app` (FastAPI, published on 127.0.0.1 only) and `db` (MySQL 8.4, not published).

- **There is no login.** Host and Origin checks keep other web sites out, but any program on this computer can use
  the API. A command-line client must send a matching origin with every write, for example
  `curl -X POST -H "Origin: http://127.0.0.1:8080" -H "Content-Type: application/json" …`
- **The database connection is encrypted but the server is not authenticated** (self-signed certificate, not
  verified). It is protected by the internal Compose network, not against an active man in the middle.
- Changing a password in `.env` does not change it in an existing database volume.
- A new migration is `db/migrations/NNN_name.sql` plus two edits: its own `!db/migrations/NNN_name.sql` line in
  `.dockerignore` and `EXPECTED_SCHEMA_VERSION` in `backend/app/db/schema_version.py`. No other SQL file reaches the
  image; `check-repo-protection.sh` and the unit tests refuse a missing line.

### Working on the frontend

Needs Node.js 24. The application must run as above; the development server passes `/api` on to it.

```bash
cd frontend
npm ci --ignore-scripts
npm run dev                                   # http://127.0.0.1:5173/ (use this address, not localhost)
npm run lint && npm run typecheck && npm test
npm run build                                 # as in the image; the result is in frontend/dist
npm run api:generate                          # after a change of tests/backend/openapi.json
```

If `DCMS_HOST_PORT` is not 8080, set `DCMS_BACKEND_PORT` to the same number before `npm run dev`. `http://127.0.0.1:5173/dev/states` shows the
shared states with simulated results; it exists only on the development server. After a change, `docker compose build app` and `docker compose up -d --wait` bring it into the application.

### Backup and restore

Use synthetic data only. Real data needs Frank's separate authorization and the fixes listed in
[PROGRESS.md](docs/PROGRESS.md) under "Phase 2 — closed".

```bash
python scripts/dcms_backup.py backup --output ../dcms-backups      # a folder outside this project
python scripts/dcms_backup.py restore --input ../dcms-backups/<package>.zip --output ../dcms-backups
python scripts/dcms_backup.py switch <volume> --confirm            # only now does the application use it
```

On Linux use `python3`. A restore loads into a new database volume, keeps the current one, and leaves the application
stopped until `switch` or `resume`. After a `switch`, reload every open DCMS page before you change anything. A package is **not encrypted**: keep it as safe as the collection, and restore only
your own. Never run `docker compose down -v` on an installation with data. All commands and the procedure:
[docs/contracts/BATCH3_CONTRACT.md](docs/contracts/BATCH3_CONTRACT.md) §5.

**Upgrade from a version without cover images (schema 2).** Make a backup first; it also contains the cover images from now on.

```bash
docker compose stop app                                            # the old version must not run on the new schema
docker compose build
python scripts/dcms_backup.py backup --output ../dcms-backups
docker compose run --rm migrate
docker compose up -d --wait
```

An older package is restored as usual and brought to the new schema on the way. An older volume, kept by an earlier
`switch`, needs one more step: `switch` to it reports that the application does not start. Then run
`docker compose run --rm migrate` and `python scripts/dcms_backup.py resume`.

A backup needs free space for the uncompressed dump and the package, a restore about three times the dump. The dump may
have up to 12 GiB. Everything is unpacked in a folder `dcms-work-…` inside `--output`.
If the program is killed, that folder stays until the next command, such as `resume`, removes it.

## 使用與維護（繁體中文）

目前仍是開發版本：**只放合成資料**。真實收藏資料、照片與價格要等 Owner 另行授權。

### 系統需求

- Windows 上的 Docker Desktop（Linux containers）與 Python 3.14（本機驗證版本）。日常使用不需要 Node.js；跑前端開發與測試才需要 Node.js 24、Chrome、Edge。
- 瀏覽器：Chrome（主要）或 Edge（核心流程）。Firefox、Safari 未驗證。

### 初次安裝（需要網路，下載映像與套件）

在專案資料夾執行：

```bash
python scripts/init_env.py              # 建立 .env（隨機密碼，不會覆蓋既有檔案）
docker compose build app
docker compose run --rm migrate         # 建立資料庫結構
docker compose up -d --wait             # 指令結束代表服務已就緒
```

瀏覽器開 <http://127.0.0.1:8080/>（用這個位址，不要用 `localhost` 以外的主機名或區網位址）。要換連接埠，改 `.env` 的 `DCMS_HOST_PORT` 後再執行一次 `up`。安裝完成後不需要對外網路。

### 日常啟動與關閉

```bash
docker compose up -d --wait   # 啟動（先啟動 Docker Desktop）
docker compose ps             # app 與 db 都是 healthy 代表正常；「系統設定」頁也會顯示狀態
docker compose stop           # 關閉；資料留在資料庫 volume
```

**不要執行 `docker compose down -v`、`docker volume rm` 或 `docker volume prune`，那會刪除收藏。**

### 七個工作區

| 工作區 | 做什麼 |
|---|---|
| 收藏總覽 | 持有、預購、願望的數量與分布 |
| 我的收藏 | 搜尋、篩選、排序、表格／車庫檢視、新增品項；點一列開側邊預覽 |
| 預購管理 | 到貨（可分批）、取消預購 |
| 願望清單 | 購買並加入收藏（可選擇是否保留願望）、建立預購 |
| 基礎資料 | 真車品牌、模型製造商、標籤的新增、修改、刪除（使用中不可刪） |
| 匯入與匯出 | Excel／CSV 匯入、匯出 XLSX／CSV／JSON |
| 系統設定 | 主題、語言、密度與系統狀態 |

- 改裝品牌不是另一份清單：它是品項的「改裝品牌」欄位。
- 品項詳情頁先顯示持有、預購、願望三個數字；主要動作是「編輯」與「購買並加入收藏」，其他（建立預購、修正數量、願望、合併、改裝轉移、刪除）在「更多」。沒有內容的欄位按「顯示 N 個空欄位」展開。
- 完全相同的品項不能重複新增；相似的品項要先比較、確認。重複的兩筆用「合併品項」，先預覽再確認。
- **匯入**：選檔 → 欄位對應 → 名稱對照 → 預覽核對（可略過單列）→ 提交。範本在匯入頁下載。有錯誤的列不會寫入；提交前資料被改過會要求重新預覽。提交後若看不到結果，不要重新匯入，照畫面先核對。
- **匯出**：可匯出全部，或套用目前列表的篩選條件。
- **封面照片**：每個品項一張，JPEG／PNG／WebP，在詳情頁新增、更換、移除。
- 畫面顯示「結果未知」時，先重新讀取確認，再決定是否重做。

### 備份、還原與注意事項

指令見下方 [Backup and restore](#backup-and-restore)。重點：

- 備份**沒有加密**，放在專案資料夾外，視同收藏本身保管；只還原自己做的備份。
- `restore` 會載入到新的 volume，**看過結果、執行 `switch --confirm` 之後**才會使用。
- 還原或 `switch` 之後，**先重新載入所有開著的 DCMS 分頁**，再做任何修改。
- 舊的 volume 會保留並占用磁碟。確認新資料正確、也另有備份之後，才執行 `python scripts/dcms_backup.py status` 列出本安裝的 volume；只移除不是 `settings:` 那一行指到、而且你確定不再需要的那一個，逐一 `docker volume rm <名稱>`。

### 常見問題

上方 *Daily use* 表格列出 503、結束代碼 78、連接埠被占用、寫入 403 的處理方式。另外：Docker Desktop 沒啟動時所有指令都會失敗，先啟動它。

### 已知限制

- 沒有登入：同一台電腦上的任何程式都能使用 API。
- 備份未加密；備份與還原需要額外磁碟空間（dump 上限 12 GiB）。
- 資料庫連線有加密但未驗證伺服器憑證。
- 未驗證：Firefox、WebKit、螢幕閱讀器、手機。品牌標誌與字型使用文字代替與系統字型。
- 映像檔仍有已知弱點，見 [PROGRESS.md](docs/PROGRESS.md)；目前只適合本機使用，不可對外開放。

[Current API contract](docs/API_SPEC.md) · [Data exchange and recovery specification](docs/DATA_EXCHANGE.md).
Test evidence: [docs/TEST_EVIDENCE.md](docs/TEST_EVIDENCE.md).

[Archived Smart Inventory project guide](docs/archive/SMART_INVENTORY_README.md).
