# Worktree paths for security scans. Source this file from a script in the repository.
existing_paths() {
  local path
  while IFS= read -r -d '' path; do
    if [[ -e "$path" || -L "$path" ]]; then
      printf '%s\0' "$path"
    fi
  done
}

worktree_files() {
  git ls-files -z --cached --others --exclude-standard --deduplicate -- "$@" | existing_paths
}
