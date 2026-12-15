#!/usr/bin/env bash
# Windows Edge driveable from WSL via CDP, with an isolated temporary profile.
# Usage: edge.sh start | stop
# Env: CDP_PORT (9333), EDGE_PROFILE (edge-cdp-wsl), TAB_CAPTURE_TITLE (optional)
set -euo pipefail

CDP_PORT=${CDP_PORT:-9333}
PROFILE=${EDGE_PROFILE:-edge-cdp-wsl}
EDGE="/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
DRIVERS=${CLAUDE_DRIVERS_DIR:-$HOME/.cache/claude-run-drivers}

cdp_up() { curl -sf "http://localhost:$CDP_PORT/json/version" >/dev/null; }

start() {
  if cdp_up; then echo "CDP already up at http://localhost:$CDP_PORT"; return; fi
  [ -x "$EDGE" ] || { echo "FAILED: Edge not found at $EDGE" >&2; exit 1; }
  local temp
  temp=$(cmd.exe /c "echo %TEMP%" 2>/dev/null | tr -d '\r')
  local args=(--remote-debugging-port="$CDP_PORT" --user-data-dir="$temp\\$PROFILE"
    --disable-extensions --disable-sync --no-first-run --no-default-browser-check
    --autoplay-policy=no-user-gesture-required)
  [ -n "${TAB_CAPTURE_TITLE:-}" ] && args+=(--auto-select-tab-capture-source-by-title="$TAB_CAPTURE_TITLE")
  setsid nohup "$EDGE" "${args[@]}" about:blank >/dev/null 2>&1 < /dev/null &
  for _ in $(seq 1 30); do
    if cdp_up; then echo "CDP up at http://localhost:$CDP_PORT"; return; fi
    sleep 1
  done
  echo "FAILED: CDP did not respond. Check networkingMode=mirrored in .wslconfig." >&2
  exit 1
}

stop() {
  cdp_up || { echo "CDP Edge already closed"; return; }
  node -e '
    const { createRequire } = require("node:module")
    const req = createRequire(process.argv[1] + "/package.json")
    req("playwright-core").chromium.connectOverCDP(process.argv[2])
      .then((b) => b.newBrowserCDPSession())
      .then((session) => session.send("Browser.close"))
  ' "$DRIVERS" "http://localhost:$CDP_PORT"
  echo "CDP Edge closed"
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  *) echo "usage: $0 start|stop" >&2; exit 2 ;;
esac
