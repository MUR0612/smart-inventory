#!/usr/bin/env bash
# Verifies .gitignore and .dockerignore with synthetic files only.
#   bash scripts/check-repo-protection.sh
# The first build-context test works on a temporary copy. The second one puts
# synthetic SQL files into this folder, builds the application the normal way,
# and removes the files and the image it created. It never opens or overwrites an
# existing file. Do not run it while the test suite is running. Needs docker.
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export LC_ALL=C.UTF-8
source scripts/worktree-files.sh
fail=0
# Prints those of the given paths that Git ignores, sorted.
matching() { printf '%s\0' "$@" | { git check-ignore --no-index -z --stdin || [[ $? -eq 1 ]]; } | tr '\0' '\n' | sort; }

echo "== .gitignore: must be ignored"
ignored=(list.xls list.XLSX list.XlSx list.csv LIST.CSV list.Tsv a/b/list.ods 模型清單.xlsx
  backup.sql DUMP.SQL dump.sql.gz x.Dump x.BAK x.backup x.db x.SQLite3 volume.TAR.GZ x.7z x.Zip app.LOG
  .dcms-maintenance/owner.env.restore-0a1b2c3d sub/.dcms-maintenance/settings.txt.before-0a1b2c3d
  .env .ENV .env.local prod.Env .env.credentials key.PEM secrets/token.txt .secrets/token
  dcms-export-20260101-000000.json backups/a.json Imports/a.json exports/a.json data/a.json private/a.json private-data/a.json runtime/a.json
  frontend/data/a.json db/dump.sql db/migrations/dump.sql tests/fixtures/real.csv tests/dump.sql
  backend/app/list.csv backend/app/data/a.json backend/app/exports/list.xlsx backend/app/.env backend/app/notes.txt
  backend/app/core/__pycache__/x.pyc backend/app/__pycache__/x.py frontend/src/data/models.json
  frontend/src/list.csv frontend/src/.env.local frontend/node_modules/x/index.js frontend/dist/index.html
  frontend/coverage/index.html test-evidence/run/junit.xml .coverage playwright-report/index.html)
missed="$(comm -13 <(matching "${ignored[@]}") <(printf '%s\n' "${ignored[@]}" | sort))"
[[ -z "$missed" ]] || { echo "FAIL not ignored:"; echo "$missed"; fail=1; }
echo "checked ${#ignored[@]} paths"

echo "== .gitignore: must stay trackable"
allowed=(.env.example db/migrate.py db/migrations/001_init.sql tests/upgrade/legacy_compose.sql
  tests/upgrade/legacy_k8s.sql tests/fixtures/synthetic_models.csv tests/fixtures/synthetic_models.xlsx
  tests/fixtures/synthetic_seed.sql frontend/package-lock.json docs/notes.md
  backend/app/main.py backend/app/data/loader.py backend/app/exports/writer.py backend/app/runtime/x.py
  backend/requirements/runtime.lock.txt db/init/010-accounts.sh compose.yaml Dockerfile pyproject.toml
  frontend/src/main.tsx frontend/src/data/hooks.ts frontend/src/exports/Page.tsx frontend/src/i18n/zh-TW.json
  tests/backend/unit/test_config.py)
wrong="$(matching "${allowed[@]}")"
[[ -z "$wrong" ]] || { echo "FAIL wrongly ignored:"; echo "$wrong"; fail=1; }
echo "checked ${#allowed[@]} paths"

tracked_ignored="$(git ls-files -z -ci --exclude-standard | existing_paths | tr '\0' '\n')"
[[ -z "$tracked_ignored" ]] || { echo "FAIL tracked files match ignore rules:"; echo "$tracked_ignored"; fail=1; }

echo "== .dockerignore: approved migrations"
approved="$(tr -d '\r' < .dockerignore | sed -n 's#^!\(db/migrations/[^*?]*\.sql\)$#\1#p' | sort)"
present="$(worktree_files 'db/*.sql' | tr '\0' '\n' | sort)"
if [[ -z "$approved" || "$approved" != "$present" ]]; then
  echo "FAIL approved in .dockerignore (<) differs from the SQL files under db/ that Git would take (>):"
  diff <(echo "$approved") <(echo "$present") || true
  fail=1
fi
echo "approved: $(wc -l <<<"$approved")"

# Exactly what the image may be built from.
expected="$(
  {
    worktree_files 'backend/app/*.py' 'backend/app/services/reference/data/*.json' backend/requirements/runtime.lock.txt \
      backend/requirements/dev.lock.txt | tr '\0' '\n'
    worktree_files frontend/package.json frontend/package-lock.json frontend/index.html frontend/tsconfig.json \
      frontend/tsconfig.app.json frontend/vite.config.ts frontend/public/favicon.svg 'frontend/src/*.ts' 'frontend/src/*.tsx' \
      'frontend/src/*.css' 'frontend/src/assets/*.svg' 'frontend/src/assets/logos/*.png' \
      'frontend/src/i18n/*.json' \
      | tr '\0' '\n' | grep -vE '\.test\.tsx?$|^frontend/src/test/'
    printf '%s\n' "$approved"
  } | sort
)"
# Listed from inside the stream, so the names are exactly what a COPY could see.
build_context() {
  printf 'FROM scratch\nCOPY . /\n' | (cd "$1" && docker build -q -f - --output type=tar,dest=- .) \
    | tar -tf - | grep -v '/$' | sed 's#^\./##' | sort
}

echo "== .dockerignore: build context of a temporary copy"
work="$(mktemp -d)"
run_id="$(od -An -N4 -tx4 /dev/urandom | tr -d ' ')"
image="dcms-app:canary-$run_id"
created=()
cleanup() {
  if ((${#created[@]})); then rm -f -- "${created[@]}"; fi
  docker image rm "$image" >/dev/null 2>&1 || true
  rm -rf "$work" "${private:-}"
}
trap cleanup EXIT
worktree_files | tar --null -T - -cf - | tar -xf - -C "$work"
canaries=(.env .env.local synthetic_private.xlsx synthetic_backup.sql.gz db/synthetic_private.dump
  backend/.env backend/synthetic_private.csv backend/app/.env backend/app/synthetic_private.XLSX
  backend/app/synthetic_private.json backend/app/data/synthetic_list.csv backend/app/core/synthetic_key.pem
  backend/requirements/synthetic_notes.txt frontend/synthetic_private.json frontend/.env
  frontend/src/synthetic_private.json frontend/src/synthetic_private.csv frontend/src/data/synthetic_private.json
  frontend/public/synthetic_private.xlsx secrets/synthetic_token
  .git/synthetic_config tests/fixtures/synthetic_private.csv)
for p in "${canaries[@]}"; do mkdir -p "$work/$(dirname "$p")"; echo "synthetic canary" > "$work/$p"; done

context="$(build_context "$work")"
echo "files in context: $(wc -l <<<"$context"), canaries placed: ${#canaries[@]}"
if [[ -z "$context" || "$context" != "$expected" ]]; then
  echo "FAIL context (<) differs from the expected source files (>):"
  diff <(echo "$context") <(echo "$expected") || true
  fail=1
fi

echo "== .dockerignore: normal build of this folder"
marker="dcms-synthetic-canary-$run_id"
real=(db/synthetic_private_dump.sql db/init/synthetic_private_dump.sql db/migrations/synthetic_private_dump.sql
  db/migrations/999_synthetic_private_dump.sql backend/app/synthetic_private_dump.sql)
for p in "${real[@]}"; do
  [[ ! -e "$p" ]] || { echo "refusing to touch the existing file $p"; exit 2; }
  (set -o noclobber; echo "-- $marker" > "$p")
  created+=("$p")
done
for p in db/synthetic_private_dump.sql db/migrations/synthetic_private_dump.sql; do
  git check-ignore -q "$p" && [[ -z "$(git ls-files -- "$p")" ]] || { echo "FAIL $p is not ignored and untracked"; fail=1; }
done

context="$(build_context .)"
if [[ "$context" != "$expected" ]]; then
  echo "FAIL context of this folder (<) differs from the expected source files (>):"
  diff <(echo "$context") <(echo "$expected") || true
  fail=1
fi

private="$(mktemp -d)"
hp() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else echo "$1"; fi; }
for name in DB_NAME DB_APP_USER DB_APP_PASSWORD DB_MIGRATOR_USER DB_MIGRATOR_PASSWORD DB_ROOT_PASSWORD; do
  echo "DCMS_$name=unused"
done > "$private/env"
printf 'services:\n  app:\n    image: %s\n    build: { labels: { dcms.owner: test, dcms.run_id: "%s" } }\n' \
  "$image" "$run_id" > "$private/override.yaml"
docker compose -p "dcms-canary-$run_id" --env-file "$(hp "$private/env")" -f compose.yaml \
  -f "$(hp "$private/override.yaml")" build -q app >/dev/null

# Every file of the image is searched by name and, for the application, by content.
inside="$(docker run --rm --network none --user 0 "$image" sh -c "
  ls /srv/migrations | sed 's#^#db/migrations/#'
  find / -xdev -name '*synthetic_private*'
  grep -rl '$marker' /srv /tmp || true
  test -f /srv/static/index.html || echo 'no frontend in the image'
  find /srv/static -name '*.map' -o -name '*.ts' -o -name '*.tsx' -o -name '*.json'
  command -v node || true
  python -c 'from pathlib import Path; from app.db.migrations import load_migrations; print(\"loaded\", len(load_migrations(Path(\"/srv/migrations\"))))' 2>/dev/null || echo 'migrations not loadable'")"
wanted="$approved"$'\n'"loaded $(wc -l <<<"$approved")"
if [[ "$inside" != "$wanted" ]]; then
  echo "FAIL image content (<) differs from the approved migrations (>):"
  diff <(echo "$inside") <(echo "$wanted") || true
  fail=1
fi
echo "canaries in this folder: ${#real[@]}, image checked: $image"

[[ $fail -eq 0 ]] && echo "repository protection: OK" || { echo "repository protection: FAILED"; exit 1; }
