# DCMS V1.0 — Data exchange and recovery
Status: DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. 1F.5.3 approved reconciliation (D); parser guardrail numbers, exact portable format and CLI transport remain review items. Section Cover images added 2026-12-23 (CA-02); implemented in Phase 3 Batch 02, without the notice of the export page.

## Import
Only XLSX (openpyxl) and CSV (standard library). 20 MiB upload bytes / 10,000 data rows inclusive maximum. Reject unsupported legacy XLS, macro-enabled files, JSON, archives disguised as XLSX; validate actual format. Stream and bound byte counts even if Content-Length lies; cap decompressed archive size/entries/cell dimensions before processing (review exact limits); reject malicious ZIP paths/references or encrypted files, formula cells not executed/rejected in mapped data. CSV parse with bounded rows/cells, explicit encoding (UTF-8/BOM; additional encodings require confirmed rule). Map headers manually if not official. Preserve product_code/race_number as strings; Excel numeric cells may have irrecoverably lost leading zeros, warn and require correction/confirmation, do not invent zeros. Scale "1:64"/64 → 64, integer positive only; blank unknown. Explicit recognized boolean and numeric formats, four-digit years; reject ambiguous values instead of guessing. 
Official template: Instructions, Collection, Reference sheets (review). Fixed machine field keys independent of interface language; headers map to user labels. Proposed fields:
- car_brand, origin_country_code, model_manufacturer, model_name, generation, vehicle_variant, vehicle_year, market_country_code, vehicle_category
- vehicle_year is one cell: "1984", a period "1984-1989", or "2025-" while still made (D49; [V1_1_SMART_CATALOG.md](contracts/V1_1_SMART_CATALOG.md)).
- tuner, product_series, product_code, scale_denominator, edition, release_year, color, livery, race_number, is_customized, customization_notes
- owned_quantity, preorder_quantity, is_wishlist, notes, tags
Tag encoding reversible: semicolon-separated tags for XLSX/CSV (ADR-057), JSON array for JSON export; delimiter escaping requires reviewed contract; export version marker and metadata conventions review. IDs/hash/revision never authoritative across databases.

### Five UI steps
1 Upload/format, sheet/header selection.
2 Map fields, validate required columns/types.
3 Resolve classification names manually (existing stable IDs or explicitly approved new rows), no permanent alias table; identify exact/potential matches including within file.
4 Preview row changes and quantities, warnings/errors, strategy, skip invalid rows explicitly; no database writes. New classifications proposed, not created yet. 
5 Confirm selected valid rows and commit once; show results and failures.
Session private ephemeral token (approved TTL 30 minutes), invalid after cancellation, expiration, successful commit or process restart. No session content in browser localStorage, logs or Git. Bind preview to file digest, mapping, choices, relevant DB revisions and classifications. Session lock prevents simultaneous commit; revalidate identical file, mappings, matches, revisions including newly introduced duplicate, quantities, and selections inside transaction. Stale preview requires refresh. On failure roll back entire selected batch, show row/context error and no partial state. Successful commit marks session consumed; uncertain network response must reconcile state, never automatically retry incremental. 
| Strategy | Existing exact match | New item |
|---|---|---|
| Skip (default) | no quantity changes; other explicitly previewed metadata changes only | insert with explicit fields/defaults |
| Snapshot | explicit counts replace, blank keeps | specified counts or 0 |
| Incremental | explicit counts add (nonnegative), blank keeps | specified counts or 0 |
If not skipped, explicit false wishlist sets false; blank retains, explicit zero is value; notes/nonidentity fields with nonblank values require reviewed changes in preview, tags union by default; no implicit clear. Resolve exact within-file duplicates explicitly; no unreviewed automatic summation. Potential match either select existing if intentional compatible mapping or create distinct, exact unique constraint still holds. Zero selected valid rows is no-op or flow error, not misleading success.
 
## Export
XLSX, CSV, JSON; all or filtered full matching set, not current page. Versioned portable interchange with stable codes, original display strings, explicit null/zero/boolean values, tags and classifications, UTC timestamps if included. Fixed sheet names proposed Summary/Collection/Preorders/Wishlist/Tags; only Collection participates in import by default; auxiliary views not duplicated. JSON export only. No credentials, internal paths, secret configs. 
Excel cells stored as literal data, never formulas generated from user text. CSV formula injection requires documented reversible protection: proposed versioned DCMS envelope or format-version column, escape leading formula triggers (=,+,-,@ or leading control/whitespace before them) and literal leading apostrophe by prefixing one apostrophe; reverse exactly once ONLY for explicitly recognized DCMS export format. Untrusted arbitrary CSV must never have apostrophes stripped automatically. Confirm envelope and reversible rules via golden round-trip tests before implementation.
Round-trip into new isolated DB compare semantic fields/counts/flags/tags, not internal IDs/hash/revisions/timestamps. Recompute identity with destination classification IDs. Test CJK, leading zeros, formula-like literal data, quoted delimiters/multiline, unknowns, distinct models.
 
## Backup/restore CLI
Cross-platform Python CLI, approved by Frank on 2026-12-23 (DECISIONS ACC-03): python scripts/dcms_backup.py backup --output <outside-repo-directory>; restore --input <package> --output <outside-repo-directory>; switch <volume> --confirm; resume; status. Rules and interruption table: [BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md) §5. Package versioned ZIP with SQL dump, manifest (format version, schema version, UTC creation, file sizes/checksums, DB version) and SHA-256 checksums. No password/env file in archive. Protect via filesystem permissions; backup is sensitive, hash is integrity not authenticity/encryption. Keep outside project, static/build context and test evidence; restore only trusted owner-created dumps. Validate package paths, size/entry constraints, manifest compatible version, all checksums and approved SQL restore procedure, no arbitrary program execution. 
Restore procedure: inspect destination ownership and operator intent; enter maintenance mode and exclude all writes before mandatory separate pre-restore backup and integrity check; isolated temporary MySQL restore with fresh credentials, validate schema/migrations, counts, FK/invariant checks, sample/semantic comparison and readiness. Maintain write exclusion until switch or resume, by MySQL read_only persisted in the volume. Only then explicit owner confirmation and switch to the validated volume, recorded only as DCMS_DB_VOLUME in the settings file; no in-place overwrite. If failure, original remains untouched. The replaced volume is kept, closed for writing, and the same switch command goes back to it. If the application does not start after a switch, the program stops for the owner and does not go back by itself. It removes only a new volume whose own restore call failed; every other removal is the owner's. No generic docker compose down -v against user data. 
Prove create-backup→restore→compare, reject corrupt/unsupported/traversal packages, failure leaves original, and actual restart/readiness on synthetic database before any real import. CLI docs include Windows and Linux usage, protected config handling, safe failure exit codes. Formal data import only after V1.0 gate and Frank's authorization.

## Approved lifecycle and remaining engineering detail
Incomplete identity requires manual resolution; preview the effective final identity and all changes before commit. Unknown origin may be NULL with explicit confirmation (B-03 supersedes mandatory origin); no guessed classification. Blank preserves existing values; explicit zero/false are valid. A session cannot commit twice; serialize commit/cancel, reject expired/restarted sessions, and clean private temporary files. On uncertain commit outcome refresh data, do not retry automatically. Exact session state transitions, crash handling, parser caps, version marker and reversible CSV escaping require reviewed implementation proposal. Restore maintenance must cover all writers, including CLI/import; retain original DB, verify readiness and the way back before releasing maintenance. No web restore.

## Cover images (CA-02) — IMPLEMENTED (server side)
Data exchange and full backup differ (DECISIONS D27, P3-09):

| | XLSX, CSV, JSON (portable format v1) | CLI backup and restore |
|---|---|---|
| Cover images | not included: no content, no URL, no reference | included with the item data |
| Format | unchanged, 25 fields | package format version 1, unchanged |

- Import gives a new item no cover and keeps the cover of an existing item. Import, duplicate detection and transactions are otherwise unchanged.
- The export page (frontend, not built yet) states: 「一般資料匯出不包含封面照片；如需完整保存收藏資料與照片，請使用系統備份。」 (with English and Japanese equivalents).
- A backup package is not encrypted and will contain the photos. Photos are real collection data: all conditions before real data apply to them.
- Capacity, older backups and older volumes: [BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md) §7.
