# Batch 1 critical verification scope and ADR traceability

Written 2026-12-22 by the implementer for DCMS-B1-GOVERNANCE-CLOSEOUT-01 under [GOVERNANCE.md](../GOVERNANCE.md) §3 and §4.
It has had no independent review. Statuses are copied from [TEST_EVIDENCE.md](../TEST_EVIDENCE.md); test results come from the
runs `verify-376b8cf1` (implementer) and `19d7b5c3` (DCMS-B1-IR-02), 417 isolated and 158 shared tests, no failure.

## 1. Critical behavior and branches (G-3)

Uncovered lines and branches are from the coverage report of run `19d7b5c3`.

| Area | Cases | Tests | Not verified |
|---|---|---|---|
| Migration failure and recovery | PASS: DB-004, DB-005, DB-006, DB-007, DB-008, ARC-014 | `test_migrations.py`: interrupted, unexpected registry, foreign database, busy lock, simultaneous runs | `db/migrations.py:117`: connection invalidated during a run (lock release skipped) is not exercised. Restore after a failed migration belongs to the backup batch. F-3 lock wait is deferred |
| Transaction integrity | PASS: CON-008, CON-012, CON-020, DB-012, DB-013, DB-014, DB-015 | `test_items.py`, `test_database_access.py`, `test_uow_failures.py` | `db/uow.py:89`: database error that has no translation is re-raised, untested. Merge, arrival and import rollback: later batches |
| Concurrency and locking | PASS: CON-001, CON-004, CON-005, CON-014, CON-017, CON-018; PARTIAL: CON-006, CON-007 | `test_concurrency.py` (forced interleavings, 10-round races, random load); lock-order guard in `test_domain_rules.py` | `db/errors.py:36-37` and `services/catalog.py:93`: a reference that appears between the usage check and the delete (foreign key answer to 'in use') has no test through the service; the database constraint itself is tested. Random load does not prove absence of deadlock |
| Identity and duplicates | PASS: ID-001, ID-002, ID-003, ID-004, ID-005, ID-006, ID-007, ID-008, ID-009, ID-010, ID-011, ID-012, ID-013, ID-014, ID-015, ID-016, ID-017, ID-018, ID-019, ID-020, ID-021, ID-023, ID-024, DB-016 | `test_identity.py` golden vectors, `test_items.py`, `test_concurrency.py` | ID-022, recomputation across databases: NOT RUN (exchange batch) |
| Revision conflict | PASS: CON-001, API-004, API-011; PARTIAL: CRUD-012 | `test_items.py`, `test_catalog.py` tag deletion, `test_concurrency.py` | Preview-to-commit version checks (CON-013): later batch |
| Database privileges | PASS: DB-023; PARTIAL: SEC-023 | `test_database_access.py`: application account is DML only, root not reachable over the network | SEC-023 is partial: restore account does not exist yet |
| Security boundary and data exclusion | PASS: SEC-001, SEC-002, SEC-003, SEC-004, SEC-006, SEC-007, SEC-008, SEC-009, SEC-010, SEC-011, SEC-024; PARTIAL: SEC-005, SEC-012, SEC-015, SEC-016, SEC-020 | `test_request_policy.py`, `test_http.py`, `check-repo-protection.sh`, `secret-scan.sh` | SEC-005 partial. Container images and OS packages not audited (ARC-015). `boundary.py:56`: exception after the response started is not exercised. Browser checks of headers: later |
| Error handling and unknown commit outcome | PASS: CON-018, CON-019, API-014 | `test_uow_failures.py`, `test_database_access.py`, `test_errors_and_logging.py` | `db/errors.py:38`: other integrity error passed on, and `error_handlers.py:30`: non-4xx framework status, both untested |

Other uncovered code is process start-up and shutdown (`__main__.py`, `healthcheck.py`, lifespan and `create_app` in `main.py`,
`migrate.py` entry point), non-HTTP pass-through in the middleware and the success return of `/health`. The host checks run
start-up, health and shutdown in the real container without coverage measurement.

## 2. ADR traceability (G-4)

All 143 ADRs: T1 46, T2 11, T3 71, T4 15. A link says which cases exercise the decision in Batch 1;
it does not say the whole decision is finished. The 'still open' column says what is left.

### T1: safety, integrity, core function, major architecture

| ADR | Decision | Cases by status | Still open |
|---|---|---|---|
| ADR-001 | 移除商業訂單模組，重新設計預購功能 | PASS: ARC-003, API-015 | preorder redesign operations: M2.05 or later |
| ADR-002 | 採用單一 FastAPI Modular Monolith | PASS: ARC-001, SUP-M201-013; PARTIAL: ARC-007 |  |
| ADR-003 | 沿用 MySQL 8.4 與 Docker Compose | PASS: ARC-001, ARC-012, DB-001 |  |
| ADR-004 | Redis、Nginx、Kubernetes 移出主要執行架構 | PASS: ARC-003 |  |
| ADR-005 | MVP 不提供登入及角色管理，限制本機存取 | PASS: SEC-007, SEC-008, SEC-009, API-015 |  |
| ADR-006 | 國家、真車品牌、模型製造商獨立資料表 | PASS: DB-001, DB-009, DB-010, DB-011, CAT-001, CAT-002, CAT-003, CAT-004 |  |
| ADR-007 | 模型品項與收藏狀態分離 | PASS: DB-001, DB-013, CRUD-001 |  |
| ADR-008 | 採用標準化唯一性識別與重複警告 | PASS: ID-023, ID-024, DB-016 |  |
| ADR-011 | 品牌來源國與車型市場分離 | PASS: CRUD-009, CAT-002 |  |
| ADR-012 | 改裝品牌獨立選填欄位 | PASS: CRUD-009 |  |
| ADR-013 | 模型自行改裝狀態獨立記錄 | PASS: ID-019, CRUD-010 | customization operation |
| ADR-015 | 比例使用整數分母，允許未知比例 | PASS: DB-018, CRUD-004 |  |
| ADR-017 | 獨立賽車車號欄位 | PASS: ID-010, ID-011, CRUD-007 |  |
| ADR-019 | 以品項數量管理收藏，不追蹤個別實體序號 | PASS: DB-017, CRUD-015 |  |
| ADR-020 | 採用資料完整性與索引設計原則 | PASS: DB-009, DB-010, DB-011, DB-012, DB-013, DB-014, DB-015, DB-016, DB-017, DB-018, DB-019, DB-020, DB-021, DB-022, DB-023, DB-024 |  |
| ADR-021 | 真車版本與模型產品版本分離 | PASS: ID-016, ID-017, CRUD-008 |  |
| ADR-023 | 確認標籤資料表及多對多關聯設計 | PASS: DB-014, DB-015 |  |
| ADR-025 | 確認七張業務表與一張系統遷移表 | PASS: DB-001 |  |
| ADR-027 | 收藏、預購與願望狀態獨立管理 | PASS: CRUD-001, ID-020 | preorder and wishlist operations |
| ADR-028 | 三層重複品項比對機制 | PASS: ID-023, API-009, API-010 |  |
| ADR-029 | 標準化 Identity Key 與 SHA-256 唯一性約束 | PASS: ID-001, ID-021, ID-024, DB-016 |  |
| ADR-033 | 零數量品項保留，手動刪除需確認 | PARTIAL: CRUD-011, CRUD-012; PASS: CRUD-013 | visible zero rows in the UI |
| ADR-034 | 納入並行操作及交易回滾測試 | PASS: CON-004, CON-008, CON-012, CON-018 | preorder, merge and import scenarios |
| ADR-036 | 採用分層 Modular Monolith 後端設計 | PARTIAL: ARC-007 |  |
| ADR-037 | 採用版本化 REST API 與明確操作端點 | PASS: API-001, API-002 | operation endpoints of later batches |
| ADR-041 | 採用版本檢查與並行操作防護 | PASS: CON-001, API-004, API-011, CRUD-003 |  |
| ADR-044 | MVP 採版本檢查與原子交易，完整 Idempotency Key 延後評估 | PASS: CON-001, CON-019 |  |
| ADR-053 | 採用新的 DCMS 資料庫初始化策略 | PASS: DB-001, DB-002, DB-005 |  |
| ADR-074 | 正式前端由 FastAPI 提供本機靜態資源 | PARTIAL: ARC-002; PASS: SUP-M201-023 | compiled frontend does not exist yet |
| ADR-106 | 設計及測試使用合成資料與合法視覺資產 | PARTIAL: SEC-005 | repository and static paths outside the Git delivery set |
| ADR-110 | Identity Key 使用穩定分類 ID | PASS: ID-013, ID-014, ID-015 |  |
| ADR-111 | 採用獨立 revision 欄位進行並行版本檢查 | PASS: CON-001, API-004 |  |
| ADR-113 | 正式資料庫只初始化系統必要資料 | PASS: DB-002, CAT-012 |  |
| ADR-116 | 確認 MySQL Schema 型別及資料完整性約束 | PASS: DB-017, DB-018, DB-019, DB-020, DB-021, DB-022 |  |
| ADR-117 | 採用固定順序 JSON Array 作為 Identity Key 序列化格式 | PASS: ID-001, ID-021 |  |
| ADR-118 | BIGINT ID 與 revision 採 API 字串表示 | PASS: API-003, API-005 |  |
| ADR-130 | 核心資料完整性測試必須使用真實 MySQL | PASS: DB-004, DB-014 (run `19d7b5c3` on real MySQL 8.4) |  |
| ADR-119 | 確認版本化 REST API 及統一錯誤契約 | PASS: API-001, API-008 |  |
| ADR-120 | 採 Row-level Locking 與固定鎖定順序 | PASS: CON-005, CON-014; PARTIAL: CON-006 | merge and customization lock paths |
| ADR-124 | 採雙服務 Docker Compose 執行架構 | PASS: ARC-001, ARC-003 |  |
| ADR-125 | 採獨立資料庫權限與本機安全防護 | PASS: DB-023, SEC-008, SEC-009, SEC-010, SUP-M201-019 | restore privileges |
| ADR-126 | 採版本化 Migration 與失敗停止策略 | PASS: DB-004, DB-005, DB-006, DB-007, DB-008, ARC-014 |  |
| ADR-129 | 建立 Identity Golden Test Vectors | PASS: ID-001, ID-021 |  |
| ADR-131 | 採受控並行測試與故障注入 | PASS: CON-014, CON-017, CON-018, CON-019, CON-020 | faults in later operations |
| ADR-136 | 建立 Repository、Runtime 及 Data Exchange 安全測試 | PASS: SEC-001, SEC-002, SEC-003, SEC-004, SEC-009, SEC-010, SEC-011; PARTIAL: SEC-005 | data exchange tests; SEC-005 is partial |
| ADR-137 | 採隔離測試環境與資源歸屬檢查 | PASS: ARC-012, SEC-024 |  |

### T2: other engineering decisions

| ADR | Decision | Verified at | Note |
|---|---|---|---|
| ADR-014 | 模型品牌與產品系列分離 | CRUD suite (items) | separate series and maker fields |
| ADR-016 | 真車年份與模型發售年份分離 | CRUD suite | two year fields |
| ADR-018 | MVP 支援自訂收藏標籤 | CAT suite, tag links |  |
| ADR-022 | 新增車輛用途分類 | items module and schema | filtering comes with QRY |
| ADR-042 | 統一 API 錯誤格式與業務錯誤代碼 | API suite, errors module tests |  |
| ADR-043 | 使用真實 MySQL 環境驗證資料庫行為 | DB suite on real MySQL |  |
| ADR-109 | 品牌來源國採歷史發源國定義 | catalog module (CAT-002) | definition of origin, not a runtime rule |
| ADR-121 | 採分層 Backend 與 Feature-oriented Frontend 目錄 | architecture tests (ARC) | frontend layout later |
| ADR-123 | 核准正式開發與測試工具組合 | lockfiles, dependency audit | tool list amended by GOV-02 |
| ADR-139 | 採分模組 Code Coverage 門檻 | coverage check in verify_batch.py |  |
| ADR-142 | 採統一測試報告與測試證據管理 | TEST_EVIDENCE and verify_batch.py | later phase gates open |

### T3: later batches, pending

Not verified. Batch 1 code may already hold a field or column for some of them; that is not evidence for the decision.

| Group | ADRs |
|---|---|
| data exchange: import and export | 009, 045, 046, 047, 048, 049, 050, 054, 056, 057, 058, 059, 060, 061, 064, 112, 132 |
| backup and restore | 051, 052, 055, 062, 133 |
| preorder, arrival, correction, customization, merge | 030, 031, 032, 035, 039, 040 |
| search, filter, sort | 038 |
| frontend, design, localization, accessibility | 024, 065, 066, 067, 068, 069, 070, 071, 072, 075, 076, 077, 078, 079, 080, 081, 082, 083, 084, 085, 086, 087, 088, 089, 090, 091, 092, 093, 094, 095, 096, 097, 101, 102, 105, 122, 134, 135 |
| performance and release gates | 063, 127, 138, 143 |

### T4: descriptive or not applicable

| ADR | Decision | Reason |
|---|---|---|
| ADR-010 | 先完成 Phase 1A 基線驗證，再進行重構 | one-time historic gate, met by the Phase 1A closeout reports |
| ADR-026 | 收藏位置管理延後至 V1.1 評估 | feature deferred to V1.1 |
| ADR-073 | Claude Design 負責視覺設計，Claude Code 負責實作與驗收 | role assignment |
| ADR-098 | 採用獨立 DCMS 品牌識別與 Automotive Archive 設計語言 | design identity statement |
| ADR-099 | 採先視覺概念、後完整頁面的設計流程 | design process |
| ADR-100 | 明確區分視覺創作權限與已核准產品規格 | design process |
| ADR-103 | Claude Design 原型程式碼須經工程審查後重用 | design prototype reuse process |
| ADR-104 | 採 Visual Design 與 Frontend Implementation 雙重驗收 Gate | two-stage approval process |
| ADR-107 | Phase 1F 統一交付 Design Brief 與正式開發規格 | Phase 1F delivery, done |
| ADR-108 | 確認 V1.0 MVP 功能範圍 | scope statement, checked at release by TC-GATE-002 |
| ADR-114 | 建立需求與測試案例追溯機制 | traceability process, this document |
| ADR-115 | 採用規格封存及正式變更控制流程 | change control process, recorded in DECISIONS.md |
| ADR-128 | 採用分層測試與十六個驗證領域 | organisation of the test plan |
| ADR-140 | 建立完整 Requirements Traceability Matrix | traceability process, refined by G-4 |
| ADR-141 | 各開發階段採獨立 Verification Gate | phase approval process |
