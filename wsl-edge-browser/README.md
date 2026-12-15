# wsl-edge-browser

**Drives a real Edge on Windows from WSL over CDP with `playwright-core`, for browser automation and regression tests when Playwright's bundled Chromium cannot launch.**

It exists for WSL machines where Chromium fails to start because of missing system libraries (`libnss3`/`libnspr4`) and sudo is not available.
Instead of installing those libraries, it launches the Windows Edge with `--remote-debugging-port` and connects Playwright to it over `connectOverCDP`, which works when WSL uses `networkingMode=mirrored`.

## Why use it

- **No sudo and no extra browser:** reuses the Edge already installed on Windows.
- **Full Playwright API:** the same `page`, `locator`, `expect`-style checks, `pageerror`, `screenshot`, `newContext`, viewport emulation, and `hasTouch` touch emulation as a normal Playwright run.
- **Fast and deterministic:** scripts talk directly to the browser over CDP in one local Node process. Good for repeated runs across many viewport sizes, parallel suites, and regression flows.
- **Isolated profile:** runs on a temporary profile (`%TEMP%\edge-cdp-wsl`), so it never touches the person's cookies, sessions, or open tabs.
- **Visible debugging when needed:** with the default launch the Edge window is visible on the Windows desktop, so the person can watch the test; adding `--headless=new` makes it invisible.
- **Extras:** tab audio capture through `getDisplayMedia` without the manual source picker (`TAB_CAPTURE_TITLE`).

## When to use it

Use it when:

- You need to automate or test a local/staging web app from WSL and Playwright's bundled Chromium fails to open.
- You need a full regression suite: multiple pages in parallel, several viewport sizes, keyboard/mouse/touch emulation, console/page errors, and screenshots.
- The target does not require the person's logged-in session (localhost, HML, public pages).
- You want the person to watch the browser window while the test runs.
- You need `getDisplayMedia` tab capture in an automated flow.

## Difference from `browse-opencode`

Both skills drive a Windows browser from WSL, but they solve different problems:

| | `wsl-edge-browser` (this skill) | [`browse-opencode`](../browse-opencode/) |
|---|---|---|
| Browser | Fresh Edge with an isolated `%TEMP%` profile, launched by the skill | The person's own Edge/Chrome window and profile |
| Connection | Playwright `connectOverCDP` on port `9333` | OpenCode Browse extension + `@opencode/browse` relay on port `19988` |
| Sessions / logins | None; clean profile | The person's real cookies, SSO, MFA, extensions |
| API | Full Playwright API in a local Node script | `browse` CLI + sandboxed `page` through `execute` |
| Speed | Fast: direct CDP, one process, easy parallelism | Slower: each call goes through the relay and sandbox |
| Best for | Automated regression, multi-viewport tests, touch emulation, deterministic runs | Tasks on authenticated systems, operating what the person is seeing, workflows that need human handoff |
| Setup | `playwright-core` in `~/.cache/claude-run-drivers` | Relay installed, extension paired, `browse status` connected |
| Safety | Does not touch the person's browser data | Acts in the person's real browser, with their permissions |

Short rule of thumb:

- **Automated test / local or staging app / many viewports / speed** -> `wsl-edge-browser`.
- **"Open it in my browser", logged-in dashboard, SSO/MFA, human-in-the-loop** -> `browse-opencode`.
- For report-only front-end QA on the person's real browser, use [`qa-front-opencode`](../qa-front-opencode/), which builds on `browse-opencode`.

## Requirements

- Windows Edge at `%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe`.
- WSL with `networkingMode=mirrored` in `.wslconfig`.
- WSL interop enabled (`cmd.exe` reachable from WSL).
- `playwright-core` installed once:

```bash
npm i --prefix ~/.cache/claude-run-drivers playwright-core@1.56.1 --silent
```

## Files

| File | Purpose |
|---|---|
| `SKILL.md` | Behavior and rules loaded by the agent (English). |
| `edge.sh` | `start` / `stop` the CDP Edge instance on `CDP_PORT` (default `9333`). |
| `cdp.cjs` | Small CLI for `pages`, `nav`, `shot`, `text`, `click`, `fill` against the running Edge. |

## Quick start

```bash
~/.claude/skills/wsl-edge-browser/edge.sh start
node ~/.claude/skills/wsl-edge-browser/cdp.cjs nav http://localhost:5183
node ~/.claude/skills/wsl-edge-browser/cdp.cjs shot http://localhost:5183 /tmp/print.png
~/.claude/skills/wsl-edge-browser/edge.sh stop
```

Multi-step script:

```js
const { createRequire } = require('node:module')
const req = createRequire(process.env.HOME + '/.cache/claude-run-drivers/')
const { chromium } = req('playwright-core')

const browser = await chromium.connectOverCDP('http://localhost:9333')
const page = await browser.contexts()[0].newPage()
await page.setViewportSize({ width: 1536, height: 900 })
await page.goto('http://localhost:5183', { waitUntil: 'networkidle' })
// assertions, clicks, screenshots...
await page.close()
process.exit(0)
```

## Installation

Copy the folder into the agent's skills directory:

```bash
cp -r wsl-edge-browser ~/.claude/skills/
```

## Gotchas

- `browser.close()` only disconnects; close Edge with `Browser.close` via `browser.newBrowserCDPSession()` (`edge.sh stop` does it).
- Extensions enforced by policy can still open modals; navigate straight to the final URL and avoid `evaluate` if `SecurityError` appears.
- Use `page.addLocatorHandler(...)` for async modals that intercept clicks.
- Use `TAB_CAPTURE_TITLE=<title>` to auto-select a tab for `getDisplayMedia`.
- One Edge per port; run `edge.sh stop` before `start` to pick up new flags.
- `lsof`/`ss -p` may not show the PID on this WSL; store the PID when starting servers.

## License

No license set so far. If you want to reuse it, open an issue to talk.
