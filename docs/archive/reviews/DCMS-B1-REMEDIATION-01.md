# DCMS-B1-REMEDIATION-01 — remediation report

Date: 2026-12-22. Implementer: Claude Code. Baseline `24f69cc`, branch `dcms/batch-1-core-foundation`, uncommitted.
**This is implementer evidence. It does not accept Batch 1.** Next: independent re-review (Codex), then Frank decides.

## 1. Result per fix

| Fix | Finding | Result |
|---|---|---|
| B1-FIX-01 | F-1, F-4 | AMD-03 (number was unused) records the complete catalog lists as `{items, total}`; `/models` stays paginated. API_SPEC, DECISIONS, contract and DESIGN_BRIEF (countries read-only) updated; UI impact now described the same way. No code change. |
| B1-FIX-02 | IR-01, PF-03 | `.dockerignore` names each migration instead of `*.sql`. The check puts 5 synthetic SQL files into the real folder, runs the normal `docker compose build app`, inspects the image, and removes only what it created. A unit test fails if a migration lacks its line. |
| B1-FIX-03 | IR-02 | The tag-deletion count conflict now returns `current_updated_at` and `current_model_count`, read under the tag lock. The other catalog stale paths already returned `current_updated_at`. |
| B1-FIX-04 | F-2, F-6 | TC-DB-004 starts from a complete installation. Similar creates: a forced interleaving that observes the second request waiting on the maker lock, plus 10 rounds. New regression test for the second read in tag deletion. |
| B1-FIX-05 | F-5, IR-03 | `scripts/verify_batch.py` binds all results to a tree fingerprint; `make_evidence.py` regenerates TEST_EVIDENCE.md; the Gitleaks control now tells a finding (42) from a failed scanner (3); `audit_deps.py` records licences and advisories. |
| B1-FIX-06 | IR-04 | [BATCH1_ACCEPTANCE_SOURCES.md](../contracts/BATCH1_ACCEPTANCE_SOURCES.md): the Batch 1 authorization and CP approval were found in the session logs. Gaps G-1 to G-4 remain. |

## 2. Verification

Tree fingerprint `216c43e4f9f9602bfe48157e8f079a62472edb623d3789b623ed42b786f63425`, 212 files, unchanged during the run.
Evidence: `test-evidence/verify-376b8cf1/` (commands, exit codes, logs, manifest) and `test-evidence/6dbf6606/` (JUnit, coverage).

- Clean install without cache, full suite (575 pytest, 0 failed or skipped; lint; 15 host checks), repository protection,
  Gitleaks on the tree and on 5 commits, scanner-unavailable control, dependency audit: all as expected.
- Coverage: backend 96.3 %, services 99.8 %, identity 100 %. Golden Vectors unchanged and passing.

Mutation checks, on a throw-away clone (`test-evidence/remediation-01/mutation/`):

| Removed protection | Caught by |
|---|---|
| M1 exclusive maker lock made shared | both similar-create tests |
| M2 readiness ignores an unfinished migration | TC-DB-004 test |
| M3 second read of tag links | new tag-deletion test |
| M4 `current_updated_at` missing from the conflict | two tests |
| M5 `.dockerignore` back to `*.sql` | repository protection check, including the built image |

## 3. RTM

114 PASS, 21 PARTIAL, 203 NOT RUN of 338. No unexecuted case is marked PASS.

- PASS: TC-DB-004, TC-SEC-001 to 005.
- PARTIAL: TC-CAT-010 (no dialog yet), TC-ARC-006 (no frontend lockfile), TC-ARC-007 (re-review open), TC-ARC-015 (images,
  OS packages and frontend tooling not reviewed), TC-GATE-003 (architecture review open), TC-GATE-004 (G-4),
  TC-GATE-005 (G-3).
- NOT RUN in DB, API and CRUD: none. My judgment, to be checked: the NOT RUN cases in ID (022), CON, CAT (011), SEC and
  ARC (005, 008, 016) need frontend, preorder, import/export or backup features of later batches.
- `adr-rtm.json`: 51 of 143 ADRs have no executed case in their candidate range. Most belong to later work; not judged
  one by one.

## 4. Open items

- **Frank to decide:** G-1 no Phase 2 Development Plan found; G-2 no written architect review of the contract; G-3 critical
  branches undefined; G-4 no exact ADR-to-case links. Batch 1 has no proof that these are not mandatory.
- Deferred: F-3 metadata lock wait before migration 003 (noted in PROGRESS.md); `keep_wishlist` for M2.05; performance,
  browser and later-feature tests.
- Limits: one Windows machine; "no advisory found" is not "no vulnerability"; OSV and GitHub do not list the PyMySQL
  advisory that upstream cites; container images not scanned; database server identity not verified; no login.
- For the re-review: Codex could not reach Docker in its sandbox last time. Without it, only the recorded logs can be read.
- To locate sources I read this project's local Claude logs and one Codex session log; copies are in the git-ignored
  `test-evidence/remediation-01/sources/`.

## 5. Changes and Git state

Changed in this remediation: `.dockerignore`, `compose.test.yaml`, `README.md`, `backend/app/services/catalog.py`,
`backend/requirements/runtime.in` (comment), `pyproject.toml` (lint list), `scripts/check-repo-protection.sh`,
`scripts/secret-scan.sh`, new `scripts/{audit_deps,verify_batch,make_evidence}.py`, tests (`test_catalog`,
`test_concurrency`, `test_migrations`, `test_architecture`), docs (API_SPEC, DECISIONS, DESIGN_BRIEF, PROGRESS,
TEST_EVIDENCE, contract, acceptance sources, this report). No new dependency.

Git: 12 modified tracked files, untracked deliverables, nothing staged; HEAD still `24f69cc`. No commit, push, merge, tag,
stash or M2.05 work. No real data or private backup used. Docker volumes: 36 before and after; no test containers or images
left.
