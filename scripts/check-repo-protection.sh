#!/usr/bin/env bash
# Verifies .gitignore and .dockerignore with synthetic files only.
#   bash scripts/check-repo-protection.sh
# Needs docker and a local redis:7.4-alpine image (used only as a small base).
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "${BASH_SOURCE[0]}")/.."
fail=0

echo "== .gitignore: must be ignored"
ignored=(list.xls list.XLSX list.XlSx list.csv LIST.CSV list.Tsv a/b/list.ods 模型清單.xlsx
  backup.sql DUMP.SQL dump.sql.gz x.Dump x.BAK x.backup x.db x.SQLite3 volume.TAR.GZ x.7z x.Zip app.LOG
  .env .ENV .env.local prod.Env .env.credentials key.PEM
  backups/a.json Imports/a.json exports/a.json data/a.json private/a.json private-data/a.json runtime/a.json
  frontend/data/a.json db/dump.sql db/migrations/dump.sql tests/fixtures/real.csv tests/dump.sql)
for p in "${ignored[@]}"; do
  git check-ignore -q --no-index "$p" || { echo "FAIL not ignored: $p"; fail=1; }
done
echo "checked ${#ignored[@]} paths"

echo "== .gitignore: must stay trackable"
allowed=(.env.example db/migrate.py db/migrations/001_init.sql tests/upgrade/legacy_compose.sql
  tests/upgrade/legacy_k8s.sql tests/fixtures/synthetic_models.csv tests/fixtures/synthetic_models.xlsx
  tests/fixtures/synthetic_seed.sql frontend/app.js docs/notes.md)
for p in "${allowed[@]}"; do
  if git check-ignore -q --no-index "$p"; then echo "FAIL wrongly ignored: $p"; fail=1; fi
done
echo "checked ${#allowed[@]} paths"

tracked_ignored="$(git ls-files -ci --exclude-standard)"
[[ -z "$tracked_ignored" ]] || { echo "FAIL tracked files match ignore rules:"; echo "$tracked_ignored"; fail=1; }

echo "== .dockerignore: build context"
canaries=(frontend/synthetic_private.XLSX frontend/synthetic_private.json frontend/synthetic_dir/list.csv
  inventory-service/app/synthetic_private.csv order-service/app/synthetic_private.env
  shared/smart_shared/synthetic_private.sql db/synthetic_private.dump synthetic_private.xlsx)
for p in "${canaries[@]}"; do
  [[ ! -e "$p" ]] || { echo "refusing to overwrite existing file: $p"; exit 1; }
done
cleanup() {
  rm -f "${canaries[@]}"
  rmdir frontend/synthetic_dir 2>/dev/null || true
  docker image rm dcms-ctx-probe >/dev/null 2>&1 || true
}
trap cleanup EXIT
mkdir -p frontend/synthetic_dir
for p in "${canaries[@]}"; do echo "synthetic canary" > "$p"; done

printf 'FROM redis:7.4-alpine\nCOPY . /ctx\n' | docker build -q -t dcms-ctx-probe -f - . >/dev/null
context="$(docker run --rm --entrypoint sh dcms-ctx-probe -c 'cd /ctx && find . -type f | sed "s#^\./##"' | tr -d '\r' | sort)"
echo "files in context: $(wc -l <<<"$context")"

if grep -q synthetic_ <<<"$context"; then echo "FAIL canary reached the build context:"; grep synthetic_ <<<"$context"; fail=1; fi
untracked="$(comm -23 <(echo "$context") <(git ls-files | sort))"
[[ -z "$untracked" ]] || { echo "FAIL untracked files in context:"; echo "$untracked"; fail=1; }
required="$(git ls-files 'shared/smart_shared/*.py' 'inventory-service/app/*.py' 'order-service/app/*.py' \
  'frontend/*' db/migrate.py db/requirements.lock.txt 'gateway/*.conf' '*-service/requirements.lock.txt' | sort)"
missing="$(comm -13 <(echo "$context") <(echo "$required"))"
[[ -z "$missing" ]] || { echo "FAIL required files missing from context:"; echo "$missing"; fail=1; }

[[ $fail -eq 0 ]] && echo "repository protection: OK" || { echo "repository protection: FAILED"; exit 1; }
