#!/bin/bash
# Chrome をデバッグモードで起動する。
# Mac Mini 起動時に launchd から呼び出すか、手動で実行する。

CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEBUG_PORT=9222
USER_DATA_DIR="$HOME/.chrome-debug-profile"

if lsof -i :"$DEBUG_PORT" &>/dev/null; then
  echo "Chrome はすでにポート $DEBUG_PORT で起動しています。"
  exit 0
fi

mkdir -p "$USER_DATA_DIR"

"$CHROME" \
  --remote-debugging-port="$DEBUG_PORT" \
  --user-data-dir="$USER_DATA_DIR" \
  --no-first-run \
  --no-default-browser-check \
  &

echo "Chrome を起動しました (PID: $!)"
