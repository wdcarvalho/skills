---
name: browse-opencode
description: Use when you need to drive the person's real browser (Edge/Chrome on Windows) from WSL/OpenCode for any task other than front-end QA - open a site, click, fill a form, read a page, take a screenshot, operate a dashboard. Covers starting the local `browse` relay, pairing the OpenCode Browse extension, confirming the connection, and the common errors (browser.disconnected, the WSL Tailscale address, small tab/zoom). Also use when the person says "use my browser", "open it in my Chrome/Edge", or complains that you cannot browse. To test front-end screens end to end, use the qa-front-opencode skill.
---

# The person's real browser, from WSL

The harness exposes `browser.*` tools, but they only work when an OpenCode desktop client calls `attach` on the session.
In a session created by T3/CLI that does not happen, and every command dies with `[browser.disconnected]`.
The path that works is the **OpenCode Browse** extension + the `@opencode/browse` relay, which this WSL reaches through the shared loopback (`networkingMode=mirrored`).

Start browsing only when `browse status` says `connected: true`.
After the first `[browser.disconnected]`, follow this skill instead of retrying `browser.*`.

## Setup

1. **Install the relay** (only once per machine):

```bash
mkdir -p ~/.local/share/opencode-browse && cd ~/.local/share/opencode-browse
npm i @opencode/browse@0.1.5 --silent
./node_modules/.bin/browse version
```

Done when `browse version` prints `0.1.5`.
To track the version of the installed extension, see its `manifest.json` (step 5).

2. **Open the relay to the network and generate a pairing code**:

```bash
./node_modules/.bin/browse set hostname 0.0.0.0
```

Done when it prints `Pairing code XXXX-XXXX` and a list of addresses.
Write the code down: it is valid for 10 minutes and only once.
To generate another one, `browse pair --wait-seconds 8`.
This also starts the relay.

**Persistence (important: it is not per session).** Pairing is not redone on every use: it is stored under XDG and lasts forever:

| What | Where | Survives |
|---|---|---|
| `hostname` | `~/.config/browse/config.json` | reboot |
| relay token + `instanceId` | `~/.local/share/browse/relay-token`, `relays/19988/relay.json` | reboot |
| tokens of the paired browsers | `~/.local/share/browse/browser-tokens.json`, `browsers.json` | reboot |

And the relay **starts by itself on the first browser command** (`browse tabs`, `navigate`, …).
Verified: after the process was killed, running `browse tabs` brought the relay back with a new pid and the extension reconnected without a new code.

Practical consequence: `browse status` does **not** start the relay; it only reports.
If it shows `"running": false`, run `browse tabs` before concluding that it is broken.

3. **Pick the address that WINDOWS reaches**: this is where almost everyone gets it wrong.
With mirrored networking the loopback is shared, so `127.0.0.1:19988` works.
The WSL Tailscale IP does **not** work: it is a different node of the tailnet and Windows does not route to it.
Confirm from the Windows side, always through a `.ps1` file (`cmd.exe /c "powershell ..."` echoes the command instead of running it and gives you a false negative):

```bash
tmp=$(cmd.exe /c "echo %TEMP%" | tr -d '\r')
cat > "$tmp/probe-browse.ps1" <<'EOF'
foreach ($h in @('127.0.0.1')) {
  "$h => " + (Test-NetConnection -ComputerName $h -Port 19988 -WarningAction SilentlyContinue).TcpTestSucceeded
}
EOF
cmd.exe /c "powershell -NoProfile -ExecutionPolicy Bypass -File $(wslpath -w "$tmp/probe-browse.ps1")"
```

Done when `127.0.0.1 => True`.
The Windows `%TEMP%` avoids the mistake of using the WSL `$USER`, which is not the same user as on Windows.

4. **The person pairs the extension** (only they can): **OpenCode Browse** icon → *advanced* → **Relay address** `127.0.0.1:19988` → **Pairing code** from step 2 → **Connect**.
If the field already points to another relay (e.g. a server), write down the old value to restore it at the end.

5. **Confirm**:

```bash
./node_modules/.bin/browse tabs          # wakes the relay up if it is stopped
./node_modules/.bin/browse status --json | head -20
```

Done when `"connected": true`, `"pairingState": "connected"` and a browser is listed (`"browsers": ["Edge on ..."]`).
If `not-seen` shows up, Edge never tried to connect: wrong address (go back to step 3).
`unpaired`/`untrusted`: the code expired, generate another one.

## Driving the browser

```bash
B=~/.local/share/opencode-browse/node_modules/.bin/browse
$B navigate https://example.com          # opens a tab and returns the numeric id
$B snapshot --tab 123                     # tree with refs e12, e13...
$B click --json '{"tab":123,"ref":"e12"}'
$B fill  --json '{"tab":123,"ref":"e5","value":"value"}'
$B eval  --tab 123 "location.href"
$B screenshot --tab 123 --output /tmp/print.png
$B tabs                                   # available tabs
```

Always use `--json` for values that contain `=`, `[`, `]` or quotes: the positional parser fails with `--x needs a value` and similar errors.

For multi-step flows use `browse execute --json '{"tab":123,"code":"..."}'`, which provides a Playwright-style `page` (`goto`, `click`, `evaluate`, `waitForTimeout`, `getByRole`) plus `browse.<tool>()`.
`context.newCDPSession` does **not** exist in that sandbox.

## Pitfalls

- **Small tab / tiny text**: `Control+0` resets the zoom; and if the window is taller than the monitor (dpr 1.5 on a 1440 screen), the bottom buttons end up out of reach.
  Pin it with `browse emulate --json '{"tab":N,"viewport":{"width":1400,"height":820}}'` and restore it with `{"viewport":"reset"}`.
- **Closing the debugging bar disconnects all of the agent's tabs.** If they vanish with "The user dismissed the browser's debugging bar", ask the person to click the extension button on the tab again.
- **An idle tab closes by itself** (default 10 min). Adjust it with `browse settings --json '{"set":{"idleMinutes":60}}'`.
- **The agent's tabs open in the person's window** by default (`window: current`). If they complain about a separate window, `--set '{"window":"current"}'`.
- **Several profiles/browsers**: only one browser can use a relay; `status` shows the id (e.g. `Edge on <profile>`).
  Conflict = `browse settings` on the other one, or close the extension there.
- **Cookies and sessions**: it is the person's real profile, so login/MFA/reCAPTCHA belong to them.
  Use `browse handoff "text"` to ask them to solve something only a human can do, instead of trying to guess.
- **Multiple accounts** (e.g. AWS): "select the session" screens show up when the browser holds more than one login.
  Click the right option by `role=button[name="..."]`, never by coordinate.

## Tearing down

Ask first, because it changes the person's environment:

```bash
B=~/.local/share/opencode-browse/node_modules/.bin/browse
pid=$($B status --json | sed -n 's/.*"pid": *\([0-9]\+\).*/\1/p' | head -1)
kill "$pid"          # the pid comes from status itself; a pgrep pattern does not catch the relay binary
```

And remind them to restore the extension's **Relay address** to the previous value.

## Diagnostics

The installed extension, address and pairing live in:

```bash
"D=/mnt/c/Users/<user>/AppData/Local/Microsoft/Edge/User Data/Default/Local Extension Settings/mfnicocicmmlkpjnaffgihfjhdgjkdjg"
strings "$D"/*.log | grep -E 'agentRelayAddress|agentRelayAttached' | tail -5
```

This shows which relay the extension points to (`agentRelayAddress`, format `ip:19988`).
It is useful when `status` says `not-seen` and you need to know where it is dialing.
Extension id: `mfnicocicmmlkpjnaffgihfjhdgjkdjg` (OpenCode Browse).
