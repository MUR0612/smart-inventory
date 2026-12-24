# Test evidence — Phase 3 Batch 04, Frontend Workspaces

Supplement to [TEST_EVIDENCE.md](TEST_EVIDENCE.md), written by hand on 2026-12-24 (D41). **Not a full verification:** `scripts/verify_batch.py`, the backup and
restore drills, the restore above 2 GiB and the benchmark stay in Batch 05 (D34). Implementer evidence on one Windows computer; synthetic data and drawn
pictures only. Baseline `853868b`. Accepted by the owner as PASS WITH FINDINGS (D42) after this file was written; committed locally (D43).

## What ran

| Check | Result | Evidence (git-ignored folder `test-evidence/`) |
|---|---|---|
| Type check, ESLint (no warning allowed) | PASS | `batch-04/lint.log` |
| `api:check` (generated types against the OpenAPI snapshot) | PASS | `batch-04/api-check.log` |
| Unit, component and API client tests (**simulated server**) | 173 passed, 0 failed (82 before this batch) | `batch-04/unit.log` |
| Browser tests against the image, FastAPI and MySQL (**real**) | 115 passed, 0 failed: 2 empty database, 44 shell and reading, 2 development server, 7 catalog, 53 items, 6 import and export, 1 database stopped; 93 in Chrome, 22 in Edge | `batch-04/e2e-final.log`, `59deee7d` |
| Production build | PASS, part of the image build of every browser run | same |
| `npm audit` | 0 known vulnerabilities | `batch-04/npm-audit.log` |
| Backend: lint, format, pytest | 916 passed (602 + 314), 0 failed; no backend file changed | `batch-04/regress.log` |
| Host checks: ports, networks, hardening, secrets, outage, shutdown, logs | passed | `batch-04/regress.log` |
| Repository protection, secret scan of the tree | PASS | `batch-04/repo-protection.log`, `batch-04/secret-scan.log` |
| Full `verify_batch.py`, drills, benchmark, secret scan of the history | NOT RUN | |

Browser runs in order: `c5e34f9d` FAILED, `5c237d9d` FAILED, `2eb4e615` FAILED (1 test step), `9816db2a` PASSED (113), `ae854898` FAILED (1 test selector, after the last fixes), `59deee7d` PASSED on the final code. The failures of the
first run showed real defects as well (going back could leave DCMS, targets below 24 px, a doubled message during an outage); the later ones were mistakes in tests.

"Real" means: the production image with MySQL 8.4 in a disposable Compose project and a real browser. **Fault injection in real runs:** the test lets the server
store the write and damages only the answer on its way back. The rows marked "unit" use a simulated server and are not counted as integration.

## Batch 04-C (2026-12-24): final code of this batch

The table above describes the code before Batch 04-C. These results count for the present code (fingerprint of 92 files: `batch-04c/final.sha256`, SHA-256 `4f5a6f9059372b6e…`).

| Check | Result | Evidence |
|---|---|---|
| Unit, component and API client tests (simulated server) | 370 passed, 0 failed | `batch-04c/unit.log` |
| Browser tests (real image, FastAPI, MySQL) | **119 passed, 0 failed**: 2 empty, 44 app, 2 development server, 7 catalog, 55 items, 8 import and export, 1 outage; 97 in Chrome, 22 in Edge | `batch-04c/browser.log`, `82b82890` |
| Type check, ESLint, `api:check`, production build, `npm audit`, repository protection, secret scan | PASS | `batch-04c/` |
| Backend tests | NOT RUN again; no backend, contract, schema or package file changed | |

The first browser run, `5c1aece6`, **FAILED**: 9 failed, 1 did not run. One failure was a mistake in the new test (it looked for the oldest of 101 items on the first page). The other eight were timeouts of whole tests
that passed unchanged in the second run; the computer was under load at that time, the exact cause is not proven. The application code was the same in both runs.

New against the real server: an import of a changed and a new item with the same name while another item is deleted during the check, with 101 items; an import whose item was changed again stays blocked; a second
tab is blocked; a purchase answered with a bad time or with damaged refusal details. In all of them one request was sent and nothing was counted twice.

## Writes against the real server

| Flow | Checked in the browser and then in the database through the API |
|---|---|
| Item: add, add another, edit, delete | only changed fields are sent; leading zeros stay; hidden fields untouched |
| Duplicates | exact is refused; similar needs a comparison, bound to that report |
| Quantities, purchase, pre-order, arrival in parts, cancel, wish | figures before and after; more than what is open is refused |
| Merge, customize | preview, confirmation, chosen photo; an old preview is refused, a fresh one goes through and keeps the change from elsewhere |
| Cover: add, replace, remove, retry alone | nothing in the browser storage |
| Catalog: car brands, manufacturers, tags | add, edit, delete, in use, conflict, lost answer |
| Import: five steps, skip, snapshot, incremental, stale preview, lost answer | quantities after each; one commit request |
| Export: XLSX, CSV, JSON, filtered | whole result, and the CSV back into a preview |

### Unknown outcomes (B03-01)

A purchase that MySQL has stored, with ten kinds of damaged answer: lost connection, no JSON, a page of a proxy, a refusal without a code, a gateway that promises "not
committed", a code that DCMS does not have, a success that is not an item, an item that is cut short, a refusal of another route, an empty success. Each time: one request, the
result is called unknown, the button stays closed after closing and opening the dialog, reading shows the stored state, and the database has one purchase. The same with
a lost answer for a new item, a merge, a photo, a catalog entry and an import.

## Cases

| Case | Status | Based on | Missing |
|---|---|---|---|
| TC-UI-004 to 018 | PASS | e2e | |
| TC-UI-019 | PASS | e2e; rows with errors and 10,000 rows in unit tests | |
| TC-UI-020, 021 | PASS | e2e | |
| TC-UI-024, 025 | PASS | e2e with real conflicts and fault injection | |
| TC-UI-026 | PARTIAL | compared by eye with the prototype | owner's visual gate (Batch 05) |
| TC-UI-028 | PARTIAL | Chrome; core in Edge | Firefox, WebKit |
| TC-UI-001 to 003, 022, 023, 027 | PASS | e2e, repeated from Batch 03 | |
| TC-L10N-004, 014 | PASS | e2e: input stays when the language changes; summary leads to each field | |
| TC-L10N-008 | PASS | types and export codes come from the contract; e2e in three languages | |
| TC-L10N-009, 018 | PARTIAL | long names in all new pages, two themes and densities; states have a sign and a text | every state by eye |
| TC-L10N-017, 021 | PARTIAL | axe (WCAG 2.2 A and AA) on the pages, no violation | dialogs in every state |
| TC-L10N-010, 020 | PARTIAL | as in Batch 03 | other computers; 200 % zoom by hand |
| TC-L10N-019, 022 | NOT RUN | | reduced motion, screen reader (Batch 05) |
| AC-UI-1, 2, 3, 5 | PASS | e2e | |
| AC-UI-4 | PASS | e2e with a delayed answer | |
| AC-UI-6 | PARTIAL | the mark falls back to letters; there is no logo file yet | licensed logos |
| AC-UI-7 | PASS | e2e and axe; pressed state and text besides the colour | |
| AC-UI-8 | PARTIAL | no request to another origin (antivirus host excepted) | a run without network |
| AC-UI-9, 10, 13, 14 | PASS | unit; several tuning brands also in e2e | |
| AC-UI-11 | PARTIAL | unit: candidates and pins that no longer exist | a real `switch` with the page open |
| AC-UI-12 | PASS | texts of the three languages; the type check fails when one is missing | |
| AC-UI-15 | PARTIAL | e2e for steps, strategy, stale and consumed session; unit for expiry | the limit of four sessions; apply_changes in the browser |
| AC-UI-16 | PARTIAL | e2e for filtered exports; unit for the warning | a real export that cannot be imported again |
| AC-01-7 | PASS | e2e: photo stored, answer lost, one request | |
| AC-01-11 (page part) | PASS | the export page shows the notice | |
| AC-01-17, AC-01-24 | PASS | e2e | |
| AC-02-7, 8, 14 | PASS | e2e with the database stopped; empty database; one request to the overview | records with nothing owned only in unit tests |
| TC-EXP-002, 004 (page part) | PASS | e2e | |

The case list of the Batch 03 file stays valid for everything that is not named here.

## Limits

- **After a page reload an unknown result is forgotten.** Every page asks before a reload while an import is unresolved; no collection data may be kept in the browser. An item or
  catalog entry shows its present state after a reload anyway.
- An import without an answer is judged by the present data, not by the result of the transaction. If another client creates exactly the same items with the same quantities in that time, they count as the import; the page then
  still says not to import the file again.
- If the import was really not stored, or the items were changed again, importing stays blocked until the page is reloaded. Another browser or computer is not blocked.
- The check asks for every row on its own. How long that takes for 10,000 rows was not measured.
- The antivirus of this computer adds a script to HTTP pages, see [TEST_EVIDENCE_P3_BATCH03.md](TEST_EVIDENCE_P3_BATCH03.md).
- No screen reader, no Firefox or WebKit, no phone, no real photo, no licensed logos or fonts.
- The upload of an import file can answer `400 INVALID_FORMAT`, which the OpenAPI document does not name for that route. The page accepts it; correcting the document needs its own decision.
- Screenshots: `test-evidence/59deee7d/frontend/screenshots/`.

## Review

Codex wrote two parts of the frontend under fixed file ownership (Catalog and Settings; Import and Export). Codex then reviewed the whole batch once and the fixes once, read-only
(gpt-6.2-sol, high). A third read-only review, approved by the owner, covered the last four fixes. **All three verdicts are FAIL and stay on record.** B04-11 and B04-12 are closed;
B04-01, B04-05 and the new B04-13 were repaired in Batch 04-C. Its cross-review of the import part was a FAIL too; the corrections after it have not been reviewed again. The review of the two parts that Codex wrote is not fully independent. Findings: [DECISIONS.md](DECISIONS.md) P3-15.
