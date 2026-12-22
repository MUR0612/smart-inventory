# Batch 2 traceability (GOVERNANCE §3 and §4)

2026-12-22. Implementer's mapping. Results by case: [TEST_EVIDENCE.md](../TEST_EVIDENCE.md), run `544aca10` of
`verify-28aaa0f2`. Batch 1: [BATCH1_TRACEABILITY.md](BATCH1_TRACEABILITY.md), which stays as it was accepted.

## 1. Critical behavior and branches (G-3)

| Behavior | Evidence | Not verified |
|---|---|---|
| Quantity rules: no negative or overflowing count, no partial change | `test_transitions.py` (generated states), `test_state.py` (generated operation sequences on MySQL), PRE-004, PRE-008, PRE-016 | – |
| Revision conflict on every state operation, merge and customize | CON-001, CON-013, `test_every_operation_needs_the_current_revision`, `test_refused_merges_change_nothing` | a change between the first unlocked read of a merge or transfer and its locks is not forced by a test; the second check under lock is the same code as for edit |
| Atomicity of two-item writes | CON-009, CON-010, CON-012 with injected failures after each repository step | lost COMMIT answer is verified for edit only (CON-019); the unit of work is shared |
| Lock order and concurrency | CON-002, CON-003, CON-006, CON-007, random load with merge, transfer and state operations | deadlock absence rests on the single order, not on the load test |
| Preview writes nothing | MUT-010, MUT-016, transfer preview tests | – |
| A commit matches its preview | `test_a_merge_needs_the_confirmation_of_exactly_these_values`, `test_a_transfer_needs_the_confirmation_of_exactly_these_values` | the digest has no secret; it does not prove that a person looked |
| Duplicate rules on a new transfer target | `test_a_new_target_passes_the_duplicate_rules`, unique-key fallback | – |
| Search input cannot act as pattern or SQL | QRY-003, SEC-015 | – |
| Filters combine as specified | generated filter combinations against a second implementation, QRY-004 to QRY-008 | sort by `updated_at`, `release_year`, `product_code` and `preorder_quantity` share the code of the tested sorts but are not asserted |
| Upgrade while a table is in use (F-3) | `test_an_upgrade_waits_longer_for_a_table_than_a_request_would` | a wait beyond 120 s; restore after a failed version (backup batch) |
| Error paths named in ACC-01 B-1 | foreign-key race on catalog deletion, connection lost during a migration, failure after the response started, framework errors outside 4xx | – |

## 2. ADR traceability (G-4), decisions first exercised by Batch 2

| Tier | ADR | Cases | Still open |
|---|---|---|---|
| T1 | ADR-030 | PRE-001 to PRE-008, CON-002, CON-003 | – |
| T1 | ADR-031 | PRE-010, PRE-011 | – |
| T1 | ADR-032 | MUT-005 to MUT-009, CON-007 | – |
| T1 | ADR-035 | PRE-012 to PRE-014 | – |
| T1 | ADR-038 | QRY-001 to QRY-015 | 10k benchmark under TEST_PLAN conditions (TC-PERF) |
| T1 | ADR-039 | MUT-010 to MUT-016, CON-006, CON-010 | – |
| T1 | ADR-040 | MUT-001 to MUT-004 | – |
| T2 | ADR-076 | QRY-016 (overview numbers) | home page: frontend |
| T3 | ADR-079, ADR-086 | preview and confirmation exist in the API | dialogs: frontend |
