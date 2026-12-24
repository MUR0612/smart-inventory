# DCMS — Diecast Collection Management System

A local web application for a private diecast model collection. In development: the specification is frozen
([progress and open risks](docs/PROGRESS.md)). The backend (Phase 2) is accepted and closed; the frontend has its foundation (Phase 3 Batch 03): the overview, the collection list, the catalog and the settings can be read, nothing can be entered in the browser yet. Use synthetic data only.

```bash
python scripts/init_env.py                    # creates .env with random secrets, never overwrites one
docker compose build app
docker compose stop app                       # before an upgrade: a schema change waits for open transactions
docker compose run --rm migrate               # creates or upgrades the database; repeat after every update
docker compose up -d --wait                   # then open http://127.0.0.1:8080/
python scripts/run_tests.py                   # all tests, in a disposable stack with its own MySQL
python scripts/run_frontend_tests.py          # the page in Chrome and Edge, against a disposable stack
bash scripts/check-repo-protection.sh         # ignore rules and build context
bash scripts/secret-scan.sh                   # Gitleaks
python scripts/verify_batch.py                # all of the above plus audit, bound to a tree fingerprint
python scripts/benchmark.py                   # response times with 10,000 synthetic items; run it on its own
```

Daily use: `docker compose stop` ends it and `docker compose up -d --wait` starts it again; the collection stays in the
database volume. If something is wrong:

| What you see | What to do |
|---|---|
| The API answers 503 | `docker compose ps`; if `db` is healthy, the migration is missing: `docker compose run --rm migrate` |
| `app` stops at once with exit code 78 | A setting is missing or still a placeholder: `docker compose logs app` names it |
| The port is taken | Change `DCMS_HOST_PORT` in `.env`, then `docker compose up -d --wait` |
| Writes answer 503, reads work | A restore closed the database: `python scripts/dcms_backup.py status`, then `resume` or `switch` |
| A write answers 403 | The `Origin` header does not match the address, see below |

Until the migration has run, the API answers 503. If a migration fails, it says how to continue; MySQL cannot roll back
schema changes, so take a backup before an upgrade once there is real data.

Two containers run: `app` (FastAPI, published on 127.0.0.1 only) and `db` (MySQL 8.4, not published).

- **There is no login.** Host and Origin checks keep other web sites out, but any program on this computer can use
  the API. A command-line client must send a matching origin with every write, for example
  `curl -X POST -H "Origin: http://127.0.0.1:8080" -H "Content-Type: application/json" …`
- **The database connection is encrypted but the server is not authenticated** (self-signed certificate, not
  verified). It is protected by the internal Compose network, not against an active man in the middle.
- Changing a password in `.env` does not change it in an existing database volume.
- A new migration is `db/migrations/NNN_name.sql` plus two edits: its own `!db/migrations/NNN_name.sql` line in
  `.dockerignore` and `EXPECTED_SCHEMA_VERSION` in `backend/app/db/schema_version.py`. No other SQL file reaches the
  image; `check-repo-protection.sh` and the unit tests refuse a missing line.

### Working on the frontend

Needs Node.js 24. The application must run as above; the development server passes `/api` on to it.

```bash
cd frontend
npm ci --ignore-scripts
npm run dev                                   # http://127.0.0.1:5173/ (use this address, not localhost)
npm run lint && npm run typecheck && npm test
npm run build                                 # as in the image; the result is in frontend/dist
npm run api:generate                          # after a change of tests/backend/openapi.json
```

If `DCMS_HOST_PORT` is not 8080, set `DCMS_BACKEND_PORT` to the same number before `npm run dev`. `http://127.0.0.1:5173/dev/states` shows the
shared states with simulated results; it exists only on the development server. After a change, `docker compose build app` and `docker compose up -d --wait` bring it into the application.

### Backup and restore

Use synthetic data only. Real data needs Frank's separate authorization and the fixes listed in
[PROGRESS.md](docs/PROGRESS.md) under "Phase 2 — closed".

```bash
python scripts/dcms_backup.py backup --output ../dcms-backups      # a folder outside this project
python scripts/dcms_backup.py restore --input ../dcms-backups/<package>.zip --output ../dcms-backups
python scripts/dcms_backup.py switch <volume> --confirm            # only now does the application use it
```

On Linux use `python3`. A restore loads into a new database volume, keeps the current one, and leaves the application
stopped until `switch` or `resume`. After a `switch`, reload every open DCMS page before you change anything. A package is **not encrypted**: keep it as safe as the collection, and restore only
your own. Never run `docker compose down -v` on an installation with data. All commands and the procedure:
[docs/contracts/BATCH3_CONTRACT.md](docs/contracts/BATCH3_CONTRACT.md) §5.

**Upgrade from a version without cover images (schema 2).** Make a backup first; it also contains the cover images from now on.

```bash
docker compose stop app                                            # the old version must not run on the new schema
docker compose build
python scripts/dcms_backup.py backup --output ../dcms-backups
docker compose run --rm migrate
docker compose up -d --wait
```

An older package is restored as usual and brought to the new schema on the way. An older volume, kept by an earlier
`switch`, needs one more step: `switch` to it reports that the application does not start. Then run
`docker compose run --rm migrate` and `python scripts/dcms_backup.py resume`.

A backup needs free space for the uncompressed dump and the package, a restore about three times the dump. The dump may
have up to 12 GiB. Everything is unpacked in a folder `dcms-work-…` inside `--output`.
If the program is killed, that folder stays until the next command, such as `resume`, removes it.

[Current API contract](docs/API_SPEC.md) · [Data exchange and recovery specification](docs/DATA_EXCHANGE.md).
Test evidence: [docs/TEST_EVIDENCE.md](docs/TEST_EVIDENCE.md).

[Archived Smart Inventory project guide](docs/archive/SMART_INVENTORY_README.md).
