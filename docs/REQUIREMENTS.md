# DCMS V1.0 — Requirements
Date: 2026-12-22 | DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. Includes Phase 1F.5.3 owner-approved reconciliation. Amended 2026-12-23 by CA-01 (DECISIONS P3-05, P3-06): REQ-11, REQ-12, REQ-16, NFR-08, UI-01, Excluded; and by CA-02 (P3-08, P3-09): REQ-21, Excluded. The additions are approved requirements; the server side of REQ-11, REQ-12 and REQ-16 (Phase 3 Batch 01) and of REQ-21 (Batch 02) is implemented, everything else is not yet.

## Authority
Frank owns approvals and release; Yeji designs/reviews; Claude Code implements/tests; Claude Design designs visuals. Sources: owner-approved ADR titles, project instructions, Phase 1A reports. ADR-001–143 and approved reconciliation A–E govern this package. Unapproved detailed elaborations remain review items; conflicts must be escalated. No major architecture, data migration or destructive changes without Frank; dependencies follow [Workflow V3.0 §8](AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md#8-依賴資料與安全) (GOV-02). Only synthetic test data.

| ID | Requirement and acceptance outcome |
|---|---|
| REQ-01 | Local single-user archive; fresh schema, not a commercial order/inventory reservation system. |
| REQ-02 | Create/read/edit/delete model items with required/common/advanced input; validate; confirmed deletion. |
| REQ-03 | Real brand, origin country, market, generation, vehicle variant/year, maker, series, product code, scale, model edition/release year, color/livery/race number, tuner/customized state independently represented. |
| REQ-04 | Country, car brand, model manufacturer, tag catalogs; stable IDs; no orphan references. |
| REQ-05 | Aggregate owned/preorder counts and independent wishlist; zero-count rows retained in All. |
| REQ-06 | Exact identity blocked, potential duplicate warning and confirmation, new item allowed; edit conflict never silently merges. |
| REQ-07 | Partial/full preorder arrival atomically moves count to owned; cancellation decreases preorder only. |
| REQ-08 | Wishlist conversion to owned/preorder clears wishlist by default; optionally retain. Wishlist may coexist with counts. |
| REQ-09 | Distinct manual quantity correction and custom-model owned-unit transfer; preserve total on transfer. |
| REQ-10 | Human-confirmed item merge with impact preview and explicit choices, source removed and target retained atomically. |
| REQ-11 | Search model/vehicle and product code; country, brand, maker, scale, category/status/tag filters; server-side sort/pagination. Tuning brand filter, combinable with car brand and the other filters, with candidate names taken from the whole database. |
| REQ-12 | Collection overview and fast links, with distributions of physically owned units by car brand, model manufacturer, scale and brand origin country. Seven regions: Overview, Collection, Preorders, Wishlist, Catalog, Import / Export, Settings. |
| REQ-13 | User tags many-to-many; separate brand origin and vehicle market. |
| REQ-14 | XLSX/CSV import template or mapping, preview/confirm, manual classification mapping; no persistent aliases. |
| REQ-15 | Skip, Snapshot, Incremental; blanks preserve; explicit zero/false valid; selected batch atomic; invalid rows can be skipped; expire and revalidate preview. |
| REQ-16 | XLSX/CSV/JSON export full or full filtered set, versioned portable format, XLSX/CSV reimport. A filtered export applies the same filters and sort as the list, including tuning brand, and is not limited to the current page. |
| REQ-17 | Cross-platform CLI backup/restore, checksums/versioning, pre-restore backup and isolated validation. |
| REQ-18 | zh-TW default; en and ja-JP switch without losing operation state; raw user data not translated. |
| REQ-19 | Configurable data table and non-sensitive local UI preferences; common detail panel, validation, keyboard and focus. |
| REQ-20 | Settings preferences and system info only; no login/roles; backup/restore CLI. |
| REQ-21 | At most one optional cover photo per model item (not per physical unit): add, replace, remove. JPEG, PNG or WebP in; stored only as a re-encoded JPEG, without the original, its file name or its metadata. The same cover appears in Collection and Wishlist Garage, side preview, item detail and recent additions, with the placeholder plate when there is none. Merge offers the choice between two covers; customization transfer copies none. Full backup and restore include covers; XLSX, CSV and JSON exchange does not (D4, D23–D27). |
| NFR-01 | FastAPI modular monolith + MySQL 8.4; React/TS/Vite custom CSS offline build; two-service Compose, no Redis/Nginx/K8s runtime. |
| NFR-02 | Layered backend, feature frontend; versioned REST; normalized SHA-256 identity; BIGINT ID/revision API strings. |
| NFR-03 | Atomic mutations, revision checks, fixed lock ordering, rollback; no persistent idempotency key/no blind retry. |
| NFR-04 | Versioned checksummed migrations; fail-stop; necessary system seed only; no old DB migration. |
| NFR-05 | Real MySQL tests, controlled concurrency/fault, traceable test gates and evidence. |
| NFR-06 | Reproducible capacity/performance benchmarks and module coverage gates. |
| NFR-07 | WCAG 2.2 AA target, desktop-first responsive, keyboard/focus/contrast/semantics/reduced motion. |
| NFR-08 | Original DCMS identity, Automotive Workspace — Motorsport; design review before implementation; CSS custom properties, legal local assets. |
| SEC-01 | Localhost only, DB internal, reject unapproved hosts/origins; local is not authentication against local malware. |
| SEC-02 | Least privilege separate accounts, fresh secrets outside Git, redacted errors/logs, no credentials in exports. |
| SEC-03 | Ignore and build context protection, secret scan, synthetic fixtures; real files outside project. |
| SEC-04 | Safe file parse, 20 MiB/10,000 data rows, formula/archive threats, ephemeral imports. |
| SEC-05 | Isolated tests and resource ownership checks before cleanup, no generic prune/reset. |
| SEC-06 | Release gate before importing real data; preserve limits of prior security evidence. |
| UI-01 | Seven-page design system: collection overview workspace, workspace data, hidden nav, side panel, layered forms. |
| UI-02 | Unified loading/empty/error/conflict/confirmation; high-risk preview, protect unsaved changes. |
| UI-03 | Three languages, accessible behavior and legal offline self-hosted assets/fonts. |

Interface terms (DECISIONS D14, D22), zh-TW / English / Japanese: 基礎資料 / Catalog / マスタデータ; 匯入與匯出 / Import / Export / インポート／エクスポート. API, module, table and file names are unchanged.

## Excluded
Photo management other than the single cover of REQ-21 (multi-photo gallery, per-unit photos, image editor, automatic image search or download, AI recognition, HEIC/HEIF), price/currency/condition, physical collection location (V1.1 evaluation), acquisition date, preorder shop/date/estimated time/batch, per-unit serials, commercial orders/reservations, authentication/roles, external deployment, cloud sync, advanced analytics, external prices/AI (the four owned-unit distributions of REQ-12 are not advanced analytics), scheduled backup, full history, persistent idempotency, permanent aliases. JSON import is not approved. No migration of old collection data.

## Change control
Owner approval, ADR update, corresponding schema/API/UI/test matrix updates and migration impact before scope changes. See DECISIONS, DATA_MODEL, API_SPEC, ARCHITECTURE, DATA_EXCHANGE, DESIGN_BRIEF, TEST_PLAN, PROGRESS.

## Reconciliation acceptance supplements
Unknown brand origin may be NULL; stable IDs and 15-field identity per DATA_MODEL. All writes use shared revision and high-risk confirmation; customization conserves owned total. Import uses 30-minute ephemeral session, manual incomplete identity resolution and atomic revalidation; blanks preserve, explicit zero/false valid. Restore requires maintenance/write exclusion and owner-confirmed validated switch. Performance/coverage and dual visual/frontend gates per TEST_PLAN and DESIGN_BRIEF. Exact engineering details listed in PROGRESS remain review obligations, not blanket implementation authorization.
