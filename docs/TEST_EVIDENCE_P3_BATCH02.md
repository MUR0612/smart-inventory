# Test evidence — Phase 3 Batch 02 (step by step)

Supplement to [TEST_EVIDENCE.md](TEST_EVIDENCE.md), written by hand on 2026-12-24 for the closeout (D32 to D35).
**This is not a passed full verification.** `scripts/verify_batch.py` never completed on the final tree, so the generated file still
shows Batch 01. The steps below ran one by one, some of them on an earlier state of the tree. Implementer evidence; synthetic data only.

## What ran, and on which code

| Check | Result | Tree | Evidence (git-ignored folder `test-evidence/`) |
|---|---|---|---|
| Clean installation (image without cache) | PASS | final code | `verify-6a60bf24` |
| Lint and format | PASS | final code | `a39e2f82` |
| pytest | 916 passed (602 + 314), 0 failed | final code | `a39e2f82` |
| Coverage | overall 97.1 % (min. 85), services 97.4 % (95), identity 100 % (100), import and export 95.9 % (90) | final code | `a39e2f82` |
| Repository protection; secret scan of the tree and of the history | PASS | final code | `batch-02-closeout` |
| Dependency audit | **FAIL**: Pillow 13.0.0, GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940, moderate), no fixed version; risk accepted by D33 | final code | `batch-02-closeout/audit.log` |
| Drills: restore killed while loading; restore, switch and back | PASS | final code | `batch-02-closeout/drills.log` |
| Drills: refused packages and failed restores, package from before the covers, second database; container and host checks | PASS, **not repeated after the review fixes** | before the review fixes | `daef7550` |
| Real upgrade from `48cb9b7` by the README | PASS, 221 s: 12 items identical, schema 2 to 3, `.env` unchanged, the old package (277 rows) restored and switched to | before the review fixes | no separate file kept; recorded in DECISIONS P3-11 and here |
| Full `verify_batch.py` | **NOT COMPLETE**: stopped by the computer, short of memory, in the recovery drills | final code | `verify-6a60bf24` |
| verify steps `secret-scan-unavailable`, data files, pinned dependencies | NOT RUN on the final tree | | |
| TC-PERF benchmark | NOT RUN for Batch 02 | | |

The final code has the tree fingerprint `b4b6906e…` (full run) and `0b25a217…` (two documents changed later).
In `daef7550` one test of 313 failed because of an outdated assertion; it was corrected and passes in `a39e2f82`.

## Capacity: 6,500 covers (run `c3456f77`, log `batch-02-closeout/measure.log`)

| Step | Result |
|---|---|
| Backup | PASS: dump of 2,321,684,234 bytes, 529.4 s, program 29 MiB of memory at most, 3.35 GiB of drive D: at most |
| Restore | **FAIL**: all 37,016 rows were loaded and compared equal; then the check of the cover digests was cut off by the 10 s limit for a SELECT. The data in use was not touched |
| The failed check alone after the fix | PASS: 38.6 s with 6,500 covers, no damaged cover |
| Complete restore after the fix | **NOT RUN**; moved to Batch 05 (D34) |

## MySQL image (S2), Trivy, `image-scan-batch02`

| Image | Critical | High |
|---|---|---|
| Before | 2 | 151 |
| 8.4.13.1 (in use) | 2 (certifi in MySQL Shell, Go library in gosu; the server uses neither; accepted by D33) | 42 |

## S1 and B03-R01

- S1: a merge or customize confirmation from before a restore, a `switch` or a restart of the application is refused with
  CONFIRMATION_MISMATCH and changes nothing, also when a tag ID was used again. Tested against real restores.
- B03-R01 (class C, **stays open**): entered names are trimmed, and before and after a restore and `switch` every listed tuning brand is found by
  its own filter with the listed count. Only direct SQL or an altered package can still bring in a name with a space at an end.

## Cases of CA-02

"Tests" counts passed pytest cases in `a39e2f82`, "drills" passed host checks in `daef7550`.

| Case | Status | Tests | Drills | Missing |
|---|---|---|---|---|
| AC-01-1 | PASS | 1 | | |
| AC-01-2 | PASS | 23 | | |
| AC-01-3 | PASS | 9 | | |
| AC-01-4 | PASS | 6 | | |
| AC-01-5 | PASS | 2 | | |
| AC-01-6 | PASS | 2 | | |
| AC-01-7 | PARTIAL | 1 | | the API only; the page is Batch 04 |
| AC-01-8 | PASS | 1 | | |
| AC-01-9 | PASS | 15 | | |
| AC-01-10 | PASS | 1 | | |
| AC-01-11 | PARTIAL | 1 | | notice on the export page |
| AC-01-12 | PASS | 2 | 2 | failure drill not repeated after the review fixes |
| AC-01-13 | PASS | 2 | 1 | drill not repeated after the review fixes |
| AC-01-14 | PASS | | 1 | drill not repeated after the review fixes |
| AC-01-15 | PARTIAL | 1 | 1 | what a browser shows |
| AC-01-16 | **OPEN** | 3 | 1 | restore above 2 GiB failed and was not run again; the refusal ran with a lowered limit |
| AC-01-17 | NOT RUN | | | frontend |
| AC-01-18 | **OPEN** | | | measured in part (above); no restore time, ZIP compression, binary log growth, list times or page loading |
| AC-01-19 | PASS | 2 | | |
| AC-01-20 | PASS | 2 | | |
| AC-01-21 | PASS | 1 | | |
| AC-01-22 | PASS | 5 | 2 | failure drill not repeated after the review fixes |
| AC-01-23 | PASS | 1 | 1 | drill not repeated after the review fixes |
| AC-01-24 | NOT RUN | | | frontend |
| AC-01-25 | PASS | 1 | | |
| AC-01-26 | **OPEN** | 5 | | the image decodes the three formats and no others; the dependency audit fails (P3-13) |

## Codex review

`gpt-6.2-sol`, read-only, one review (high) and one re-review (medium); both verdicts **FAIL**. Findings and their state are in
[DECISIONS.md](DECISIONS.md) P3-11. The last fixes of 01, 02, 04 and R01 were tested by the implementer and not seen by Codex.
Still open: 05 (part), 06, 07, 08 (chunk checksums).
