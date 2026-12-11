#!/usr/bin/env bash
# Put a "Dada Sonifier" app on the Desktop: double-click = start (no Terminal).
#   tools/install_desktop_app.sh            (uses this Mac's name on the network)
#   tools/install_desktop_app.sh m4-1       (name shown to the other computers)
set -euo pipefail
cd "$(dirname "$0")/.."
DIR="$(pwd)"
APP="$HOME/Desktop/Dada Sonifier.app"

# 1) Per-machine settings (not on GitHub): the name other computers see
if [ "${1:-}" != "" ]; then
  if [ -f dada.local.env ] && grep -q '^export DADA_NAME=' dada.local.env; then
    sed -i '' "s/^export DADA_NAME=.*/export DADA_NAME=\"$1\"/" dada.local.env
  else
    echo "export DADA_NAME=\"$1\"" >> dada.local.env
  fi
fi

# 2) The app: start the sonifier in the background unless it is already running
SCRIPT=$(cat <<EOF
on run
  set alreadyRunning to (do shell script "pgrep -f [g]enerate_sound.py >/dev/null && echo yes || echo no")
  if alreadyRunning is "no" then
    -- only run.sh goes to the background ('cd && run &' would keep this app waiting forever)
    do shell script "cd " & quoted form of "$DIR" & " && (nohup ./run.sh > /dev/null 2>&1 < /dev/null &)"
  end if
end run
EOF
)
rm -rf "$APP"
osacompile -o "$APP" -e "$SCRIPT"

# 3) A sound-wave icon instead of the default script icon (if the system has one)
ICON="/System/Applications/Utilities/Audio MIDI Setup.app/Contents/Resources/AppIcon.icns"
if [ -f "$ICON" ]; then
  cp "$ICON" "$APP/Contents/Resources/applet.icns"
  touch "$APP"
fi

echo "Created: $APP"
[ -f dada.local.env ] && echo "Settings: $(cat dada.local.env | tr '\n' ' ')"
