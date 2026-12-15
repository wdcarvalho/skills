---
name: wsl-browser-cdp
description: Use to open, drive, test, or screenshot a web app in a real Chromium-based browser on Windows (Edge or Chrome, auto-detected) from WSL on this machine when Playwright's bundled Chromium will not launch (missing libnss3/libnspr4, no sudo) - starts the browser with CDP on an isolated profile and drives it with playwright-core. Also covers tab audio capture (getDisplayMedia) without the manual picker. For the person's real logged-in browser, use the browse-opencode skill instead.
---

# Real Chromium browser from WSL (Edge or Chrome via CDP)

Playwright's bundled Chromium does not launch in this WSL (`libnspr4.so: cannot open shared object file`), and installing the libs needs sudo.
Instead, a Windows Chromium-based browser (Edge or Chrome) starts with `--remote-debugging-port` on an isolated temporary profile and the WSL `playwright-core` connects to it with `connectOverCDP`.
This works because WSL is set to `networkingMode=mirrored`: the browser sees the WSL `localhost` and vice versa.
The browser window appears on the user's Windows desktop, so tell them before opening it (set `CDP_HEADLESS=1` to hide it).
For the person's real browser with their cookies and sessions, use [`browse-opencode`](../browse-opencode/).

Paths are relative to this folder (`~/.claude/skills/wsl-browser-cdp/`).

## Prerequisite (once)

```bash
npm i --prefix ~/.cache/claude-run-drivers playwright-core@1.56.1 --silent
```

## Usage

```bash
~/.claude/skills/wsl-browser-cdp/browser.sh start
node ~/.claude/skills/wsl-browser-cdp/cdp.cjs nav http://localhost:5183
node ~/.claude/skills/wsl-browser-cdp/cdp.cjs pages
node ~/.claude/skills/wsl-browser-cdp/cdp.cjs click http://localhost:5183 "Sign in"
node ~/.claude/skills/wsl-browser-cdp/cdp.cjs fill http://localhost:5183 Email e2e@example.test
node ~/.claude/skills/wsl-browser-cdp/cdp.cjs text http://localhost:5183
node ~/.claude/skills/wsl-browser-cdp/cdp.cjs shot http://localhost:5183 /tmp/print.png
~/.claude/skills/wsl-browser-cdp/browser.sh stop
```

- `start` auto-detects Edge first, then Chrome. Force one with `browser.sh start chrome`, `browser.sh start edge`, or `CDP_BROWSER=chrome`. `CDP_BROWSER=/path/to/chromium` accepts another Chromium-based executable.
- The first argument after `cdp.cjs` is the **URL prefix** of the target tab.
- `click` uses the exact visible text and ignores hidden elements.
- **Open the screenshot** before concluding anything.
- Variables: `CDP_PORT` (default `9333`), `CDP_PROFILE` (profile folder under `%TEMP%`; defaults to `edge-cdp-wsl` or `chrome-cdp-wsl`), `CDP_HEADLESS=1` (invisible browser), `TAB_CAPTURE_TITLE` (auto-picks the tab for `getDisplayMedia` by title, e.g. `YouTube`).
- For multi-step flows with waits, write a `.cjs` script that loads `playwright-core` from `~/.cache/claude-run-drivers` with `createRequire` (see `cdp.cjs`) and call `chromium.connectOverCDP("http://localhost:9333")`.

## Browser support

- **Edge** and **Chrome** are auto-detected. Candidates: Edge under `Program Files` and `Program Files (x86)`; Chrome under `Program Files`, `Program Files (x86)`, and `%LOCALAPPDATA%`.
- Any other Chromium-based executable can be passed as an explicit path (`CDP_BROWSER=/path/to/browser`).
- Firefox and Safari are not supported: Playwright drives Firefox through its own WebDriver BiDi build, not CDP.

## Gotchas

- **`browser.close()` only disconnects** on `connectOverCDP`; to close the browser send `Browser.close` through `browser.newBrowserCDPSession()` (`browser.sh stop` already does that).
- **Extensions can still arrive by policy** even with `--disable-extensions` (e.g. Language Reactor). They open modals over sites and break `page.evaluate` with `SecurityError ... cross-origin frame`. Navigate directly to the final URL and avoid `evaluate` on those sites.
- **Async modal intercepting clicks** (`... intercepts pointer events`): use `page.addLocatorHandler(closeButtonLocator, (b) => b.click())` instead of checking once.
- **Tab capture without the picker**: `TAB_CAPTURE_TITLE=YouTube browser.sh start` passes `--auto-select-tab-capture-source-by-title`; the click that calls `getDisplayMedia` must come from Playwright (a user gesture).
- **One browser per port**: if `browser.sh start` says `CDP already up`, it is an old instance; `stop` and `start` to pick up new flags or switch browsers.
- **`lsof`/`ss -p` do not show the PID** of what listens on the port in this WSL; to stop servers, save the PID when starting them.
