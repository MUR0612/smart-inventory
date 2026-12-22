# Batch 3 traceability (M2.08)

Implementer record, not independent evidence. Results by case: [TEST_EVIDENCE.md](../TEST_EVIDENCE.md).
Design: [BATCH3_CONTRACT.md](BATCH3_CONTRACT.md).

| Area | Code | Planned cases | Tests |
|---|---|---|---|
| Parsing and file safety | `services/exchange/readers.py`, `values.py` | IMP-004–011, 030–032; SEC-016, 017 | `unit/test_exchange_formats.py`, `integration/test_import.py` |
| Plan, preview, commit | `planner.py`, `importer.py`, `sessions.py` | IMP-001–003, 012–029; CON-011, 013–016, 019 | `unit/test_import_sessions.py`, `integration/test_import.py` |
| Export and round trip | `exporter.py`, `writers.py`, `columns.py` | EXP-001–016; SEC-018 | `unit/test_exchange_formats.py`, `integration/test_export.py` |
| Backup and restore | `scripts/dcms_backup.py`, `app/verify_data.py` | BAK-001–016; SEC-019 | `unit/test_backup_package.py`, `unit/test_recovery.py`, host checks in `scripts/run_tests.py` |

## 1. Not verified, or verified only in part

- TC-BAK-002: the program was run end to end on Windows only; on Linux only the package checks ran (in a container).
- Restore and switch against real Docker and MySQL: damaged package, failing and refused statement, the program killed
  while loading, after the new volume is finished, after the containers are gone, after the settings change and before
  the volume is opened, and an application that cannot start. `unit/test_recovery.py` cuts every step off before and
  after its effect, against a model of Docker, not Docker itself. A full disk and a power loss were not exercised.
- The refusal of writes by the temporary application of a restore (`pause_writes`) is asserted since M2.09, in `check_restore_killed_while_loading`.
- TC-IMP-026: a restart is simulated by replacing the import service of the running application.
- TC-EXP-013/014: the host check `cross_database` imports into a second installation with its own MySQL.
- Performance: one run on the development machine, through the in-process client, 10,000 rows: preview 7.8 s, commit
  16.4 s, export CSV 3.3 s, JSON 7.2 s, XLSX 12.8 s. This is not the TC-PERF benchmark under TEST_PLAN conditions.
- Memory use of parsing a file at the limits was not measured.
