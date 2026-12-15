---
name: wsl-edge-browser
description: Use to open, drive, test, or screenshot a web app in the browser from WSL on this machine when Playwright's bundled Chromium will not launch (missing libnss3/libnspr4, no sudo) - opens the Windows Edge with CDP and drives it with playwright-core. Also covers tab audio capture (getDisplayMedia) without the manual picker. For the person's real logged-in browser, use the browse-opencode skill instead.
---

# Real browser from WSL (Edge via CDP)

Playwright's bundled Chromium does not launch in this WSL (`libnspr4.so: cannot open shared object file`), and installing the libs needs sudo.
Instead, the Windows Edge opens with `--remote-debugging-port` and the WSL `playwright-core` connects to it with `connectOverCDP`.
This works because WSL is set to `networkingMode=mirrored`: the Edge sees the WSL `localhost` and vice versa.
The Edge window appears on the user's Windows desktop, so tell them before opening it.
This runs on an isolated temporary profile (`%TEMP%\edge-cdp-wsl`), not the person's own profile; for their real browser with their sessions, use [`browse-opencode`](../browse-opencode/).

Paths are relative to this folder (`~/.claude/skills/wsl-edge-browser/`).

## Prerequisite (once)

```bash
npm i --prefix ~/.cache/claude-run-drivers playwright-core@1.56.1 --silent
```

## Usage

```bash
~/.claude/skills/wsl-edge-browser/edge.sh start
node ~/.claude/skills/wsl-edge-browser/cdp.cjs nav http://localhost:5183
node ~/.claude/skills/wsl-edge-browser/cdp.cjs pages
node ~/.claude/skills/wsl-edge-browser/cdp.cjs click http://localhost:5183 "Sign in"
node ~/.claude/skills/wsl-edge-browser/cdp.cjs fill http://localhost:5183 Email e2e@example.test
node ~/.claude/skills/wsl-edge-browser/cdp.cjs text http://localhost:5183
node ~/.claude/skills/wsl-edge-browser/cdp.cjs shot http://localhost:5183 /tmp/print.png
~/.claude/skills/wsl-edge-browser/edge.sh stop
```

- The first argument after the command is the **URL prefix** of the target tab.
- `click` uses the exact visible text and ignores hidden elements.
- **Open the screenshot** before concluding anything.
- Variables: `CDP_PORT` (default `9333`), `EDGE_PROFILE` (profile folder under `%TEMP%`), `TAB_CAPTURE_TITLE` (auto-picks the tab for `getDisplayMedia` by title, e.g. `YouTube`).
- For multi-step flows with waits, write a `.cjs` script that loads `playwright-core` from `~/.cache/claude-run-drivers` with `createRequire` (see `cdp.cjs`) and call `chromium.connectOverCDP("http://localhost:9333")`.
- For headless runs, launch Edge through PowerShell with `--headless=new` added to the same flags; the CDP endpoint and the rest of the workflow stay the same.

## Gotchas

- **`browser.close()` only disconnects** on `connectOverCDP`; to close Edge send `Browser.close` through `browser.newBrowserCDPSession()` (`edge.sh stop` already does that).
- **Extensions can still arrive by policy** even with `--disable-extensions` (e.g. Language Reactor). They open modals over sites and break `page.evaluate` with `SecurityError ... cross-origin frame`. Navigate directly to the final URL and avoid `evaluate` on those sites.
- **Async modal intercepting clicks** (`... intercepts pointer events`): use `page.addLocatorHandler(closeButtonLocator, (b) => b.click())` instead of checking once.
- **Tab capture without the picker**: `TAB_CAPTURE_TITLE=YouTube edge.sh start` passes `--auto-select-tab-capture-source-by-title`; the click that calls `getDisplayMedia` must come from Playwright (a user gesture).
- **One Edge per port**: if `edge.sh start` says `CDP already up`, it is an old instance; `stop` and `start` to pick up new flags.
- **`lsof`/`ss -p` do not show the PID** of what listens on the port in this WSL; to stop servers, save the PID when starting them.
