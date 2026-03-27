#!/usr/bin/env bash
set -euo pipefail

DEST="$(pwd)"
echo "Repo: $DEST"

# Copy generate_sound.py from the source
SRC_FILE="/home/user/src/generate_sound.py"
TARGET="$DEST/src/generate_sound.py"

mkdir -p "$DEST/src"
cp -n "$SRC_FILE" "$TARGET"

# Symlink the existing environments if they exist
if [ -d "/home/user/coqui-env" ]; then
  ln -sfn "/home/user/coqui-env" "$DEST/coqui-env"
fi

if [ -d "/home/user/ollama-env" ]; then
  ln -sfn "/home/user/ollama-env" "$DEST/ollama-env"
fi

echo "Files organized. You can now run the sound generation script."

