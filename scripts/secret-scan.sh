#!/usr/bin/env bash
# Secret scanning with gitleaks (Docker image pinned by digest, run without network).
#   bash scripts/secret-scan.sh              tracked files of the working tree (what a commit/ZIP would contain)
#   bash scripts/secret-scan.sh some.zip     contents of a ZIP
#   bash scripts/secret-scan.sh --history    full git history (findings are redacted)
# Exit codes: 0 no finding, 1 findings, 2 the planted token was missed, 3 the scanner did not run properly.
set -euo pipefail
export MSYS_NO_PATHCONV=1
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/scripts/worktree-files.sh"
hp() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else echo "$1"; fi; }
IMAGE="ghcr.io/gitleaks/gitleaks:v8.28.0@sha256:cdbb7c955abce02001a9f6c9f602fb195b7fadc1e812065883f695d1eeaba854"

WORK="$(mktemp -d)"; CONTROL="$(mktemp -d)"; trap 'rm -rf "$WORK" "$CONTROL"' EXIT
# Gitleaks exits 1 for a finding by default, the same code as many failures. A code
# of its own keeps "found a secret" apart from "could not scan".
FOUND=42
scan() { docker run --rm --network none -v "$(hp "$1"):$2:ro" "$IMAGE" "${@:3}" --redact --no-banner --exit-code "$FOUND"; }

# Positive control: a scanner that cannot find a planted token proves nothing.
printf 'token = "ghp_%s"\n' "$(LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c 36 || true)" > "$CONTROL/planted.txt"
status=0; scan "$CONTROL" /scan dir /scan >"$WORK.control" 2>&1 || status=$?
if [[ $status -eq 0 ]]; then rm -f "$WORK.control"; echo "secret scan: the scanner missed a planted token"; exit 2; fi
if [[ $status -ne $FOUND ]] || ! grep -q 'leaks found: 1' "$WORK.control"; then
  cat "$WORK.control"; rm -f "$WORK.control"; echo "secret scan: the scanner failed on the control (exit $status)"; exit 3
fi
rm -f "$WORK.control"
echo "secret scan: planted token detected (exit $FOUND)"

result() {  # result <exit code of the real scan>
  case "$1" in
    0) echo "secret scan: no leaks found" ;;
    "$FOUND") echo "secret scan: LEAKS FOUND"; exit 1 ;;
    *) echo "secret scan: the scanner failed (exit $1)"; exit 3 ;;
  esac
}

status=0
if [[ "${1:-}" == "--history" ]]; then
  output="$(scan "$ROOT" /repo git /repo -v 2>&1)" || status=$?
  echo "$output"
  # A scan that could not read the history reports zero commits and succeeds.
  if [[ $status -eq 0 ]] && ! grep -qE '(^|[^0-9])[1-9][0-9]* commits scanned' <<<"$output"; then
    echo "secret scan: no commit was scanned"; exit 3
  fi
  result "$status"; exit 0
elif [[ -n "${1:-}" ]]; then
  ZIP="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"  # resolve before changing directory
  (cd "$WORK" && unzip -q "$(hp "$ZIP")")
else
  # Copy only tracked + new non-ignored files, so local .env files are not "found".
  (cd "$ROOT" && worktree_files | tar --null -T - -cf - | tar -xf - -C "$WORK")
fi
scan "$WORK" /scan dir /scan -v || status=$?
result "$status"
