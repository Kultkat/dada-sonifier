#!/usr/bin/env bash
set -euo pipefail

# Safe cleanup helper: identify/move old project artifacts from $HOME into this repo.
# Default is DRY RUN. Pass --apply to actually move files.

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
HOME_DIR="$HOME"
DEST_DIR="$PROJECT_DIR/old_home_dropbox"
APPLY=0

if [[ "${1:-}" == "--apply" ]]; then
  APPLY=1
fi

echo "Project: $PROJECT_DIR"
echo "Home:    $HOME_DIR"
echo "Mode:    $([[ $APPLY -eq 1 ]] && echo APPLY || echo DRY-RUN)"
echo

mkdir -p "$DEST_DIR"

# Candidate patterns to move from $HOME to the project.
declare -a FILE_PATTERNS=(
  "generate_sound.py"
  "generate_sound_*.py"
  "generate_sound_backup*.py"
  "sound_debug*.log"
  "sound_v*.log"
  "pyttsx3"
  "random"
  "time"
  "packages.microsoft.gpg"
)

# Exclusions (never move/delete)
declare -a EXCLUDES=(
  "dada-sonifier" "coqui-env" "ollama-env" "tinyllama-gui"
  "Desktop" "Documents" "Downloads" "Music" "Pictures" "Public" "Templates" "Videos"
  ".cache" ".config" ".local" ".ssh" ".pki" ".dotnet" ".ollama"
)

is_excluded() {
  local base="$1"
  for e in "${EXCLUDES[@]}"; do
    [[ "$base" == "$e" ]] && return 0
  done
  return 1
}

move_one() {
  local src="$1"; local rel; rel="${src#"$HOME_DIR/"}"
  local base; base="$(basename "$src")"
  local dst="$DEST_DIR/$base"
  if [[ -e "$dst" ]]; then
    # avoid overwrite; add timestamp
    dst="$DEST_DIR/$(date +%Y%m%d_%H%M%S)_$base"
  end
  if [[ $APPLY -eq 1 ]]; then
    mv -v -- "$src" "$dst"
  else
    echo "DRY: mv -- '$src' '$dst'"
  fi
}

echo "Scanning $HOME_DIR for project artifacts..."
shopt -s nullglob dotglob
for pat in "${FILE_PATTERNS[@]}"; do
  for path in "$HOME_DIR"/$pat; do
    [[ -e "$path" ]] || continue
    base="$(basename "$path")"
    if is_excluded "$base"; then
      continue
    fi
    # Skip if already inside project dir
    case "$path" in
      "$PROJECT_DIR"/*) continue ;;
    esac
    move_one "$path"
  done
done

echo
echo "Done. Review actions above. To apply, re-run with --apply"
