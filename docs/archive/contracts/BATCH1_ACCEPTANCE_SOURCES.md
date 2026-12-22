# Batch 1 authorization and acceptance sources

Compiled 2026-12-22 for DCMS-B1-REMEDIATION-01; S9, S10 and section 3 added by DCMS-B1-GOVERNANCE-CLOSEOUT-01. It records where each acceptance condition comes from. It grants no
approval, and nothing here was written after the fact to stand in for an earlier one.

## 1. Sources

Chat messages and reports are in local tool logs outside the repository. Copies are in
`test-evidence/remediation-01/sources/` and, for S9 and S10, `test-evidence/closeout-01/sources/` (git-ignored); the SHA-256 is of each copy, so a changed copy shows.

| ID | What | Time (UTC, 2026-12-22) | Log, message | SHA-256 of the copy |
|---|---|---|---|---|
| S1 | M2.00 preflight authorization (Frank) | 06:30:12 | `50c5f191…`, `dd4db1eb` | `54f0930592c82db733ca89d11d45d6ca012d2617933dd9bf0bdc63e5ba39cff5` |
| S2 | M2.01A design authorization | 06:37:10 | `4aa7d92a…`, `82a96696` | `33643afc71fa7654e43cc85172f3fe80a5db3aa969dcfbf362975fccecece2e9` |
| S3 | M2.01A design proposal, with dependency approval matrix (implementer) | 06:48:16 | `4aa7d92a…`, `e2ae1938` | `83261ad953a3a3112e6024b831870ff773498cc8c528c9724a0fd65d4ba6ef33` |
| S4 | **Batch 1 authorization** (M2.01–M2.04; accepts M2.00 and S3 as planning basis) | 07:04:35 | `4aa7d92a…`, `db27d2de` | `fc8af06d9b251a14d4abc159401b9ed851b55fd557116dddd9b4731bac2fe09b` |
| S5a | Request to approve CP-1 to CP-8 (implementer) | 07:30:20 | `4aa7d92a…`, `23970978` | `79be6388dc4c5e83c2a0d6d02a1e76cbec4cc640e0e6c1d4da60a7b3e4f02166` |
| S5 | Frank's answer: 「全部核准」 | 07:31:00 | `4aa7d92a…`, `5e70243e` | `142398ce0eaffc46eb4f4234e8643f77787ec3d9409cdf8551275f10b21979b0` |
| S6 | Independent review request DCMS-B1-IR-01 | 08:06:13 | `4aa7d92a…`, `7c077b62` | `3deccb9360aabf2bae8c44ba569e0d7aab3b04497753a93d66e991962e5792b6` |
| S7 | Codex report DCMS-B1-IR-01 (verdict FAIL, IR-01 to IR-04) | 08:23:38 | Codex `rollout-2026-12-22T16-11-01-01a29ccd…` | `eb5f5a5868039b244800eca0949785650b7845495df18f998784588db06318a2` |
| S8 | Remediation authorization, including option A for the list format (AMD-03) | 08:26:32 | `14fd0fbe…`, `c79d9879` | `f368ea2238370774e4886ef673f77cbb4b14e0177469f0ea9280f2fa32de9bf4` |
| S9 | Codex report DCMS-B1-IR-02 (verdict BLOCKED); verbatim in `docs/reviews/DCMS-B1-IR-02.md` | 10:52:11 | Codex `rollout-2026-12-22T16-11-01-01a29ccd…` | `4451a2c9f63e1a9099197c82bcb95ced451441eb505e33561630264dc5f94fa5` |
| S10 | Governance closeout authorization (Frank), GOV-01 to GOV-05 | 10:55:18 | `14fd0fbe…`, `9563cd42` | `d4c475222b0f314313cca1d058a5a5d59f051139279dd490a755b07cbd87765f` |

A second review of the same ID was written by the implementer's own session (verdict BLOCKED, findings F-1 to F-6). It
is self-review, not independent review.

Repository sources: the nine frozen V1.0 documents, [BATCH1_CONTRACT.md](BATCH1_CONTRACT.md) and `DECISIONS.md`.

## 2. Acceptance conditions

| Condition | Source | Evidence |
|---|---|---|
| M2.01 scaffold, boundary rules, PF-01 to PF-05, ignore and build-context canaries, reproducible Gitleaks | S4 §5 | TEST_EVIDENCE: ARC, SEC, SUP-M201; `check-repo-protection.sh`, `secret-scan.sh` |
| M2.02 DDL and lock graph approved before implementation; seven tables; migration safety | S4 §6, FREEZE-05, CP-1 to CP-3 (S5) | DB cases, SUP-M202 |
| M2.03 identity, Golden Vectors unchanged, duplicates and revisions; heuristic reviewed first | S4 §7, CP-4 and CP-8 (S5) | ID and CON cases |
| M2.04 DTOs reviewed first; listed APIs; no M2.05 work | S4 §8, CP-5 to CP-7 (S5), AMD-01 to AMD-03 | API, CRUD, CAT cases, OpenAPI snapshot |
| Real MySQL, isolated resources, case-level RTM, nothing unexecuted marked PASS | S4 §10, TEST_PLAN verification rules and E-03 | TEST_EVIDENCE, `verify_batch.py` |
| Coverage: backend 85 %, services 95 %, identity 100 % | TEST_PLAN E-01/E-02 | TC-GATE-005 |
| No commit, push, tag or real data | S4 §4, S8 | final Git status |

## 3. Source gaps and their disposition

What was missing stays missing; S10 decides how Batch 1 is judged without it.

| Gap | What was looked for and not found | Disposition (S10, 2026-12-22) |
|---|---|---|
| G-1 | A "Phase 2 Development Plan" (searched: the repository, `D:\` documents, Downloads, Desktop, Documents, this project's session logs, Codex sessions) | Closed. The nine frozen documents, S4, the approved contract and later recorded amendments are the whole acceptance basis |
| G-2 | A written engineering review by the architect (Yeji) of the contract before implementation; only Frank's approval (S5) exists | Accepted as a process deviation (Class B). S9 reviewed the contract afterwards; it is not a prior approval |
| G-3 | Reviewed coverage measurement definitions and a list of critical branches | Replaced by risk-based verification: [BATCH1_TRACEABILITY.md](BATCH1_TRACEABILITY.md) §1. TC-GATE-005 stays PARTIAL |
| G-4 | Exact acceptance links from each applicable ADR to specific cases | Replaced by layered traceability: [BATCH1_TRACEABILITY.md](BATCH1_TRACEABILITY.md) §2. TC-GATE-004 stays PARTIAL |
