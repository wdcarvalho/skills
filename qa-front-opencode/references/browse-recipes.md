# OpenCode Browse recipes for QA

Commands checked against `browse <tool> --help` and run in two real QA rounds with relay 0.1.5 and extension 0.3.1.

```bash
B=~/.local/share/opencode-browse/node_modules/.bin/browse
```

Use `--json` when the value contains `=`, `[`, `]` or quotes.
`N` is the numeric tab id (e.g. `1109559897`) returned in `"tab"` by `tabs new` or `navigate`. It is not an index: `tab:1` fails with `Tab 1 isn't a browse tab`.

The browser is the person's real profile: it sends whatever cookies it has to the target, including on `127.0.0.1` (sessions from other local apps show up in the headers). The network capture already replaces the values with `[redacted]`, but never write headers into `evidence/`.

## Open and orient

Open the empty tab first, so the console and network captures start before the screen loads.
`allowedOrigins` confines the tab to the tested origin: loopback requires an exact entry.
`keepOpen` keeps the tab from closing due to idleness in a long QA.

```bash
$B tabs new --json '{"allowedOrigins":["http://localhost:3000"],"keepOpen":true}'
$B navigate --json '{"tab":N,"url":"http://localhost:3000/screen"}'
$B snapshot --tab N
$B snapshot --json '{"tab":N,"interactive":true}'
$B snapshot --json '{"tab":N,"find":"Save","context":2}'
$B snapshot --json '{"tab":N,"delta":true}'
$B wait_for --json '{"tab":N,"text":"expected text"}'
```

- Flags with a value (`--find`, `--depth`, `--context`) fail in the positional parser with `needs a value`: always pass them through `--json`.
- `wait_for` on a text that was already on the screen before the action answers immediately and reads the old state (e.g. "Page 1 of" after re-sorting). Wait for something that only exists after the action: the first expected item of the new order, the new text, or the disappearance of a text that only existed before (`textGone` with the first old item).
- The `wait_for` time limit is `timeout` in milliseconds (default 10 s). `timeoutMs` is silently ignored.
- Long wait (background processing, AI, queue): do several waits of up to 90 s in sequence, each in its own command, instead of a `timeout` larger than the shell limit (120 s).
- `wait_for` accepts `ms` for a short settling pause (e.g. after a double click, for both requests to go out). Use it only before a positive check, never as proof.
- A `wait_for` timeout is not a verdict: before classifying, read the console since `lastSeq` and stop the probe's network capture. A 500 or a hanging request is usually the real cause.
- `snapshot` with `delta` or `diff` shows only what changed since the last one, useful in fast mode.
- `snapshot` is limited to `<main>` by default. A dialog, drawer or popover rendered outside it only shows up with `"within":"body"`; a CSS selector in `within` does not work in this version.
- A role-and-name selector uses the accessible name. When it does not match the visible label (a combobox showing its current value, for example), use the ref from the most recent `snapshot`.

## Console and network (start before navigating to the tested screen)

```bash
$B console --json '{"tab":N,"action":"start"}'
$B console --json '{"tab":N,"action":"read","errorsOnly":true}'
$B console --json '{"tab":N,"action":"read","since":42}'
$B console --json '{"tab":N,"action":"stop"}'

$B network --json '{"tab":N,"action":"start","bodies":false}'
$B network --json '{"tab":N,"action":"status"}'
$B network --json '{"tab":N,"action":"stop"}'
```

- `console read` returns `seq`, `type`, `text`, `source`, `url`, `line`. Keep the `lastSeq` of each read and use it in `since` to get only what is new in the probe.
- `console read` removes the read entries by default. To read without clearing, pass `"clear":false`. Copy what is evidence into `evidence/` right after reading.
- The console capture stays on for the whole run; the network capture is one per probe.
- `network` has no partial read: `status` only returns counters and the exchanges only come on `stop`. That is why the pattern is `start` before the probe and `stop` right after, writing the relevant exchanges into `evidence/`.
- `network start` with `bodies:false` avoids recording response bodies, which keeps personal data out of the report. Credentials already come as `[redacted]`.
- One network capture per tab, up to 1000 exchanges. If one is already active, stop it before starting another.
- `stop` returns the exchanges under the `exchanges` key, each with `request`, `response` (optional) and `durationMs`.
- An exchange without the `response` key was still pending or was aborted at `stop`: treat `response` as optional when reading, and use `durationMs` to measure how long it went without a response.
- In a synthetic environment, `bodies:true` is allowed to compare counts (how many items the API returned against how many the screen shows), but the body never goes into `evidence/` or into the report: record only the count and the relevant fields.
- Stop the console capture at the end of the run.

```bash
$B console --json '{"tab":N,"action":"read","since":42,"clear":false}'
$B network --json '{"tab":N,"action":"start","bodies":false,"resourceTypes":["XHR","Fetch","Document"]}'
```

## Actions

Since almost every probe goes back to the clean URL, and navigating invalidates refs, the default is targeting by stable selector (`selector`, CSS or Playwright, e.g. `role=button[name="Save"]`).
A ref (`e12`) is only valid between two `snapshot`s with no navigation in between. The error `Unknown snapshot ref` means the page navigated: take a new `snapshot`.

```bash
$B click --json '{"tab":N,"selector":"role=button[name=\"Save\"]"}'
$B click --json '{"tab":N,"selector":"role=button[name=\"Save\"]","clickCount":2}'
$B select --json '{"tab":N,"selector":"role=combobox[name=\"Status\"]","values":["Active"],"by":"label"}'
$B fill --json '{"tab":N,"selector":"role=textbox[name=\"Name\"]","value":"synthetic text"}'
$B click --json '{"tab":N,"ref":"e12"}'
$B fill --json '{"tab":N,"ref":"e5","value":"synthetic text"}'
$B select --json '{"tab":N,"ref":"e7","values":["Cancelled"],"by":"label"}'
$B press --json '{"tab":N,"key":"Tab"}'
$B hover --json '{"tab":N,"ref":"e9"}'
$B scroll --json '{"tab":N,"to":"bottom"}'
$B dialog --json '{"tab":N,"action":"dismiss"}'
```

Prefer refs from the `snapshot` or targeting by role and name.
Never coordinates.
`fill` uses the `value` key (or `checked` for a checkbox), exactly one of the two per field.
`select` uses `values` (a list) and `by`. Prefer `by:"label"` with the visible text: the "All" option often has an empty value, and `values:["All"]` without `by:"label"` selects nothing, which looks like a product bug without being one.
In JSON, boolean flags are `true`/`false` (`"clear":false`), equivalent to `--no-clear` on the command line.

## Uploading a file

`upload` only accepts files inside the relay's allowed folders (e.g. `/tmp`). A file under `/mnt/c/...` must be copied first, and the copy is deleted at the end:

```bash
mkdir -p /tmp/qa-upload && cp "/mnt/c/Users/<user>/Documents/file.pdf" /tmp/qa-upload/
$B upload --json '{"tab":N,"selector":"input[type=file]","files":["/tmp/qa-upload/file.pdf"]}'
rm -rf /tmp/qa-upload
```

Check the exact field names with `browse upload --help`.

## Evidence

```bash
$B screenshot --tab N --output REPORT_DIR/evidence/issue-001-result.png
$B screenshot --json '{"tab":N,"ref":"e12"}' --output REPORT_DIR/evidence/issue-001-element.png
$B screenshot_diff --tab N
$B recording --json '{"tab":N,"action":"start"}'
```

- `--path` and `--output` save the file; use one of the two.
- `labels:true` numbers the visible controls in the image and returns their selectors, useful to show the target of the bug.
- Screenshot names: `issue-NNN-before.png`, `issue-NNN-step-K.png`, `issue-NNN-result.png`.
- To crop only the problem region (and leave personal data out), use an element screenshot by ref or `clip`.
- `screenshot_diff` compares against a baseline screenshot saved earlier, useful in visual regression.
- Video recording only when the screenshot does not show the problem (animation, transition, transient state).

## Mechanical sweeps

The normal path is `scripts/check-screen.sh <tab> <id> [selector]`, which runs `sweep.js` and `layout.js`, takes the screenshot and writes everything into `evidence/`.
The commands below are for running a single script on its own, for example inside a probe.
`layout.js` accepts a scope: `$B eval --tab N "(() => { const SCOPE = '[role=dialog]'; return $(cat $R/layout.js); })()"`.

```bash
R=~/.claude/skills/qa-front-opencode/references
$B eval --tab N "$(cat $R/sweep.js)"
$B eval --tab N "$(cat $R/dialog-focus.js)"
$B press --json '{"tab":N,"key":"Tab"}'
$B eval --tab N "$(cat $R/focus-visible.js)"
```

- `sweep.js` returns `contrast` (measured and minimum ratio, color, background, how many occurrences), `clipped` (`svg-text`, `cut` or `ellipsis`), `unnamedControls`, `imagesWithoutAlt`, `horizontalScroll` and `liveMessages`.
- Contrast over a background with an image or gradient is skipped: check those by eye, in the screenshot.
- To wait for a toast instead of reading by luck: `$B wait_for --json '{"tab":N,"selector":"[data-sonner-toast], [role=alert], [role=status]","timeout":5000}'`, then the sweep.
- `focus-visible.js` measures the focused element with and without focus and returns `indicatorVisible` and the properties that changed (`outline`, `boxShadow`, color, background).
- The three scripts already replace emails and phone numbers with `[REDACTED]`; a person's name still has to be masked by you.
- `dialog-focus.js` returns `dialogOpen`, `focusInsideDialog`, `focusOnBody` and the focused element.
  To wait for the dialog to close: `$B wait_for --json '{"tab":N,"selector":"[role=dialog]","state":"hidden"}'`.

## Responsiveness and preferences

The `mobile:true` mode of `emulate` is not reliable in this version (it returns `deviceScaleFactor: 0` and widths that do not match the request).
Every emulation runs in a dedicated tab: open it with `tabs new` only for that, emulate, measure, take the screenshot and close it with `tabs close` as soon as you finish.
The emulation does not undo reliably and leaves the page shrunk in the corner of the window, in view of whoever is watching the browser.
Emulate the width with `mobile:false` and `deviceScaleFactor:1`, and measure the usable area afterwards:

```bash
$B emulate --json '{"tab":N,"viewport":{"width":390,"height":844,"deviceScaleFactor":1,"mobile":false}}'
$B eval --tab N "[innerWidth, innerHeight, document.documentElement.scrollWidth]"
$B emulate --json '{"tab":N,"colorScheme":"dark"}'
```

- If `innerWidth` does not land within a few pixels of the request, adjust the width and measure again. Record the requested and the measured values in `run.viewport`.
- Only classify a responsiveness problem with `innerWidth` measured close to the target. A wrong width because of the emulation is an environment limit, not a finding.
- `scrollWidth` larger than `innerWidth` indicates horizontal page scroll.
- To prove the network error path (load or save without a connection): `$B emulate --json '{"tab":N,"offline":true}'`, perform the action, check the error message on the screen, then `{"tab":N,"offline":false}`.
- `viewport:"reset"` does not reliably restore the original size: do not try to restore it, close the dedicated tab.

## Direct reading and long flows

```bash
$B eval --tab N "document.title"
$B execute --json '{"tab":N,"code":"..."}'
```

`execute` takes the code through `--json '{"tab":N,"code":"..."}'` or `--file`. `--code '...'` fails with `needs a value`.
Inside `execute`, the code runs outside the page: `document` and `window` do not exist there (`ReferenceError: document is not defined`). To read the DOM, use `await page.evaluate(() => ...)`.

Use `eval` to read page state.
Never use `eval` to trigger the action under test: that skips the user's real path.

`snapshot` does not show field values. To reread what was filled in before saving:

```bash
$B eval --tab N "[...document.querySelectorAll('input,select,textarea')].map(e => [e.labels?.[0]?.innerText || e.name || e.id, e.value])"
```

To read the current URL after an action: `$B eval --tab N "location.href"`.
To read text the `snapshot` omits: `$B eval --tab N "document.querySelector('main, body').innerText"`.

`eval` returns the result JSON-encoded (a string comes in quotes).
Return objects and lists directly from the expression, without `JSON.stringify`: that way a single `json.load` is enough. With `JSON.stringify` in the expression, the output comes encoded twice and needs `json.loads(json.load(sys.stdin))`.
A long expression with spread and arrow functions breaks easily inside shell quotes: pass it through `execute --file -` with a heredoc.
To reuse the value in another command, decode it first:

```bash
url=$($B eval --tab N "location.href" | python3 -c "import json,sys; print(json.load(sys.stdin))")
```

## Browser back and forward

There is no history tool, and keyboard shortcuts do not navigate.
Use the `page` from `execute`:

```bash
$B execute --json '{"tab":N,"code":"await page.goBack(); return page.url();"}'
$B execute --json '{"tab":N,"code":"await page.goForward(); return page.url();"}'
```

## Closing

```bash
$B tabs close --tab N
```

Close only the tabs you opened.

## Asking for human help

```bash
$B handoff "Log in on this tab and click Continue"
```
