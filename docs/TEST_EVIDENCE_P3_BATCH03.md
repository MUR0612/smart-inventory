# Test evidence — Phase 3 Batch 03, Frontend Foundation

Supplement to [TEST_EVIDENCE.md](TEST_EVIDENCE.md), written by hand on 2026-12-24 (D36). **This is not a full verification:** `scripts/verify_batch.py`
did not run (its new frontend steps ran one by one), and the backup and restore drills, the restore above 2 GiB and the benchmark stay in Batch 05 (D34).
Implementer evidence on one Windows computer; synthetic data and drawn pictures only. Baseline `2de4fa4`. Accepted as PASS WITH FINDINGS (D37); the fixes that Codex has not seen are verified with Batch 04 (D39).

## What ran

| Check | Result | Evidence (git-ignored folder `test-evidence/`) |
|---|---|---|
| Lint (ESLint, no warning allowed), type check, `api:check` | PASS | `batch-03/frontend-final.log` |
| Unit, component and API client tests | 77 passed, 0 failed; 82 at the closeout, with 5 carried over from the removed tests of the old page (D40) | `batch-03/frontend-final.log`, `batch-03/closeout.log` |
| Production build | PASS: 120 kB of script and 5 kB of styles (gzip) | `batch-03/frontend-final.log` |
| `npm audit` (runtime and development packages) | 0 known vulnerabilities | `batch-03/frontend-final.log` |
| Browser tests against the real image and MySQL | 49 passed: 2 with an empty database, 44 with data (35 in Chrome, 9 of them again in Edge), 2 with the development server, 1 with the database stopped | `0cb0751d`, `batch-03/browser-final.log` |
| Repository protection (build context and image) | PASS | `batch-03/repo-protection.log` |
| Secret scan of the tree | PASS | `batch-03/secret-scan.log` |
| Backend: lint, format, pytest | 916 passed (602 + 314), 0 failed | `a0fc35f3`, `batch-03/regress.log` |
| Host checks: ports, networks, hardening, secrets, outage, shutdown, logs | 13 of 13 passed | `batch-03/regress.log` |
| Full `verify_batch.py`, drills, benchmark, secret scan of the history | NOT RUN | |

The browser rows are of the final code, tree fingerprint `c6bd4010…` (documents are part of the fingerprint and changed afterwards). After the frontend, protection and secret rows
one line of `frontend/e2e/fixtures.ts` changed; lint, type check and the browser tests ran again. The backend rows ran before the
review fixes; those changed only the frontend and one option of the clean-up in `scripts/run_tests.py`, whose default path was run once afterwards.
An earlier run of the browser tests found a real defect that the unit tests had missed: the search brought back filters that had been cleared. It is fixed and has a test.

"Real" means: the production image `app` with MySQL 8.4 in a disposable Compose project, data entered through the API, and a real browser.
Simulated, and only there: delayed, aborted and failed requests of single browser tests, the states on `/dev/states` (development server only, not in the
image), and the server in the unit tests. No success of a simulated API is counted as integration.

## Real integration

| Read | Shown on | Checked |
|---|---|---|
| `GET /system/version`, `/system/health` | Settings | versions, ready, and "not ready" with the database stopped |
| `GET /overview?include_distributions=true` | Overview | figures and the scale distribution equal the API answer, null group as "unknown"; empty database |
| `GET /models` | Overview (recent), Collection | search, car brand, tuning brand, sorting, pages, both views, reload |
| `GET /models/{id}` | preview, full page | fields, notes as literal text, 404 |
| `GET /models/{id}/cover?v=<digest>` | cards, preview, full page | picture decoded; plate when there is none or it cannot be read |
| `GET /tuners`, `/car-brands` | filters | the choice filters on the server |
| `GET /car-brands`, `/manufacturers`, `/tags`, `/countries` | Catalog | lists, empty list |
| `GET /imports/template` | (test only) | a file can be saved under the CSP |

**Not integrated:** no page writes yet. `write()`, the conflict and the unknown outcome are tested in unit tests and on `/dev/states`, not against the server.

## Cases

| Case | Status | Based on | Missing |
|---|---|---|---|
| TC-ARC-002, TC-ARC-008 | PASS | e2e: routes from the menu, reload, unknown page, unknown API path stays 404 JSON | |
| TC-ARC-005 | PARTIAL | e2e: no request to another origin on any page (one host of the antivirus excepted, see below) | a run with the network of the computer switched off |
| TC-ARC-006 | PASS | `npm ci` in the image build, exact versions and hashes checked by `verify_batch.unpinned_frontend` | |
| TC-ARC-015 | PARTIAL | licences of the direct dependencies in DECISIONS P3-14; `npm audit` clean | indirect packages one by one |
| TC-ARC-016 | PASS | `check-repo-protection.sh`: allow-list, canaries, no sources, source maps or Node.js in the image | |
| TC-UI-001, 002, 003 | PASS | e2e in Chrome and Edge | |
| TC-UI-005, 006, 007 | PARTIAL | e2e for Collection | the other workspaces and filters (Batch 04) |
| TC-UI-018 | PARTIAL | four regions are read and shown | editing, message for entries in use |
| TC-UI-022 | PASS | e2e | |
| TC-UI-023 | PASS | e2e: loading, empty, no match and failure look different | |
| TC-UI-024, 025 | PARTIAL | network failure real; validation, conflict, unknown and double submit in unit tests and on `/dev/states` | real forms (Batch 04) |
| TC-UI-026 | PARTIAL | tokens taken from the prototype; compared by eye with four of its screenshots | owner's visual gate (Batch 05) |
| TC-UI-027 | PASS | no sideways scrolling at 320, 390, 768, 1280 and 1920 px in three languages | |
| TC-UI-028 | PARTIAL | Chrome; core in Edge, also Chromium | full workflow, Firefox, WebKit |
| TC-L10N-001, 002, 003, 005, 006, 007 | PASS | unit and e2e | |
| TC-L10N-009 | PARTIAL | long names and three languages at five widths | the workspaces of Batch 04 |
| TC-L10N-010 | PARTIAL | system fonts only, nothing is shipped or loaded | other computers |
| TC-L10N-011, 012, 013, 015, 016 | PASS | e2e with the keyboard | |
| TC-L10N-014 | PARTIAL | unit tests of the shared field and summary | real forms |
| TC-L10N-017, 021 | PARTIAL | axe (WCAG 2.2 A and AA, with contrast), 8 pages, menu and preview, both themes: no violation | pages of Batch 04 |
| TC-L10N-020 | PARTIAL | 320 px | 200 % zoom by hand |
| AC-02-4 (page part) | PARTIAL | unknown group in the real page in zh-TW; the texts of the other languages in unit tests | the real page in en and ja |
| AC-02-6 (page part) | PASS | e2e with a real empty database | |
| All other TC-UI, TC-L10N, AC-UI, AC-01-17, AC-01-24 | NOT RUN | | Batch 04 |

## Limits

- **Antivirus:** Kaspersky on this computer adds a script of its own (`*.kis.v2.scr.kaspersky-labs.com`) to every HTTP page on its way to the browser. DCMS does not send
  it: the answer of the server and the image contain no such address. The browser tests ignore exactly this host and fail on any other. So the browser runs are not a
  proof of a completely offline page on this computer.
- No screen reader, no forced colours, no reduced-motion test, no phone, no real photo.
- Screenshots: `test-evidence/0cb0751d/frontend/screenshots/`.

## Review

Codex reviewed the diff once and re-reviewed the fixes once, read-only (gpt-6.2-sol). Its verdict was FAIL both times; the last fixes followed the re-review, were
tested by the implementer and **have not been seen by Codex**. Findings and dispositions: [DECISIONS.md](DECISIONS.md) P3-14.
