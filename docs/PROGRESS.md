# DCMS — Progress and handover
**V1.1 驗收（2026-12-25，D49）：** Owner 驗收通過並授權 commit 與更新正式版；升級與退回已用合成資料演練通過。已提交 `93887ba`（分支 `dcms/v1.1-smart-catalog`，未 merge、未 push）。正式版已於同日升級為 V1.1、schema 4，升級前後收藏筆數一致；舊映像留作 `dcms-app:v10`。下方較早的「未提交／等待驗收／正式版仍為 V1.0」記錄以本行為準。
**V1.1 回饋批次（2026-12-25，DCMS-V1.1-03）：** 市場國隨品牌自動帶入、車廠 Logo 122、改裝品牌 116；候選版 8091 已更新，未提交，等待 Owner 驗收。見 [V1_1_REPORT.md](V1_1_REPORT.md)。
**V1.1 回饋批次（2026-12-25，DCMS-V1.1-02）：** 車輛年份改為生產期間（schema 4，migration 004），候選版 8091 已更新，未提交，等待 Owner 驗收。正式版仍為 V1.0、schema 3；升級步驟見 [V1_1_REPORT.md](V1_1_REPORT.md) §13。
**V1.1（2026-12-25，DCMS-V1.1-01）：** 候選版本已整合，未提交，等待 Owner 實際操作驗收。內容、驗證與未完成項目見 [V1_1_REPORT.md](V1_1_REPORT.md)。正式版仍為 V1.0。

Date: 2026-12-22. Specification: **DCMS V1.0 Specification**. Phase 1F.5.4 completed; Phase 1F.5.5 freeze approved and **sealed** by the commit that records this line (commit and push authorized by Frank; no tag). Phase 2 Batch 1 test results: TEST_EVIDENCE.md. Updated 2026-12-23 for the Phase 3 design baseline, the CA-01 and CA-02 contract alignment, and Phase 3 Batch 01 (below); on 2026-12-24 for Batches 02, 03 and 04.

| Phase | State |
|---|---|
| 0 | Completed owner-reported inventory |
| 1A | Formally closed by Frank, including final Git evidence |
| 1B–1D | Design decisions approved; not implementation evidence |
| 1E | Design brief/interaction approvals; visual concept and production assets not yet approved (at that phase; visual direction approved later, Phase 3 D5) |
| 1F.1–1F.3 | Decisions approved (108–143), 1F.3 sealed at decision level |
| 1F.4 | Nine Markdown documentation drafts generated and reviewed |
| 1F.5 | 1F.5.1–.2 review completed; 1F.5.3 A–E approved; 1F.5.4 completed and approved; 1F.5.5 freeze approved and sealed in Git |
| 2 | **Closed by Frank on 2026-12-23 (ACC-05).** All nine milestones, M2.01 to M2.09, are accepted; Batches 3 and 4 as PASS WITH FINDINGS (ACC-04, ACC-05) |
| 3 | Product design closed; CA-01 contracts closed; CA-02 contracts approved and documented; Batch 01 (core query) accepted as PASS WITH FINDINGS (D28); Batch 02 (cover images, data safety) accepted as PASS WITH FINDINGS (D32); Batch 03 (frontend foundation) accepted as PASS WITH FINDINGS (D37); Batch 04 (workspaces) accepted as PASS WITH FINDINGS (D42); Batch 05 (integration and acceptance) authorized (D44), in progress. Synthetic data only (ACC-05) |
| 4–6 | Not started; each needs its own authorization |

## Phase 3 — design baseline frozen; contracts documented; Batches 01 to 03 accepted, Batch 04 implemented
Product design is closed; **Phase 3 as a whole is not complete**. Baseline: [DESIGN_BRIEF.md](DESIGN_BRIEF.md) (Phase 3 section),
[DECISIONS.md](DECISIONS.md) P3-01 to P3-04, [PHASE_3_DESIGN_CLOSEOUT.md](PHASE_3_DESIGN_CLOSEOUT.md) (findings and evidence limits).

| Stage | State |
|---|---|
| Phase 1 | CLOSED |
| Phase 2 | CLOSED / ACC-05 PASS WITH FINDINGS |
| Phase 3 Product Design | CLOSED |
| Phase 3 Design Baseline | FROZEN |
| Batch 01 Prototype | CLOSED / PASS WITH FINDINGS |
| Batch 02 Prototype | CLOSED / PASS WITH FINDINGS |
| D1–D44 | APPROVED |
| DF-01 Design Baseline Freeze | CLOSED / PASS WITH FINDINGS |
| CA-01 Analysis | COMPLETED |
| CA-01 Contract Alignment | CLOSED — PASS WITH FINDINGS (P3-05 to P3-07) |
| CA-01 Implementation | Server side: IMPLEMENTED in Batch 01, ACCEPTED (D28). Frontend: IMPLEMENTED in Batches 03 and 04, ACCEPTED (D42) |
| CA-02-A Architecture Analysis | ACCEPTED (P3-08) |
| CA-02 Contract Alignment | APPROVED / DOCUMENTED (P3-09) |
| CA-02 Implementation | Server side: IMPLEMENTED in Batch 02, ACCEPTED (D32). Frontend: IMPLEMENTED in Batches 03 and 04, ACCEPTED (D42) |
| Phase 3 Development Plan | [DOCUMENTED](PHASE_3_DEVELOPMENT_PLAN.md) |
| Frontend Engineering | Batch 03 ACCEPTED (D37); Batch 04 ACCEPTED (D42), committed locally (D43) |
| Backend Extensions | EXT-01, EXT-02, EXT-03 IMPLEMENTED on the server |
| Integration & Acceptance | Batch 05: engineering verdict FAIL on record; **accepted by the owner** with the known limits (D48); [report](TEST_EVIDENCE_P3_BATCH05.md) |

**Batch 01 — core query (2026-12-23, P3-10).** Baseline `ae5750d` with the uncommitted CA-02-B documents. `GET /overview` with
`include_distributions`, the `tuner` filter of `GET /models` and `GET /exports`, and `GET /tuners`. No table, migration, index, cache or
dependency was added. D18 is verified on MySQL 8.4.13. Results, times and the cases that ran: [TEST_EVIDENCE.md](TEST_EVIDENCE.md);
the cases that need the frontend stay NOT RUN. Codex reviewed the diff once, read-only (7 findings): 6 are fixed; the implementer
rated the seventh C instead of A and left it open (list in [DECISIONS.md](DECISIONS.md)). Accepted by Frank as PASS WITH FINDINGS (D28).
**B03-R01 (C, open, D29):** a stored tuning brand with a space at an end is listed by
`GET /tuners` but not found by the filter, which trims its values. The API and the import trim before they store, so only direct SQL
or an altered backup package can bring such a name in. Batch 02 checked the supported restore path: see below.

**Batch 02 — cover image and data safety (2026-12-23 and 24, P3-11).** Baseline `48cb9b7`; accepted by Frank as PASS WITH FINDINGS (D32) and committed locally (D35). One cover per item on the
server (AMD-09), migration 003 (schema 3), Pillow 13.0.0, MySQL image 8.4.13.1, dump limit 12 GiB with disk checks. S1: a merge
preview from before a restore, a `switch` or a restart of the application is refused. S2: the MySQL image was replaced and scanned again;
two critical findings remain, in tools inside the image that the server does not use, accepted by Frank as low risk until the next upstream image.
**B03-R01 (C, open):** a name with spaces around it is trimmed when it is entered, and after a backup, restore and `switch` every listed
tuning brand is found by its own filter; only direct SQL or an altered package can still cause it. An upgrade from `48cb9b7` with the
steps of the README kept all items, and a package of that version was restored. There is no complete final verification, so [TEST_EVIDENCE.md](TEST_EVIDENCE.md) still shows Batch 01; what ran step by step is in
[TEST_EVIDENCE_P3_BATCH02.md](TEST_EVIDENCE_P3_BATCH02.md), decisions and review in [DECISIONS.md](DECISIONS.md) P3-11. The complete restore of more than 2 GiB (P3-12), the rest of the
verification and the benchmark moved to Batch 05 (D34); the Pillow advisory is accepted and stays on record (P3-13, D33). S3 stays required before real data.

**Batch 03 — frontend foundation (2026-12-24, P3-14).** Baseline `2de4fa4`; accepted by Frank as PASS WITH FINDINGS (D37) and committed locally (D38). React, TypeScript and Vite project with the Motorsport
tokens and shared parts, shell with seven routes, item preview and full page, three languages, two themes, two densities, a typed API client and the shared states of reads and
writes. The image builds the page and the application serves it under the unchanged CSP. Overview, Collection, Catalog, Settings and covers read real data; nothing can be entered
yet, and Pre-orders, Wishlist and Import / Export say so. What ran, and what did not: [TEST_EVIDENCE_P3_BATCH03.md](TEST_EVIDENCE_P3_BATCH03.md). Open: licensed logos and fonts, Firefox and WebKit, screen reader, and everything that D34 moved to Batch 05.

**Batch 04 — frontend workspaces (2026-12-24, P3-15).** Baseline `853868b`; accepted by Frank as PASS WITH FINDINGS (D42) and committed locally (D43). All seven workspaces work against the real API and MySQL:
items with their form and duplicates, quantities, arrivals, wishes, merge, customization, covers, catalog, import and export, settings. Codex wrote Catalog, Settings, Import and Export. Its
review, re-review and a third review of the last four fixes all ended with FAIL. Batch 04-C then repaired B04-01, B04-05 and B04-13; the corrections after its cross-review (FAIL on the import part) have not been reviewed again. B03-01 is tested against the real server with damaged answers. What
ran, and what did not: [TEST_EVIDENCE_P3_BATCH04.md](TEST_EVIDENCE_P3_BATCH04.md). Open for Batch 05: owner's visual gate, Firefox and WebKit, screen reader, licensed logos and fonts, and everything that D34 moved there.

**Batch 05 — integration and acceptance (2026-12-24 and 25, P3-16).** Baseline `1dccb38`, uncommitted. Final run: 916 backend,
370 frontend, 123 browser tests passed; the full verification fails on the accepted Pillow advisory only. Codex: FAIL; A1 (a page left
open across a restore) is fixed for items in the package and OPEN for an ID that is given out again. Write latency and frontend
coverage not measured. Waiting for the owner: [TEST_EVIDENCE_P3_BATCH05.md](TEST_EVIDENCE_P3_BATCH05.md).

**Batch 05-CLOSEOUT (2026-12-25, D45, P3-17): FAIL.** `switch` now carries the ID counters over in both directions; the
stale writes that reached another item before are refused. Codex found two class A gaps after an interruption (R1, R2). The final
full verification was not run (owner's choice). Write latency met. **Afterwards (D46)** R1 and R2 were fixed and the restore drills passed; that fix
has no independent review, and the full verification is on hold. **The owner accepted DCMS on 2026-12-25 (D48)**; it was merged into `main`.
His installation is the default project `dcms` on port 8080. Problems found in use are fixed then. Last section of the same report.

**CA-01 contract alignment (2026-12-23).** Baseline `9388faf`. Contracts: [API_SPEC.md](API_SPEC.md) AMD-07 (distributions) and
AMD-08 (tuning brand filter), D18–D22 in [DECISIONS.md](DECISIONS.md), supplementary cases in [TEST_PLAN.md](TEST_PLAN.md),
all PLANNED / NOT RUN at that time. Documents only: no code, test, schema or migration changed and nothing was run. Accepted as PASS WITH
FINDINGS (P3-07), which adds the kana rule to D18 and defers the `GET /tuners` threshold and the candidate sort key. Finding directions: [PHASE_3_DESIGN_CLOSEOUT.md](PHASE_3_DESIGN_CLOSEOUT.md).

**CA-02 contract alignment (2026-12-23).** Baseline `ae5750d`. One optional cover photo per item (EXT-01): D23–D27 in
[DECISIONS.md](DECISIONS.md), [API_SPEC.md](API_SPEC.md) AMD-09, [DATA_MODEL.md](DATA_MODEL.md), [ARCHITECTURE.md](ARCHITECTURE.md),
backup capacity and older data in [BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md) §7, 26 cases in [TEST_PLAN.md](TEST_PLAN.md),
all PLANNED / NOT RUN. Documents only: there is no migration 003, no Pillow and no cover route, the schema version is still 2 and
the backup limit still 2 GiB. Image sizes, memory use and backup growth are estimates until measured. Committed on its own (D30).

The design baseline, CA-01 and CA-02 fix no security finding; the conditions before real data and external release under "Phase 2 — closed"
still apply, and all DCMS pages must be reloaded after a restore or `switch`. Authorized by D17: one local commit of these four
documents; no push or merge.

## Phase 1A evidence (reported by Claude Code and confirmed by Frank)
Repo MUR0612/smart-inventory (private). Final main local and remote d37563cc3d6b4905628ab0688ac44f9f01dd2898, ahead/behind 0/0, clean; 4 commits; Gitleaks worktree/main/all refs exits 0. A11 annex already committed; no extra commit/push in final Git verification. Prior legacy validation verified Compose, migration, health, smoke/units/integration/fault/upgrade with isolated data; front-end D1 blank due CSS active/hidden mismatch, D2 contrast; accepted no repair, new frontend replaces. Reported 36+30 backend units, 2 frontend, 17 smoke, 29 integration/fault, 24+24 upgrade/smoke checks. These are legacy reported counts, not new DCMS pass results. Staff UI/K8s deployment not verified.
 
Security closeout: legacy refs/reflog objects removed without bundle; exact old Compose MySQL volume removed; confirmed project image cleanup; ignore/build allowlist and canary test; localhost defaults; GCP deletion/API key revoke/password non-reuse owner-confirmed only. Unexpected local Kubernetes remnants were discovered. **Important deviation:** entire old local cluster reset during enablement, beyond authorized namespace-only cleanup. Physical erasure of etcd/disk not proven; other copies outside repository not examined. Do not run more cleanup in this package. Original reports remain unchanged: [baseline](archive/DCMS_BASELINE_REPORT.md), [security closeout](archive/DCMS_SECURITY_CLOSEOUT.md), [final security report and A11](archive/DCMS_FINAL_SECURITY_REPORT.md). No claim independent verification of local Git or cloud.
 
## Phase 1F.5.4 — completed (approved by Frank)
Nine specification documents synchronized into docs/. Legacy architecture document renamed to LEGACY_ARCHITECTURE.md; DCMS_PHASE_1.md marked Superseded. Consistency amendments to DATA_MODEL, API_SPEC and TEST_PLAN accepted (FREEZE-04). Document checks only; all 338 planned scenarios remain NOT RUN.

## Phase 1F.5.5 — freeze approved and sealed
The nine repository documents are the authoritative source (FREEZE-01). The original and Reconciled ZIP packages are historical records only (FREEZE-03). Frank authorized the sealing commit and push; no tag was authorized; no force push. Claude Design conceptual work follows the brief after authorization; Phase 2 core tasks are specified separately, with phase gates maintained.

## Phase 2 — closed (ACC-05)
| Batch | Milestones | Accepted |
|---|---|---|
| 1 | M2.01 to M2.04 | ACC-01 |
| 2 | M2.05 to M2.07 | ACC-02 |
| 3 | M2.08 | ACC-04, PASS WITH FINDINGS (architecture: ACC-03) |
| 4 | M2.09 | ACC-05, PASS WITH FINDINGS |

**Required before any real data**, besides Frank's separate authorization:
1. The backend refuses a merge preview from before a restore also when only a tag ID was reused (Codex A1).
2. The MySQL image is patched and scanned again.
3. The check for real data outside the Git delivery set is repeated (ACC-01 B-2).

**Required before external release**, besides that authorization: the rest of ACC-01 B-3 (application image, operating system packages).
**Open, no date:** TC-PERF-012 PARTIAL, TC-PERF-011 not run, and the remaining risks listed under each batch.

## Phase 2, Batch 4 — M2.09 accepted (PASS WITH FINDINGS) and closed
Authorized by Frank on 2026-12-23 (DECISIONS B4-01 to B4-04), branch `dcms/batch-4-integration-acceptance` from `f405377`.
Accepted by Frank the same day (ACC-05). No schema, public API or requirement change. Current numbers: [TEST_EVIDENCE.md](TEST_EVIDENCE.md).

- **Integration**: one test takes a collection through import, state changes, customize, merge, tag deletion, export and a second
  import, and compares the overview with the export after each step. The recovery drill now sends a write to the temporary
  application of a restore, and it is refused: this closes the test gap recorded for M2.08.
- **Found by the benchmark and fixed**: lost table statistics after a restart made a list of 10,000 items take 2 s (B4-02).
- **Performance**: formal TC-PERF run with `scripts/benchmark.py`. TC-PERF-011 (50,000 items, exploratory) was not run.
- **Codex** (gpt-6.2-sol, high, read-only): the one joint diagnosis was cut off and gave no result. The first review ended in
  **FAIL**: class A, a merge preview from before a restore could be confirmed after it; class A, the benchmark could pass without
  query plans; four class B and one C. All were fixed or documented in the one fix round. The
  post-check call was refused by the plugin (stale record of the cut-off diagnosis) but counted; the second review took its place.
  It closed the four class B findings and ended in **FAIL** with two class A findings open:
  - *Tag IDs across a restore*: a merge preview that is left open across a restore and `switch` can attach another tag, if a
    new tag got the same ID in between. The implementer rates it class B: no unit or item is lost beyond what was previewed, the
    tag can be corrected, and `switch` tells the owner to reload. **Not fixed.** Frank ruled class B, to be fixed in the backend before any real data (ACC-05).
  - *Plan comparison*: the benchmark records plans only at its end. TC-PERF-012 is therefore PARTIAL; every time limit is met.
    Frank ruled class B (ACC-05).
  - New, class B: the measured files of a benchmark do not include `scripts/init_env.py` (log level). Not changed in this batch.
- **Full verification**: the first run was stopped by the implementer after a few seconds, because these documents were still being
  edited when it started. The second run, the last of the budget, is the one in TEST_EVIDENCE.md.
- **Image scan** (Trivy 0.68.1, 2026-12-23, `test-evidence/image-scan-20261223/`): application image, no critical, 53 high in
  Debian packages without a fix there; MySQL image, 2 critical and 144 high with fixes, in the base system and in bundled tools
  (`certifi`, `gosu`), not in the server. Both critical ones concern TLS clients, and that container has no way out to a network.
- **ACC-01 B-2** (before real data): the ignored files were listed by name; the only data files are test evidence and an old
  project archive with two synthetic SQL files. Repeat this before the first real import. **B-3** stays
  open: refresh the MySQL image and scan again, now required before real data (ACC-05); the rest before external release.
- **Frontend**: nothing found that blocks Phase 3; notes for clients are in [API_SPEC.md](API_SPEC.md).
- **Remaining risks**: other writes than merge and customize check only the revision, so a page left open across a restore and
  `switch` could write over newer data if the revision happens to be equal: reload it. Linux end to end, full disk and power loss
  not exercised; packages not encrypted; a volume that was replaced stays until the owner removes it. Nine test images of
  2026-12-22 are left for the owner to remove.

## M2-ARCHITECTURE-REFACTOR-01 — architecture and trade-offs accepted
Authorized by Frank on 2026-12-23 (DECISIONS B3-04 to B3-08); accepted by him the same day (ACC-03, ACC-04). Same branch and base as Batch 3.
- **Root cause**: recovery progress was spread over a journal, the settings file, two copies of it, account locks and Docker, and each
  command guessed the rest. Now two facts decide: the selected volume and `read_only` persisted in each volume
  ([contract §5](contracts/BATCH3_CONTRACT.md)). M2.01 to M2.07 stay as accepted; only the duplicate rules and the tag limit,
  which Batch 3 had copied, are shared now.
- **Codex** (gpt-6.2-sol, high, read-only) took part in the diagnosis and made the one targeted check afterwards: **FAIL**, with one
  class A, four class B and one class C finding. All six were addressed in the one allowed fix round. **The fixes are not
  reviewed**, and Codex is not independent for this scope. An independent acceptance review is still missing.
- **The class A finding**: the temporary application of a restore could accept a write that a failed restore then deleted with
  its volume. Fixed by `pause_writes` in `scripts/dcms_backup.py`. The restore drill passes with it, and the drill shows that
  `read_only` refuses writes on a closed volume; the direct test followed in M2.09.
- **Remaining risks**: Linux end to end, full disk and power loss not exercised; packages are not encrypted; kept volumes use
  disk space. The test images left by the host check `cross_database` were fixed in M2.09.
- **Evidence**: `verify-3029bdd9` passed on tree `647f20e3…` ([TEST_EVIDENCE.md](TEST_EVIDENCE.md)); this file was edited after it.
  The first full run, `verify-262c18b9`, failed: the random load test needed one successful customization and got none in
  12 seconds. The test now picks owned items and runs on until each kind of write has succeeded; no assertion was relaxed.
  Both full runs of the authorization are used.
- **Resource control**: `scripts/budget.py`, counter only. Used: 1 of 1 diagnosis, 1 of 1 post-check, 2 of 2 full runs, 0 of 2 reviews.

## Phase 2, Batch 3 — accepted (PASS WITH FINDINGS) and closed
Branch `dcms/batch-3-data-exchange-recovery` from the Batch 2 checkpoint `b470c7c`. Authorized by Frank on 2026-12-22
(DECISIONS B3-01 to B3-03). Accepted by Frank on 2026-12-23 (ACC-04), who authorized two commits and a push of this branch. Merge, tag, force push, reset, real data and M2.09 are not authorized.

| Slice | State |
|---|---|
| M2.08 import | Implemented and tested: template, upload, mapping, preview, atomic commit |
| M2.08 export | Implemented and tested: XLSX, CSV, JSON; round trip through CSV and XLSX |
| M2.08 recovery | Refactored and tested (below): backup, restore into a new volume, switch in both directions, resume, status |

Contract: [contracts/BATCH3_CONTRACT.md](contracts/BATCH3_CONTRACT.md); traceability and verification limits:
[contracts/BATCH3_TRACEABILITY.md](contracts/BATCH3_TRACEABILITY.md). Codex review DCMS-B3-IR-01: FAIL with nine findings. Targeted re-review: FAIL; it closed IR-01, 04, 05, 06, 07 and 09
and reported IR-02, 03, 08 open and IR-10 to 15 new. The implementer then fixed IR-02, 03, 08 and 10 to 15. **Those
fixes are not reviewed:** Frank stopped the review on 2026-12-22, so the last independent verdict is FAIL.
The recovery part of this was replaced by the refactor above, whose evidence is the current one.
Implementer evidence after the fixes: `verify-86213eee` passed (795 pytest, 19 host checks); 240 PASS, 18 PARTIAL,
80 NOT RUN of 338.
ACC-01 B-2 (real data import) and B-3 (container and OS packages, external release) stay open; nothing here lifts them.

## Phase 2, Batch 2 — accepted and closed
Branch `dcms/batch-2-state-mutations-query` from the Batch 1 checkpoint `daf898b`. Authorized by Frank on 2026-12-22 with
detailed design delegated (DECISIONS B2-01 to B2-03). Accepted by Frank on 2026-12-22 (DECISIONS ACC-02), which closes
M2.05 to M2.07 and approves AMD-05, AMD-06 and the batch design. He authorized a commit of the earlier CLAUDE.md routing
change, separate from the batch commit, and a normal push of this branch; merge, tag, force push, reset and M2.08 are not
authorized.

| Slice | State |
|---|---|
| M2.05 state management | Implemented and tested: preorder, receive, cancel, purchase, wishlist, manual correction |
| M2.06 advanced mutations | Implemented and tested: merge and customize, each with preview and confirmed commit |
| M2.07 advanced query | Implemented and tested: search, filters, sorting, paging, overview |
| ACC-01 risks | B-1, B-4 (F-3), B-5 (AMD-05) and B-6 addressed; B-2, B-3 keep their later dates |

Contract: [BATCH2_CONTRACT.md](archive/contracts/BATCH2_CONTRACT.md); traceability:
[BATCH2_TRACEABILITY.md](archive/contracts/BATCH2_TRACEABILITY.md). Implementer evidence: `verify-28aaa0f2` passed,
171 PASS, 17 PARTIAL, 150 NOT RUN of 338. [Initial Codex review](archive/reviews/DCMS-B2-IR-01.md) ended in FAIL with five findings (one P1, two P2, two P3); all were fixed
and closed by the [targeted re-review](archive/reviews/DCMS-B2-IR-01-REREVIEW.md): **PASS**, no new defect. The acceptance rests on this evidence; the tests were not
re-run and no further review was made for it. The Codex re-review did not run the Docker/MySQL tests, lock contention,
migrations or `verify_batch.py`.

Accepted by Frank and still open:
- ACC-01 B-2: before real import, verify data exclusion beyond the Git delivery set (including ignored files and static paths). B-3: before external release, audit container images and OS packages; the cited PyMySQL advisory was not found in OSV.
- Batch 2 verification limits: no forced pre-lock revision race for merge/transfer; lost COMMIT acknowledgement exercised on edit only (shared UoW); random load does not prove deadlock absence. The preview digest binds content but does not prove human confirmation.
- Sorts by updated_at, release_year, product_code and preorder_quantity share the tested ordering code but have no direct assertion. A metadata-lock wait beyond 120 s and recovery after a failed migration were not exercised by Batch 2. Formal TC-PERF benchmarking remains not run.

No schema change and no migration 003. Not the TC-PERF benchmark: 10k query times are recorded in the contract only.

## Phase 2, Batch 1 — accepted and closed
Branch `dcms/batch-1-core-foundation` from `24f69cc`. The RTM in TEST_EVIDENCE.md is implementer-generated; IR-02 independently re-ran the tests (technical evidence). Accepted by Frank on 2026-12-22, which also closes M2.01 to M2.04 and the governance closeout.
[Initial Codex review DCMS-B1-IR-01](archive/reviews/DCMS-B1-IR-01.md) ended in FAIL; its findings were fixed in DCMS-B1-REMEDIATION-01. The re-review
[DCMS-B1-IR-02](archive/reviews/DCMS-B1-IR-02.md) closed them and ran the tests independently, but ended in BLOCKED on G-1,
G-3 and G-4 and found TC-SEC-005 overstated. DCMS-B1-GOVERNANCE-CLOSEOUT-01 settled those under
GOV-01–04 ([closeout report](archive/reviews/DCMS-B1-GOVERNANCE-CLOSEOUT-01.md)). The governance closeout was reviewed read-only by Codex (DCMS-B1-RESUME-CLOSEOUT-01: FAIL on one P2 tiering error, ADR-130,
and one P3 wording issue; both fixed and closed by a targeted re-review: PASS). Remaining Class B risks B-1 to B-7 are
listed in the closeout report; none is a Class A gate. Frank accepted Batch 1 and the remaining Class B risks B-1 to B-7, to be handled at the times listed in the closeout
report. He authorized one commit and a normal push of this branch; merge to main, tag, force push and M2.05 are not authorized.

| Slice | State |
|---|---|
| M2.00 / M2.01A | Preflight and design completed; design accepted as planning basis |
| M2.01 scaffold | Implemented and tested |
| M2.02 database | Implemented and tested: migrations 001 (schema) and 002 (249 countries), runner, table-level rights |
| M2.03 identity | Implemented and tested: exact and potential duplicates, revisions, global lock order |
| M2.04 API | Implemented and tested: items, tag links, brands, manufacturers, tags; countries read-only |
| M2.05 and later | See the Batch 2 section |

Contract (CP-1 to CP-8 approved by Frank): [BATCH1_CONTRACT.md](archive/contracts/BATCH1_CONTRACT.md). Amendments AMD-01 to
AMD-03 to API_SPEC are recorded in DECISIONS.md. Results by case: [TEST_EVIDENCE.md](TEST_EVIDENCE.md).

`keep_wishlist` for purchase **and** preorder is recorded as AMD-05.

Findings from M2.00/M2.01A: PF-01 and PF-02 (ignore rules) and PF-03 (build context) rebuilt and checked by
`scripts/check-repo-protection.sh`; PF-04 (data in exception logs) closed by an outer request boundary with canary tests;
PF-05 Gitleaks 8.28.0 pinned by digest, offline, with a planted-token control. PyMySQL is pinned to 1.2.4, which contains
the fix for GHSA-m75w-33c4-7v8q according to its upstream CHANGELOG (OSV and the GitHub advisory database did not list
the ID on 2026-12-22).

Self-review F-3 (5-second metadata lock wait during upgrades) is addressed in Batch 2: the migration session waits 120 s and
README says to stop the app first.

Found while testing: when a TLS connection to MySQL dies, Python can report that error again on the next healthy
connection of the same thread. `pool_pre_ping` absorbs it; removing that option would bring back false failures.

Legacy files stay in place. `.env.example`, `scripts/init_env.py` and `.dockerignore` were replaced, so the legacy stack
can only be built from `24f69cc`.

## Deferred to Phase 2
- products.py comment still refers to the old docs/architecture.md path (FREEZE-07).
- Pre-implementation engineering reviews listed under Review handover (FREEZE-05).

## Claude Code task-report template
Task, approved ADR/REQ IDs, scope and forbidden changes, baseline commit, files changed, exact commands and env/test project ownership, expected/actual results with pass/fail/skip, artifacts (redacted), deviations and unresolved risks, rollback guidance, requested decisions, Git status; no secrets/private collection records. Frank decides acceptance. 

## Review handover
Original review found 21 documentation findings (9 P1, 10 P2, 2 P3); A–E approval resolves decision-level questions, not every detailed contract or test. Do not mark all findings closed without evidence. Before relevant Phase 2/3 slices, review exact DDL/naming/indexes, global lock graph, DTO/OpenAPI/preview transport, session state/crash handling, CSV version/escaping and parser caps, Host/Origin missing/null policy, restore switch/rollback mechanics, tool pins and coverage/benchmark definitions. Exact case-level RTM is completed incrementally per E-03. Preserve original A11 including renamed stale Docker directories; no new cleanup. No application test performed.

## Engineering documents
DOCUMENTATION-REFACTOR-01 adopts the three V3.0 engineering documents through [AGENTS.md](../AGENTS.md). Batch 1/2 acceptance evidence, superseded guidance and legacy security reports are in [docs/archive/](archive/). Batch 3 was accepted later (ACC-04). Starting M2.09 requires separate authorization.

## Authorization boundary
Further commits, pushes or tags need Frank's authorization. Freeze approval does not authorize Phase 2, code, schema, real-data or destructive changes; dependencies follow [Workflow V3.0 §8](AI_COLLABORATIVE_ENGINEERING_WORKFLOW_V3.0.md#8-依賴資料與安全).
