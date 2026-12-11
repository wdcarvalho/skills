#!/usr/bin/env bash
# Starts the OpenCode Browse relay and prints the address + pairing code.
# Usage: ./setup.sh            (installs if needed, opens to the network, shows status)
#        ./setup.sh status     (status only)
#        ./setup.sh stop       (stops the relay)
set -euo pipefail

DIR="${OPENCODE_BROWSE_DIR:-$HOME/.local/share/opencode-browse}"
BIN="$DIR/node_modules/.bin/browse"
PORT="${OPENCODE_BROWSE_PORT:-19988}"

install_relay() {
	[ -x "$BIN" ] && return 0
	echo "installing @opencode/browse in $DIR"
	mkdir -p "$DIR"
	( cd "$DIR" && npm i @opencode/browse@0.1.5 --silent )
}

probe_windows() {
	local tmp
	tmp=$(cmd.exe /c "echo %TEMP%" 2>/dev/null | tr -d '\r') || return 0
	[ -n "$tmp" ] || return 0
	local winpath
	winpath=$(wslpath -w "$tmp" 2>/dev/null) || return 0
	cat > "$tmp/probe-browse.ps1" <<-EOF
	foreach (\$h in @('127.0.0.1','$HOST_IP')) {
	  "\$h => " + (Test-NetConnection -ComputerName \$h -Port $PORT -WarningAction SilentlyContinue).TcpTestSucceeded
	}
	EOF
	echo "-- reachability from Windows --"
	cmd.exe /c "powershell -NoProfile -ExecutionPolicy Bypass -File $(wslpath -w "$tmp/probe-browse.ps1")" 2>/dev/null | tr -d '\r'
}

case "${1:-setup}" in
setup)
	install_relay
	"$BIN" set hostname 0.0.0.0
	HOST_IP=$(hostname -I | awk '{print $1}')
	probe_windows
	echo
	echo "Pair the extension with:  Relay address 127.0.0.1:$PORT"
	echo "New code when needed: $BIN pair --wait-seconds 8"
	"$BIN" status --json | head -12
	;;
status)
	install_relay
	"$BIN" tabs >/dev/null 2>&1 || true   # a browser command wakes the relay up; status alone does not
	"$BIN" status --json
	;;
stop)
	[ -x "$BIN" ] || { echo "relay not installed"; exit 0; }
	pid=$("$BIN" status --json 2>/dev/null | sed -n 's/.*"pid": *\([0-9]\+\).*/\1/p' | head -1)
	if [ -n "${pid:-}" ]; then kill "$pid" && echo "relay $pid stopped"; else echo "no relay running"; fi
	;;
*)
	echo "usage: $0 [setup|status|stop]" >&2
	exit 2
	;;
esac
