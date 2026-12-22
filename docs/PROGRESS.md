# DCMS — Progress and handover
Date: 2026-12-22. Specification: **DCMS V1.0 Specification**. Phase 1F.5.4 completed; Phase 1F.5.5 freeze approved and **sealed** by the commit that records this line (commit and push authorized by Frank; no tag). Phase 2 Batch 1 test results: TEST_EVIDENCE.md.

| Phase | State |
|---|---|
| 0 | Completed owner-reported inventory |
| 1A | Formally closed by Frank, including final Git evidence |
| 1B–1D | Design decisions approved; not implementation evidence |
| 1E | Design brief/interaction approvals; visual concept and production assets not yet approved |
| 1F.1–1F.3 | Decisions approved (108–143), 1F.3 sealed at decision level |
| 1F.4 | Nine Markdown documentation drafts generated and reviewed |
| 1F.5 | 1F.5.1–.2 review completed; 1F.5.3 A–E approved; 1F.5.4 completed and approved; 1F.5.5 freeze approved and sealed in Git |
| 2 | Batch 1 (M2.01–M2.04) accepted and closed; Batch 2 (M2.05–M2.07) accepted and closed; M2.08 and later not authorized |
| 3–6 | Not started here; separate task approvals and verification gates |

## Phase 1A evidence (reported by Claude Code and confirmed by Frank)
Repo MUR0612/smart-inventory (private). Final main local and remote d37563cc3d6b4905628ab0688ac44f9f01dd2898, ahead/behind 0/0, clean; 4 commits; Gitleaks worktree/main/all refs exits 0. A11 annex already committed; no extra commit/push in final Git verification. Prior legacy validation verified Compose, migration, health, smoke/units/integration/fault/upgrade with isolated data; front-end D1 blank due CSS active/hidden mismatch, D2 contrast; accepted no repair, new frontend replaces. Reported 36+30 backend units, 2 frontend, 17 smoke, 29 integration/fault, 24+24 upgrade/smoke checks. These are legacy reported counts, not new DCMS pass results. Staff UI/K8s deployment not verified.
 
Security closeout: legacy refs/reflog objects removed without bundle; exact old Compose MySQL volume removed; confirmed project image cleanup; ignore/build allowlist and canary test; localhost defaults; GCP deletion/API key revoke/password non-reuse owner-confirmed only. Unexpected local Kubernetes remnants were discovered. **Important deviation:** entire old local cluster reset during enablement, beyond authorized namespace-only cleanup. Physical erasure of etcd/disk not proven; other copies outside repository not examined. Do not run more cleanup in this package. Preserve original reports unchanged: DCMS_BASELINE_REPORT.md, DCMS_SECURITY_CLOSEOUT.md, DCMS_FINAL_SECURITY_REPORT.md incl A11. No claim independent verification of local Git or cloud.
 
## Phase 1F.5.4 — completed (approved by Frank)
Nine specification documents synchronized into docs/. Legacy architecture document renamed to LEGACY_ARCHITECTURE.md; DCMS_PHASE_1.md marked Superseded. Consistency amendments to DATA_MODEL, API_SPEC and TEST_PLAN accepted (FREEZE-04). Document checks only; all 338 planned scenarios remain NOT RUN.

## Phase 1F.5.5 — freeze approved and sealed
The nine repository documents are the authoritative source (FREEZE-01). The original and Reconciled ZIP packages are historical records only (FREEZE-03). Frank authorized the sealing commit and push; no tag was authorized; no force push. Claude Design conceptual work follows the brief after authorization; Phase 2 core tasks are specified separately, with phase gates maintained.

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

Contract: [contracts/BATCH2_CONTRACT.md](contracts/BATCH2_CONTRACT.md); traceability:
[contracts/BATCH2_TRACEABILITY.md](contracts/BATCH2_TRACEABILITY.md). Implementer evidence: `verify-28aaa0f2` passed,
171 PASS, 17 PARTIAL, 150 NOT RUN of 338. Codex review DCMS-B2-IR-01 ended in FAIL with five findings (one P1, two P2, two P3); all were fixed
and closed by a targeted re-review: **PASS**, no new defect. The acceptance rests on this evidence; the tests were not
re-run and no further review was made for it. The Codex re-review did not run the Docker/MySQL tests, lock contention,
migrations or `verify_batch.py`.

Accepted by Frank and still open: ACC-01 B-2 and B-3; the unverified paths in BATCH2_TRACEABILITY §1; the formal TC-PERF
benchmark under TEST_PLAN conditions (not run); the preview confirmation binds content and is no proof of a human check.

No schema change and no migration 003. Not the TC-PERF benchmark: 10k query times are recorded in the contract only.

## Phase 2, Batch 1 — accepted and closed
Branch `dcms/batch-1-core-foundation` from `24f69cc`. The RTM in TEST_EVIDENCE.md is implementer-generated; IR-02 independently re-ran the tests (technical evidence). Accepted by Frank on 2026-12-22, which also closes M2.01 to M2.04 and the governance closeout.
Codex review DCMS-B1-IR-01 ended in FAIL; its findings were fixed in DCMS-B1-REMEDIATION-01. The re-review
[DCMS-B1-IR-02](reviews/DCMS-B1-IR-02.md) closed them and ran the tests independently, but ended in BLOCKED on G-1,
G-3 and G-4 and found TC-SEC-005 overstated. DCMS-B1-GOVERNANCE-CLOSEOUT-01 settled those under
[GOVERNANCE.md](GOVERNANCE.md): [closeout report](reviews/DCMS-B1-GOVERNANCE-CLOSEOUT-01.md). The governance closeout was reviewed read-only by Codex (DCMS-B1-RESUME-CLOSEOUT-01: FAIL on one P2 tiering error, ADR-130,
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

Contract (CP-1 to CP-8 approved by Frank): [contracts/BATCH1_CONTRACT.md](contracts/BATCH1_CONTRACT.md). Amendments AMD-01 to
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

## Authorization boundary
Further commits, pushes or tags need Frank's authorization. Freeze approval does not authorize Phase 2, code, schema, real-data or destructive changes; dependencies follow GOVERNANCE.md §2.
