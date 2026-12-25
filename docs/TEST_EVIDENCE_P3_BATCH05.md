# DCMS Phase 3 Batch 05 — Final Engineering Report

Written 2026-12-25 by the implementer (D44). Implementer evidence on one Windows computer; synthetic data and drawn pictures only.
**Not accepted. FA-10 is PENDING OWNER ACCEPTANCE.** Not a release.

Lead engineer as run: Claude Code with **Claude Sonnet 5.6** (the order names Opus 5.6 High; the session was set to Sonnet).

## A. Executive summary

- **Conclusion: FAIL for now, on one item.** Codex rates A1 (a page left open across a restore can write over data) as class A and still OPEN after the fix. The main case is closed; a narrower one is not. The one approved fix round is used.
- **Recommendation:** decide A1 first (section J). Everything else that could be run has passed, except the accepted Pillow advisory.
- Done: integration of the seven workspaces, the owner's detail-page layout, restore hardening, offline and restart check, restore above 2 GiB, read performance, scans, operating guide. Not done: write latency.

## B. Baseline

- Branch `dcms/batch-4-integration-acceptance`. Start HEAD `853868bb1c3476187de2fd67caf9c2bfec8b712d`.
- Batch 04 closing commit `1dccb3881b1f74fd0634f4e5ab1ab9957de0d020` (D43). Not pushed.
- Release candidate: that commit plus 15 uncommitted files, **tree fingerprint `9ba04f1d919788337fb3862dc1268d9634ca49a2f20c19356ce46f2f233e13db`** (410 files, `test-evidence/verify-c568cb6e/manifest.sha256`). This report and the progress update were written after that run; they are documents only.
- Changed: detail page (3 source files, 3 language files, 1 stylesheet), its browser test, `dcms_backup.py`, `run_tests.py`, `check-repo-protection.sh`, `.gitignore`, `README.md`, `DECISIONS.md`, `BATCH3_CONTRACT.md`. No change of API, schema, migration, backend or dependency.

## C. Batch execution

| Batch | Status | Done and evidence | Left |
|---|---|---|---|
| 05-A Baseline | DONE | Code matched the 92-file fingerprint of 04-C; secret scan; commit `1dccb38`; D42–D44 | — |
| 05-B Integration and UX | DONE with limits | Browser run of the final tree (123 tests); detail-page layout | Firefox, WebKit, screen reader, reduced motion, owner's visual check |
| 05-C Data safety | DONE with open item | Restore drills; stale write refused; scans; exclusion check | A1 remainder, B1 |
| 05-D Performance and offline | DONE with limits | Section F | write latency, TC-PERF-011 |
| 05-E Installation and documents | DONE | Chinese guide in README; commands run in an isolated installation | First installation on an empty computer not repeated |
| 05-F Verification | DONE | Sections D, E | Frontend coverage not measured |

## D. Final test evidence (`verify-c568cb6e`, 2026-12-24 15:43–16:04 UTC)

| Check | Result | Before (04-C) |
|---|---|---|
| Backend tests | 916 passed (602 + 314), real MySQL | 916 |
| Backend coverage | 97.1 % overall, services 97.4, identity 100, import/export 95.9 | 97.1 |
| Frontend unit and component tests (simulated server) | 370 passed | 370 |
| Browser tests (real image, FastAPI, MySQL; Chrome and Edge) | 123 passed, 0 failed | 119; the four more are the detail page |
| Type check, ESLint, `api:check`, production build, `npm audit` | PASS | PASS |
| Host checks and restore drills | PASS, now also: a write with the revision of before the restore is refused | — |
| Repository protection, secret scan of tree and history | PASS | history: not run |
| Python dependency audit | **FAIL**: only Pillow 13.0.0, GHSA-rr9w-vmjp-9cg9 (accepted, D33) | same |
| Tree unchanged during the run | PASS | — |
| **`verify_batch.py` as a whole** | **FAILED**, because of the audit step only | not run |
| Frontend coverage (approved: 80 %, core 90 %) | **NOT RUN**: no coverage provider installed, none added | never measured |

The first full run (`verify-a97a76f5`) ran the initial candidate and is **not** candidate evidence: files were changed while it ran.

### Isolated installation (the documented commands, project `dcms-accept`)

Build from cache 3 s; first start ready 28 s; restart ready 8 s with identical data; idle memory app 65 MiB, database 434 MiB. With both networks internal and no pull or build: no way out (`Network is unreachable`), reading, pictures, a write, search, XLSX/CSV/JSON export and backup worked. Restore and `switch` gave the data of the package; a write with a revision from before was refused; a truncated package was refused with the data unchanged. The first three starts of this script failed through mistakes in the script (missing `Accept` header, wrong field name, wrong query), not in DCMS.

Offline limits: tested inside the application container, not with the computer disconnected; the pages request no other origin (browser tests; antivirus host excepted) and the built files load nothing from outside. The first installation needs the network.

## E. Independent review and findings

One cross-review (Codex, gpt-6.2-sol, high, read-only): **FAIL**. One targeted check of the fixes (medium): A2, B2, B3, C1 CLOSED; **A1 OPEN**. Both stay on record. No second review.

| ID | Class | Finding | State |
|---|---|---|---|
| A1 | A | A page left open across `switch` can write over or delete data | **OPEN (remainder)** |
| A2 | A | The new browser tests opened a route that does not exist | CLOSED; the tests passed in both runs after the correction |
| A3 | A | Evidence did not close the gates | Answered by this report; open parts are listed as such. Not checked again by Codex |
| B1 | B | A tag or catalog ID given out again can change what an open form means | OPEN |
| B2 | B | Default JSON export name not ignored by Git | CLOSED |
| B3 | B | "More" list could leave a narrow window | CLOSED; browser test at 390 and 320 px |
| B4 | B | Batch 02 text claims a live restore drill for customize | OPEN (wording recorded in P3-16) |
| B5 | B | Frontend coverage thresholds never measured | OPEN (implementer's addition from A3) |
| C1 | C | A stored "—" counted as empty | CLOSED |
| C2 | C | A revision near the column limit (altered data only) makes a restore fail; data unchanged | OPEN |
| C3 | C | Batch 04 gap: a row that was not selected in the import check | OPEN |

**A1 remainder.** `restore` now raises the revision of every item it loads. An item created *after* the backup is not in the package; the restored volume can give its ID out again, with revision 1. A page that still shows the old item could then change or delete the new one. It needs: no reload after `switch` (which the program asks for), an item made after the backup, a new item made on the restored data with the same ID, and then a send from the old page.
Root cause: a write names only ID and revision, not which database it read.
Proposed fix, not implemented: also move the item ID counter of the new volume forward by a random step (`dcms_backup.py`, about five lines, plus one drill line that now expects the ID to be reused). Alternative: a database token in the API (contract change).
The implementer would rate the remainder B. That is an opinion, not a ruling.

## F. Performance and resources

Windows 11, AMD (family 25 model 68), 12 logical CPUs, 16 GB, Docker 28.5.1; application and database limited to 2 CPUs and 2 GiB each; MySQL 8.4.13, Python 3.12.16; 10,000 synthetic items (seed 20261223). Candidate tree. Logs: `test-evidence/batch-05/`. **`benchmark.py` did not finish in any run**, so there is no `result.json` (the one in `test-evidence/benchmark-956fd206` is from 2026-12-23 and older code).

| Measure | Target | Result |
|---|---|---|
| List pages, p95 (worst of them) | 300 ms | 126 ms |
| Search and filters, p95 (worst) | 500 ms | 63 ms or less |
| Overview with distributions, p95 | 500 ms | 110 ms |
| List and search with lost table statistics, p95 (worst) | as above | 124 ms |
| Five sessions, p95 | none | 216 ms, no error |
| Import preview / commit, 10,000 rows, 3 runs | 60 s / 60 s | 3.1–3.7 s / 7.2–8.4 s |
| Export CSV, XLSX, JSON | 30 s | 1.2–4.1 s |
| Garage page with 50 covers, p95 | none | 877 ms |
| One cover / upload of a 12 megapixel PNG, p95 | none | 27 ms / 782 ms |
| **Writes (create, edit, quantities, merge, delete), p95** | 500 ms | **NOT MEASURED** |
| Memory and CPU under load, database size | none | NOT RECORDED in these runs |
| Start until ready: first / restart | none | 28 s / 8 s |
| Idle memory: application / database | none | 65 MiB / 434 MiB |

**Restore above 2 GiB** (`measure_covers.py`, 6,500 covers, AC-01-16): backup 347 s, restore 1,091 s, switch 19 s; the program never used more than 29 MiB (bound 200); peak additional disk 3.3 GiB (backup) and 7.3 GiB (restore). The dump was above 2 GiB and every row and picture digest was the same afterwards (both assertions passed). The script then stopped on its own last check (it asked for the cover of an item that has none), so the dump size and `result.json` were not written. The refusal above 12 GiB stays tested with a lowered limit only.

TC-PERF-012 stays PARTIAL (plans not written out). AC-03-18: reads and exports met, not closed. TC-PERF-011 (50,000 items) not run.

## G. Acceptance matrix

| ID | Area | Result | Evidence or limit |
|---|---|---|---|
| FA-01 | V1.0 functions complete | PASS | Seven workspaces; browser tests |
| FA-02 | Integration and real browser | PASS WITH FINDINGS | 123 tests; Chrome and Edge only |
| FA-03 | Data safety and security | **FAIL** | A1 remainder; B1; Pillow and image findings |
| FA-04 | Real backup and restore | PASS | Drills, isolated installation, restore above 2 GiB |
| FA-05 | Performance and resources | PARTIAL | Section F |
| FA-06 | Offline after installation | PASS | Isolated installation, limits above |
| FA-07 | Languages, themes, density, accessibility | PARTIAL | axe and keyboard in tests; no screen reader, reduced motion, 200 % zoom |
| FA-08 | Documents | PASS | README, Chinese guide; commands run |
| FA-09 | Candidate and evidence traceable | PASS | Fingerprint above |
| FA-10 | Owner's own use and acceptance | **PENDING OWNER ACCEPTANCE** | Section H |

### Security state

Gitleaks 8.28.0 (tree and full history): no finding, the planted token was found. `npm audit`: 0. Python: Pillow only. Images with Trivy 0.68.1 on 2026-12-25 (`test-evidence/image-scan-batch05/`); no Critical or High that Batch 02 did not have.

| Component | Finding | Reachable | Fix available | Local use | External release | Disposition |
|---|---|---|---|---|---|---|
| Pillow 13.0.0 | GHSA-rr9w-vmjp-9cg9, moderate | Not by DCMS: no ImageMath, only JPEG, PNG, WebP | None listed | Low | Recheck | Accepted (D33) |
| App image, Debian packages | 0 Critical, 53 High, 80 Medium | Not analysed one by one; port on 127.0.0.1 only, no capabilities, read-only | None for the High ones | Low (implementer's view) | Blocks (ACC-01 B-3) | Watch base image |
| App image, `pip` of the base image | 5 Medium, 1 Low | Not used while DCMS runs | Yes, newer `pip` | Very low | Update then | Not changed |
| MySQL 8.4.13.1, `gosu` and `certifi` | 2 Critical, 42 High, all with fixed versions upstream | Bundled tools, not the server; database has no published port and no way out | Only with a newer image | Low | Blocks | Accepted (D33) until the next image |

## H. Owner acceptance guide (20–30 minutes, synthetic data only)

Run in PowerShell in `D:\smart-inventory`, with Docker Desktop started. This uses its own project `dcms-accept`, port 8090 and its own volume; it does not touch a `dcms` installation.

```powershell
New-Item -ItemType Directory D:\dcms-accept
python scripts/init_env.py --env-file D:\dcms-accept\accept.env --host-port 8090
function dc { docker compose -p dcms-accept --env-file D:\dcms-accept\accept.env -f compose.yaml @args }
dc build app
dc run --rm migrate
dc up -d --wait
```

Open <http://127.0.0.1:8090/>. It is the test environment when the address has port 8090 and the collection is empty at first. Enter invented data only.

1. **基礎資料** (3 min): add a car brand, a manufacturer, a tag.
2. **我的收藏** (6 min): add an item with 2 owned; add the same again (refused) and a similar one (comparison); search, filter, sort; table and garage view; open the preview, then the full page: three figures first, "更多", "顯示 N 個空欄位".
3. **Photo** (3 min): add, replace, remove a cover with a picture you drew.
4. **願望清單, 預購管理** (4 min): add a wish; buy it and keep the wish; make a pre-order of 3; receive 1; cancel 1.
5. **收藏總覽** (1 min): the totals match what you did.
6. **匯入與匯出** (5 min): export XLSX and CSV; export with a filter; import the CSV, look at the preview, then leave without committing (or commit and check the figures).
7. **系統設定** (3 min): three languages, two themes, two densities; move with Tab only for a moment.
8. **Backup, restore, restart** (5 min):

```powershell
$t = "scripts/dcms_backup.py", "--env-file", "D:\dcms-accept\accept.env", "--project", "dcms-accept"
python @t backup --output D:\dcms-accept\backups
# change or delete one item in the browser, then:
python @t restore --input (Get-ChildItem D:\dcms-accept\backups\*.zip | Sort-Object LastWriteTime | Select-Object -First 1).FullName --output D:\dcms-accept\backups
python @t switch <the volume name that restore printed> --confirm
# reload the page: the change is gone
dc stop
dc up -d --wait      # the data is still there
dc stop
```

The first package of the folder is the one you made; `restore` adds a safety backup of its own. To remove the test environment afterwards (only this one):
`dc down`, then `docker volume ls` and `docker volume rm` for the names that start with `dcms-accept_`, and delete `D:\dcms-accept`.

## I. Budget and cooperation

| Item | Used | Limit |
|---|---:|---:|
| Engineering time | about 111 min (23:03 to 00:54, 2026-12-24/25) | 120 min |
| Full verification starts | 2 | 2 |
| Independent cross-review | 1 | 1 |
| Targeted check | 1 | 1 |
| Fix round | 1 | 1 |
| Joint diagnosis | 0 | 1 |

- **Circuit breaker:** the fix round is used up with A1 open in part. No further code change to the product was made.
- Codex: read-only review and one check of the fixes. It wrote no file.
- Repeated runs that are not full verifications: the isolated installation script (4 starts, 3 stopped by script mistakes) and the benchmark (2 starts, both stopped by script mistakes); the capacity script also ended on a script mistake.
- Tool faults, not product defects: the two disconnects of `benchmark.py` (it reused a connection that the server had closed after an idle time) and the last check of `measure_covers.py` (not corrected).
- After the candidate run, `scripts/benchmark.py` got two lines (new connection). It is not part of the application.

## J. Recommendation

1. **Ready for owner acceptance?** You can try it now (section H). I do not recommend ruling PASS before A1 is decided.
2. **Class A open?** Yes, one: the A1 remainder.
3. **For your ruling:** A1 remainder (authorize the second fix, or accept it as B), B1, B4, B5, the image findings, and whether to measure write latency and finish the two scripts.
4. **Before real data:** A1 decided; your separate authorization; the data exclusion check repeated at that time (ACC-01 B-2 / S3: done for this repository today); a backup routine outside the project.
5. **Before any external release:** no login; database server not authenticated; image and Pillow findings; licensed logos and fonts; Firefox, WebKit, screen reader; packages not encrypted.
6. **After acceptance:** record the ruling in DECISIONS, commit the Batch 05 files locally, keep the evidence folders. Push, merge and tag each need their own authorization.

---

# Batch 05-CLOSEOUT — Final Engineering Report (2026-12-25, D45)

Written by the implementer. Everything above is the original report of Batch 05 and is unchanged, its **FAIL** included.
Synthetic data only. Nothing was committed, pushed, merged, tagged or released.

## CA. Executive summary

- **Batch 05, original: FAIL. Closeout: FAIL. A1 is not closed.** It stays class A.
- What improved: the defect was reproduced (a stale page renamed one new item and deleted another), and the same requests are now
  refused, across restores, switches there and back, a restart and concurrent writes.
- What blocks: Codex found two class A gaps that need an interruption (R1, R2, section CE). The one fix round is used.
- The final full verification was **NOT RUN**: the owner chose to stop after the short review. Its one start is unused.
- **I do not recommend owner acceptance yet.** Blocking: R1, R2, then a full verification.

## CB. Baseline

- Claude Opus 5.6 (`claude-opus-5-6`), effort High. The session was first at `medium`; work stopped until the owner had changed it.
- Branch `dcms/batch-4-integration-acceptance`; HEAD and Batch 04 commit `1dccb3881b1f74fd0634f4e5ab1ab9957de0d020`; index empty, no stash.
- Reviewed and measured tree: fingerprint `a6bb70e45283ab7ca6b57763887cf9f8845418801db1ff95af5bb215b1c3c454`, the same before and after both reviews.
  Afterwards only this report, PROGRESS, DECISIONS and BATCH3_CONTRACT were changed.
- Uncommitted: 19 changed files and this one. Changed in the closeout: `scripts/dcms_backup.py`, `scripts/run_tests.py`,
  `scripts/measure_covers.py` (one line), `tests/backend/unit/test_recovery.py`, and documents.
- Backend, frontend, migrations and lock files are byte for byte those of the last full verification (`verify-c568cb6e`).
- MySQL 8.4.13 image `sha256:40cbe63f...`, Docker 28.5.1, Windows 11.

## CC. A1: cause and change

- **Cause.** Every volume counts its IDs on its own. After a switch the other volume gives out IDs that open pages still
  name, with revision 1 again. This also happens when switching **back**, so the change proposed in section E (in `restore` only) would not have been enough.
- **Change.** `switch` closes the current volume, reads its ID counters, raises those of the other volume above them while that is
  still closed, and only then changes the settings. It covers items, tags, brands and manufacturers.
- **Two traps of MySQL, both measured:** `information_schema` shows an old number for up to a day, and after a restart it shows the last ID and
  not the next. The program asks for a fresh number and adds one. It never lowers a counter, which MySQL would allow.
- **Revisions.** The random step of Batch 05 is unchanged: two restores agree with a probability of 1 in 2^31.
- **Going back, several restores, concurrent writes:** covered by drills. **Interruptions:** covered in the model and by the kills in the drills, except R1 and R2.
- API, schema, package format and backend: unchanged. A `switch` starts the other database one more time.
- Not covered by design: the volume line edited by hand; volumes that an older program switched between; brands, manufacturers and
  tags of a package from another installation (they are checked by time of change).

## CD. Targeted regression

Real MySQL 8.4.13 in stacks of their own. D1 = `check_open_pages_reach_no_other_item`, D2 = `check_restore_switch_and_back`,
D3 = `check_restore_failures_leave_the_original`, D4 = `check_restore_killed_while_loading`, D5 = `check_package_from_before_the_covers`,
U = `test_recovery.py` and `test_backup_package.py` (31 passed). D1 compares items, figures, covers and tags before and after the refused requests.

**Before the fix**, same drill: item IDs 4 and 5 and tag ID 2 given out twice; the stale PATCH answered 200 and renamed the new item 4; the stale DELETE
answered 204 and removed the new item 5. **After it:** 86 stale requests refused in three databases, nothing changed.

| ID | Status | Evidence and limit |
|---|---|---|
| CL-A1-01 | PASS | D1, D2: stale change, quantities, purchase and cover of an item in the backup |
| CL-A1-02 | PASS | D1: stale delete |
| CL-A1-03 | PASS | D1; failed before the fix (200) |
| CL-A1-04 | PASS | D1; failed before the fix (204) |
| CL-A1-05 | PASS | D1: the highest ID was deleted and the database restarted before the switch |
| CL-A1-06 | PARTIAL | D1: two restores, four switches, both directions. **R1 and R2 open** |
| CL-A1-07 | PASS | D1, D2: add, change, delete, merge; an unchanged page of the original still works |
| CL-A1-08 | PARTIAL | D3 (damaged and hostile packages refused, data the same), D4 (kills), D2 (kills, failed start), U. **R2 (power loss) open** |
| CL-A1-09 | PASS | D1, D2: merges previewed before the switch, late item as source and as target. Customize: not in a live drill (B4) |
| CL-A1-10 | PASS | D1: a writer adds tags during a switch (171 in the run), no ID twice; writes on a closed volume get 503 |
| CL-A1-11 | PASS | Tags in D1 and D2; brands and manufacturers use the same step (U); imports live in memory and end with the restart |
| CL-A1-12 | PASS | D1: last tag ID 4294967295, then adding is refused and nothing is replaced. Largest 64-bit numbers: reasoned, not run |

## CE. Independent review

| Review | Result |
|---|---|
| Batch 05 cross-review | FAIL (A x 3, B x 4, C x 1) |
| Batch 05 targeted check | A2, B2, B3, C1 CLOSED; A1 OPEN |
| Closeout, first call (high) | **No verdict**: a content filter of the provider stopped it. Counts as used |
| Closeout, second call (medium, short; authorized by the owner on 2026-12-25) | **FAIL, A1 OPEN**: R1, R2 |

Codex confirmed: normal switches in both directions keep the highest ID, deleted ones included; writes are blocked between the reading and the
change of the settings; normal switch, resume and going back are consistent; the drill compares stored data. It ran nothing live.

| New | Class | Finding | What it needs | Possible change, not made |
|---|---|---|---|---|
| R1 | A | The helper database is not checked for its volume, and all switches share one helper project | `switch` killed while Docker starts the helper, its Docker command lives on, and an immediate retry with a **third** volume | A project name per volume, and a check of the mounted volume before the counters are raised |
| R2 | A | The new settings file is not forced to the disk after it replaces the old one | Power loss just after a switch that already gave out new IDs, and the file system taking the replacement back | Force the replacement to the disk before the volume is opened |

Neither was reproduced. I consider both possible from the code. Their rarity is not used to lower the class.

## CF. Verification

| Check | Result in the closeout |
|---|---|
| Final full verification (L3) | **NOT RUN**, 0 of 1 used |
| Full backend tests, coverage, frontend tests, browser tests, build, audits | NOT RUN. Last results are those of section D, for the same backend, frontend and lock files |
| Lint and format of all Python files | PASS |
| Unit tests of the backup program | 31 passed |
| Restore drills on real MySQL | D1 to D5 PASSED, each run once, outside `verify_batch.py` |
| Pillow 13.0.0, GHSA-rr9w-vmjp-9cg9 | Not scanned again. Accepted by D33; the version is unchanged. `verify_batch.py` stays FAILED on it |

Fingerprint before and after a full verification: not applicable, none was run.

## CG. Performance and capacity

**Write latency: PASS.** 2026-12-25 04:37 to 04:43 UTC, run `55954408`, the reviewed tree, 10,000 items with 10,000 covers, 2 CPUs and 2 GiB each
for application and database, 200 requests each after 20 to warm up, no errors, no other test at the same time; the read-only review ran on the host for part of it.

| Operation | p50 ms | p95 ms | Max ms | Target p95 |
|---|---:|---:|---:|---:|
| Create | 35.4 | 45.3 | 67.9 | 500 |
| Edit | 40.8 | 52.1 | 57.3 | 500 |
| Purchase | 23.0 | 37.3 | 39.9 | 500 |
| Pre-order | 25.2 | 42.1 | 60.8 | 500 |
| Receive | 30.4 | 44.6 | 69.4 | 500 |
| Merge | 36.1 | 45.4 | 48.5 | 500 |
| Delete | 17.9 | 21.6 | 30.2 | 500 |

Peak memory: application 78 MiB, database 481 MiB. It used the functions of `benchmark.py` through a small script outside the repository; the complete
`benchmark.py` has still not finished in one run.

**Restore above 2 GiB: PARTIAL, not run again.** The result of section F stands for the program before this change. Loading and comparing are
unchanged; the new step of `switch` was not run at that size. The last check of `measure_covers.py` is corrected (it now asks for an item that has a cover) but not run.

## CH. Findings

| ID | Class | State | Note |
|---|---|---|---|
| A1 | A | **OPEN** | Normal use fixed and tested; R1 and R2 remain |
| R1, R2 | A | **OPEN** | Section CE |
| A2 | A | CLOSED | Checked again: the route exists, tests passed in `verify-c568cb6e` |
| A3 | A | PARTIAL | Write latency now measured; no full verification of this tree; never confirmed by Codex |
| B1 | B | PARTIAL | Same step covers catalog IDs in one installation; R1 and R2 apply; not judged separately by Codex |
| B2 | B | CLOSED | Checked again with `git check-ignore` |
| B3 | B | CLOSED | Browser test at 390 and 320 px, `verify-c568cb6e` |
| B4 | B | OPEN | Customize after a restore has no live drill |
| B5 | B | OPEN | Frontend coverage not measured |
| C1 | C | CLOSED | Checked again in the code |
| C2 | C | OPEN | Revision near the column limit, altered data only |
| C3 | C | OPEN | Row that was not selected in the import check |
| Pillow; MySQL image | - | ACCEPTED | D33 |
| Application image, Debian packages | - | OPEN | Section G; no ruling yet |
| Final full verification | - | NOT RUN | Section CF |
| Restore above 2 GiB with this change | - | NOT RUN | Section CG |

## CI. Acceptance matrix

| ID | Result | Change |
|---|---|---|
| FA-01 | PASS | Product files unchanged |
| FA-02 | PASS WITH FINDINGS | Evidence of `verify-c568cb6e`, same product files |
| FA-03 | **FAIL** | A1 with R1 and R2 |
| FA-04 | PASS WITH FINDINGS | Drills passed with the changed program; large restore not run again; R1, R2 |
| FA-05 | PARTIAL | Write latency met; section CG |
| FA-06 | PASS | Not run again |
| FA-07 | PARTIAL | Unchanged |
| FA-08 | PASS | Contract names R1 and R2 |
| FA-09 | PARTIAL | Tree has a fingerprint, but no full verification |
| FA-10 | **PENDING OWNER ACCEPTANCE** | - |

## CJ. Owner acceptance guide

Section H is still right and covers the start, a separate synthetic environment, the seven workspaces, the detail page, covers, languages, themes, density,
import, export, backup, restore and restart. Three additions:

1. In step 2, look at the detail page as a layout decision: figures first, empty fields hidden, "更多".
2. In step 8, leave one tab open on an item before `switch`, then save in it without reloading: it must be refused and nothing may change. Then reload.
3. **Offline** (2 min): with DCMS running, disconnect the network of the computer, reload, add an item, export; connect again.

Until R1 and R2 are fixed: do not interrupt a `switch`. If it was interrupted, run `resume`, check `status`, and reload every page.

## CK. Budget

| Budget | Used |
|---|---|
| Batch 05, original | About 111 of 120 min; 2 of 2 full verifications |
| Closeout, first start | 12:16, stopped at once: wrong effort. Not counted, agreed by the owner |
| Closeout | 12:18 to about 12:58, of 60 min |
| Fix round | 1 of 1 |
| Codex | 1 of 1 without a verdict, and 1 more authorized by the owner |
| Final full verification | 0 of 1 |
| Performance | 1 of 1 |
| Capacity | 0 of 1: no time for it next to the priorities, then the owner's stop |

**Circuit breaker:** yes. A class A finding after the only fix round stops the work.

## CL. Recommendation

1. **Is A1 proven closed?** No.
2. **Class A open?** Yes: A1, through R1 and R2.
3. **Ready for owner acceptance?** No.
4. **For your ruling:** one more small fix for R1 and R2 with one short check and the unused full verification; B1, B4, B5; the Debian findings of the application image.
5. **Before real data:** R1 and R2, a full verification, your separate authorization, the exclusion check repeated, a backup routine outside the project.
6. **Before any release:** section J, item 5, unchanged.
7. **After acceptance:** record the ruling in DECISIONS, compare the fingerprint, make one local commit of the Batch 05 and closeout files, keep the evidence folders. Push, merge and tag each need their own authorization.

Evidence: `test-evidence/batch-05-closeout/` (ignored by Git, no secrets).

---

# After the closeout — R1 and R2 fixed, start of the manual acceptance (2026-12-25, D46)

The two reports above are unchanged; their FAIL stays. The owner asked for this small fix, put the full verification on hold, and starts to use the program with synthetic data.

| Item | State | Evidence and limit |
|---|---|---|
| R1 | FIXED | Every volume has a helper project of its own, so a Docker command left by a killed `switch` cannot reach another volume. Unit test; the race itself was not reproduced |
| R2 | FIXED | The new settings file is written through to the disk before the volume is opened. Function run on Windows and Linux; no real power loss tested |
| A1 | FIXED, **not independently confirmed** | Last Codex verdict: FAIL, before this fix. No further review was asked for |
| First Codex call of the closeout | BLOCKED | Stopped by the provider's filter. Not a product defect, not a passed review |
| Final full verification | ON HOLD, not run | Owner's decision |

**Run on the changed program:** lint and format PASS; 32 unit tests of the backup program passed; drills D1, D2 and D5 passed on real MySQL. D3 and D4 were not repeated:
they test `restore`, which this fix does not change. All of it is the implementer's own evidence.

**Candidate:** HEAD `1dccb3881b1f74fd0634f4e5ab1ab9957de0d020` plus the uncommitted files. SHA-256 of `scripts/dcms_backup.py`: `1e500b41c11eb877ba5a39471136c11da6155c7061e4769eb8c8aad5e5520f61`.
Backend, frontend, migrations and lock files are still those of `verify-c568cb6e`.

**Accepted by the owner (D47):** B1, B4, B5, as known remaining risks.

**Remaining risks, unchanged:** C2, C3, the image findings of section G, the restore above 2 GiB not repeated, Firefox, WebKit and screen reader not tested, packages not encrypted, no login.

**Acceptance environment:** project `dcms-accept`, <http://127.0.0.1:8090/>, files in `D:\dcms-accept`, volume of its own; 60 invented items, 45 with a drawn cover. It replaces the start commands of section H;
the steps of section H and CJ apply, but the collection is not empty at first. `sample-import.csv` has five new rows and one that exists already; `test-cover.png` is for the photo step.

**FA-10: ACCEPTED by the owner on 2026-12-25 (D48)** after his own test. FA-03 was FAIL in the engineering report; the owner accepted A1 as it is now, fixed but not independently confirmed.
