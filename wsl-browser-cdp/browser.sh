#!/usr/bin/env bash
# Windows Chromium-based browser (Edge or Chrome) driveable from WSL via CDP, with an isolated temporary profile.
# Usage: browser.sh start [edge|chrome] | stop
# Env: CDP_BROWSER (auto|edge|chrome|/path/to/chromium), CDP_PORT (9333),
#      CDP_PROFILE (default <browser>-cdp-wsl), CDP_HEADLESS (0|1),
#      TAB_CAPTURE_TITLE (optional), CLAUDE_DRIVERS_DIR (optional)
set -euo pipefail

CDP_PORT=${CDP_PORT:-9333}
CDP_BROWSER=${CDP_BROWSER:-auto}
PROFILE_OVERRIDE=${CDP_PROFILE:-${EDGE_PROFILE:-}}
DRIVERS=${CLAUDE_DRIVERS_DIR:-$HOME/.cache/claude-run-drivers}

cdp_up() { curl -sf "http://localhost:$CDP_PORT/json/version" >/dev/null; }

win_localappdata() {
  local p
  p=$(cmd.exe /c "echo %LOCALAPPDATA%" 2>/dev/null | tr -d '\r' || true)
  if command -v wslpath >/dev/null 2>&1 && [ -n "$p" ]; then
    wslpath -u "$p"
  fi
}

find_edge() {
  local p
  for p in \
    "/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
    "/mnt/c/Program Files/Microsoft/Edge/Application/msedge.exe"
  do
    [ -x "$p" ] && { echo "$p"; return 0; }
  done
  return 1
}

find_chrome() {
  local p lad
  local candidates=(
    "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
    "/mnt/c/Program Files (x86)/Google/Chrome/Application/chrome.exe"
  )
  lad=$(win_localappdata || true)
  [ -n "$lad" ] && candidates+=("$lad/Google/Chrome/Application/chrome.exe")
  for p in "${candidates[@]}"; do
    [ -x "$p" ] && { echo "$p"; return 0; }
  done
  return 1
}

pick_browser() {
  local req="${1:-auto}" p name
  case "$req" in
    auto|"")
      if p=$(find_edge); then echo "edge:$p"; return 0; fi
      if p=$(find_chrome); then echo "chrome:$p"; return 0; fi
      return 1
      ;;
    edge)
      p=$(find_edge) || return 1
      echo "edge:$p"
      return 0
      ;;
    chrome)
      p=$(find_chrome) || return 1
      echo "chrome:$p"
      return 0
      ;;
    *)
      if [ -x "$req" ]; then
        name=chromium
        case "$(basename "$req" | tr '[:upper:]' '[:lower:]')" in
          *msedge*) name=edge ;;
          *chrome*|*chromium*) name=chrome ;;
        esac
        echo "$name:$req"
        return 0
      fi
      return 1
      ;;
  esac
}

start() {
  local req="${1:-$CDP_BROWSER}" choice name bin profile temp
  if cdp_up; then
    echo "CDP already up at http://localhost:$CDP_PORT"
    return 0
  fi
  if ! choice=$(pick_browser "$req"); then
    case "$req" in
      edge) echo "FAILED: Edge not found. Checked Program Files and Program Files (x86)." >&2 ;;
      chrome) echo "FAILED: Chrome not found. Checked Program Files, Program Files (x86), and %LOCALAPPDATA%." >&2 ;;
      *) echo "FAILED: no supported browser found (Edge or Chrome). Set CDP_BROWSER=edge|chrome|/path/to/chromium." >&2 ;;
    esac
    return 1
  fi
  name="${choice%%:*}"
  bin="${choice#*:}"
  profile="${PROFILE_OVERRIDE:-${name}-cdp-wsl}"
  temp=$(cmd.exe /c "echo %TEMP%" 2>/dev/null | tr -d '\r' || true)
  if [ -z "$temp" ]; then
    echo "FAILED: could not resolve Windows %TEMP% (is WSL interop enabled?)." >&2
    return 1
  fi
  local args=(
    --remote-debugging-port="$CDP_PORT"
    --user-data-dir="$temp\\$profile"
    --disable-extensions
    --disable-sync
    --no-first-run
    --no-default-browser-check
    --autoplay-policy=no-user-gesture-required
  )
  [ "${CDP_HEADLESS:-0}" = "1" ] && args+=(--headless=new)
  [ -n "${TAB_CAPTURE_TITLE:-}" ] && args+=(--auto-select-tab-capture-source-by-title="$TAB_CAPTURE_TITLE")
  setsid nohup "$bin" "${args[@]}" about:blank >/dev/null 2>&1 < /dev/null &
  for _ in $(seq 1 30); do
    if cdp_up; then
      echo "CDP up at http://localhost:$CDP_PORT (browser: $name, profile: $profile)"
      return 0
    fi
    sleep 1
  done
  echo "FAILED: CDP did not respond. Check networkingMode=mirrored in .wslconfig." >&2
  return 1
}

stop() {
  cdp_up || { echo "CDP browser already closed"; return 0; }
  node -e '
    const { createRequire } = require("node:module")
    const req = createRequire(process.argv[1] + "/package.json")
    req("playwright-core").chromium.connectOverCDP(process.argv[2])
      .then((b) => b.newBrowserCDPSession())
      .then((session) => session.send("Browser.close"))
  ' "$DRIVERS" "http://localhost:$CDP_PORT"
  echo "CDP browser closed"
}

cmd="${1:-}"
shift || true
case "$cmd" in
  start) start "${1:-}" ;;
  stop) stop ;;
  *) echo "usage: $0 start [edge|chrome] | stop" >&2; exit 2 ;;
esac
