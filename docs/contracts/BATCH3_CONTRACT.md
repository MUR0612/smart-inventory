# Batch 3 engineering contract (M2.08, data exchange and recovery)

2026-12-22. Frank authorized M2.08 and delegated its detailed engineering design. This document records that design for
review; it is not a prior approval of any item. Baseline `b470c7c`. It settles the review items that DATA_EXCHANGE.md
leaves open (parser caps, portable format, CSV escaping, session states, CLI shape). Field-level shapes:
`backend/app/api/v1/exchange_schemas.py` and `tests/backend/openapi.json`. No schema change and no migration.

Sections 1 to 6 describe Batch 3 as accepted (ACC-04). Section 7 (2026-12-23, CA-02) is a later contract that is **not
implemented** and no part of that acceptance.

## 1. Routes

| Route | Notes |
|---|---|
| `GET /imports/template` | XLSX with Instructions, Collection, Reference |
| `POST /imports/sessions` | multipart, one file in the field `file`, 201 |
| `GET`, `DELETE /imports/sessions/{sid}` | status; cancel (204) |
| `POST /imports/sessions/{sid}/preview` | `sheet`, `header_row`, `mapping`, `strategy`, `brands`, `manufacturers`, `tags`, `rows`; writes nothing |
| `POST /imports/sessions/{sid}/commit` | `token`, `rows` (the confirmed row numbers) |
| `GET /exports` | `format` xlsx, csv or json; `scope` all or filtered; filters as `GET /models`, without paging |

## 2. Limits

20 MiB per file (whole request: 20 MiB + 64 KiB); 10,000 data rows; 100 columns; header within row 100; 100,000 scanned
rows; 50 tags per item. Widths are checked before a row is built: 100 CSV fields; 1,000 cells and column
1,000 (ALL) in an XLSX row. XLSX archive: 200 entries, 64 MiB unpacked, 20 sheets; refused: unsafe or duplicate paths,
encryption, unknown compression, macros, external links, XML declaring a DOCTYPE or entity. CSV: strict UTF-8, with or
without BOM. Preview and commit bodies: 4 MiB. Formula and error cells are row errors, never evaluated. A number cell
in `product_code` or `race_number` must be confirmed or typed again.

## 3. Import behaviour

- **Sessions** live in memory: 30 minutes, at most 4 (the oldest idle one is dropped), gone after a restart, one request
  at a time (`CONCURRENT_OPERATION`), one successful commit. Ended sessions answer 410 (expired) or 409 (consumed).
- **Preview token**: SHA-256 of the whole plan (file, mapping, choices, row values, matched items and revisions) and
  of everything the preview shows, stored names included. The
  commit builds the plan, takes the locks in the global order, builds it again under them and compares.
  Any difference is `IMPORT_PREVIEW_STALE` and nothing is written.
- **Commit** is one transaction for all confirmed rows. A confirmed row must be `new`, `update` or `unchanged`.
  If the outcome of the commit is unknown, the session is spent: read the data, do not repeat an incremental import.
- **Names** of brands, manufacturers and tags: every name needs an existing ID or an explicit `create` (a new brand
  also states its origin, which may be null). An equal normalized name is only `suggested`, with that ID, until the
  request names it. Only names used by confirmed rows are created.
- **Duplicates**: equal rows within a file are `DUPLICATE_IN_FILE`; a potential duplicate needs `match_model_id` (the
  item's identity is kept) or `create_distinct`.
- **Strategies**: `skip` (default) leaves an existing item alone unless `apply_changes`, which applies the previewed
  details and never quantities; `snapshot` replaces the given counts; `incremental` adds them. In all of them a blank
  cell keeps the value, explicit 0 and false are values, and tags are added to the existing ones.

## 4. Portable format

Format `dcms-collection`, version 1, the 25 field keys of DATA_EXCHANGE.md. No IDs, revisions, keys or timestamps of items.

- **CSV**: UTF-8 with BOM. The first column `dcms_format` holds `1`. A value that starts with `= + - @` (also full-width,
  also after whitespace or control characters) or with an apostrophe gets one apostrophe in front; it is removed exactly
  once, and only for files with a recognized marker. Other CSV files keep their apostrophes.
- **XLSX**: Summary, Collection, Preorders, Wishlist, Tags; every text cell has the type string, so nothing is a formula.
  Import reads one sheet (default Collection).
- **Tags** in CSV and XLSX: joined with `;`, with `\;` and `\\` for literal characters. JSON uses an array.
- **JSON** is for export only.
- A CSV or XLSX export carries `X-DCMS-Reimportable: false` when it is beyond the import limits of §2.

## 5. Backup and restore

A host program (Windows and Linux, Python 3.14 and Docker Compose). There is no web restore.

```text
python scripts/dcms_backup.py backup  --output <folder outside the project>
python scripts/dcms_backup.py restore --input <package> --output <folder for the safety backup>
python scripts/dcms_backup.py switch  <volume> --confirm   # use the restored data; the same command goes back
python scripts/dcms_backup.py resume                       # keep the current data; also after any interruption
python scripts/dcms_backup.py status
```

Exit codes: 0 done, 1 failed, 2 wrong usage, 3 confirmation needed. On Linux use `python3`; the output folder must be
writable by the user who runs it.

**State.** Two facts, each stored once. There is no journal, and no copy of the settings file.

| Fact | Where | Changed by |
|---|---|---|
| Which volume the application uses | `DCMS_DB_VOLUME` in the settings file, replaced in one step | `switch` |
| Whether a volume may be written | MySQL's persisted `read_only` inside the volume; ON is called *closed* | every command |

**Rules**, true after every step:

1. Only the volume that the settings name is opened. It is closed before the settings name another one.
2. Closing is the last step of preparing a restored volume. Only a closed volume can be switched to, so an unfinished
   one never can.
3. The program removes a volume only in the `restore` call that created it, when that call fails. Every other volume is
   kept, closed, and `status` lists it. Removing one is the owner's decision.
4. Nothing is opened unless the settings, the database container and Docker name the same existing volume and no other
   container uses it.

**After an interruption** (kill, power loss, failed Docker command):

| Cut off during | What is there | Next step |
|---|---|---|
| `backup` | settings and data unchanged, perhaps a `.partial` file or a work folder | run it again |
| `restore`, before the new volume is closed | current volume selected, perhaps closed; unfinished volume refused by `switch` | `resume` |
| `restore`, after that | current volume selected and closed; restored volume ready, perhaps still held by its own database: `switch` names it | `switch` or `resume` |
| `switch`, before the settings change | old volume selected and closed, perhaps no containers | `switch` again, or `resume` |
| `switch`, after the settings change | new volume selected, perhaps open and already written to; old one closed | `resume`, or `switch` to the old one |
| application does not start after `switch` | as above; the program stops and prints both commands | owner decides |

- **Package**: `manifest.json`, `dump.sql`, `SHA256SUMS`; format `dcms-backup` version 1; no password or setting inside.
  It is **not encrypted or signed**: the checksums find damage, not tampering. Restore only your own packages.
- **Accounts**: a backup uses a short-lived account with SELECT, a restore one with rights on that database only. The dump
  is loaded with `mysql --binary-mode`, so client commands inside it are not run.
- **Restore**: check the package; stop the application and close the current volume; take a safety backup; load into a new
  volume in a separate Compose project under fresh passwords that exist in memory only; dump it again and compare. Then
  give it the passwords of the settings file and, using them, run the migration, the foreign key checks and
  `python -m app.verify_data`, and start the application there once, with writes refused. The current volume is never written.
- **Pages left open across a restore** (Batch 05): after the comparison, every item of the new volume gets its revision
  raised by one random step, with `updated_at` unchanged. A write from a page that read such an item before the restore
  is then refused as stale (409 `STALE_DATA_VERSION`), also when the package holds the same revision. Item data is as in the
  package. Reloading every page after a `switch` stays required.
- **An ID is given out once in an installation** (Batch 05 closeout), for items, brands, manufacturers and tags, also when
  the entry was deleted and whichever volume was in use. `switch`, there or back, closes the current volume, reads its ID
  counters and raises those of the other volume above them, never down, before the settings name that volume. For this
  the other volume's database runs for a moment in a Compose project of its own, `<project>-switch-<hash of the volume>`; the volume stays closed. If
  that fails, the settings do not change, and `resume` goes on with the current volume. So a page from before a `switch`
  names an entry that is gone (404) or that it really showed. The changed settings are
  on the disk before the other volume is opened. **Not covered:** a volume put into the settings by hand
  instead of with `switch`; volumes between which an older version of this program switched already; brands,
  manufacturers and tags of a package from another installation (their stale check compares the time of the last change).
- **Write exclusion**: a closed volume refuses every account but root, also after a restart. If the application is
  started by hand meanwhile, it can show the data; writes get 503.
- **Going back** needs no special command: changes made since a switch stay in the volume that was left, and it can be
  switched to again.
- **One at a time**: a lock per Compose project in `.dcms-maintenance/`; run the program from one checkout with one
  settings file.

`compose.yaml` now names the database volume `${DCMS_DB_VOLUME:-<project>_mysql_data}`; the default is the name it had.

## 6. Known limits

- An export with more than 10,000 rows or above 20 MiB cannot be imported in one piece.
- XLSX cannot hold some code points (for example U+FFFF); such an export is refused (422), CSV and JSON work.
- Rows of an import are bound to a preview, which is no proof that a person looked (there is no login).
- The backup program has not been run end to end on Linux.
- A killed `restore` can leave its containers, network and unfinished volume; all carry the label `dcms.restore_id`. The
  program names a volume or container that is in the way and removes neither.
- Kept volumes use disk space until the owner removes them.
- The volume must have a name that starts with `<project>_mysql_`, as the default and every restored one have. With
  another `DCMS_DB_VOLUME` the program refuses to start.
- If someone starts the old database by hand in the middle of a `switch`, the program stops and names the way on:
  `docker compose down` (never with `-v`), then `resume`.
- All volumes have the passwords of the settings file. After changing passwords by hand, a volume left earlier still has
  the old ones, so switching to it fails and says how to go back. A leaked password stays valid in it.
- Someone who works as MySQL root by hand is not stopped by a closed volume.

## 7. Cover images (CA-02) — IMPLEMENTED

DECISIONS D27, P3-08, P3-09. This is a required part of EXT-01, not work for after the photo feature. Implemented in
Phase 3 Batch 02 in `scripts/dcms_backup.py`.

**Unchanged**: the CLI, package format version 1 and its three files, one MySQL volume, restore into a new volume,
`switch` and `resume`, no web restore. `model_covers` is part of the same consistent dump as the items. A package is not
encrypted and then contains the photos.

**Capacity**

- The approved new limit is **12 GiB for the uncompressed `dump.sql`**. It is not a limit of the ZIP file or of the MySQL
  volume, and no claim that it is enough for every future collection.
- It applies to every step alike: dump, packaging (ZIP entries above 4 GiB included), package validation, unpacking,
  the safety backup before a restore, reading and checksums as a stream, and any other size or time limit on the way.
- No step holds a whole dump in memory.
- Free disk space is checked before the work, for the dump, the package, temporary copies and the new volume.
- The limit is checked before packaging. Too large or too little space is a clear error that says what to do.
- A failure leaves nothing that looks like a valid backup. The program removes only incomplete files of its own run, never
  an existing backup, and the database in use stays as it is.
- A package is written, opened again and checked inside a temporary folder `dcms-work-…` next to its destination and gets
  its name only then. A restore unpacks into such a folder in `--output` too, never into the temporary folder of the
  system. A killed program can leave it; the next `backup`, `restore`, `switch` or `resume` removes exactly that folder.
- The size is estimated from what MySQL reports, before anything is written. With Docker Desktop the program sees the free
  space of Docker's virtual disk, not that of the real disk below it: keep both free.
- If the safety backup cannot be made, the restore stops before the new volume is created, and `resume` continues with
  the current data.

**Older and newer packages**

- A schema 2 package can be restored; the migration then raises it to schema 3. Its items have no cover.
- A program that expects schema 2 refuses a schema 3 package.
- After loading, image bytes and digests are compared with each other and with the package. A difference fails the
  restore; the data in use is not touched.

**Older volumes.** A volume left before the upgrade still has schema 2, and an application that expects schema 3 does not
become ready on it. It must go through the regular migration and then `resume`. The commands are in the
[README](../../README.md) and part of the recovery drill.

**Measured** on 2026-12-24 with Docker Desktop on Windows and 6,500 synthetic covers of 178 KB on average: dump 2.32 GB,
two bytes per byte of cover; backup 529 s, 3.4 GiB of disk at most next to the package; the program used 29 MiB of memory for backup and
restore. The time goes mostly into `docker exec`, which moved about 7 to 10 MiB/s here, so a dump near the limit can take hours
to restore. **Not known yet**: the duration of a complete restore of this size (DECISIONS P3-12), ZIP compression and the
growth of the binary log. Photos of a real collection can differ.
