# Issue taxonomy and per-screen checklist

Adapted from `qa/references/issue-taxonomy.md` of garrytan/gstack (MIT), with a privacy category added and the category list unified with the scoring.

## Severity

Use the highest applicable severity and record the impact and whether a workaround exists.

| Level | Criterion |
|---|---|
| critical | Blocks the main flow, loses or corrupts data, takes the screen down, or exposes personal data to someone who should not see it. |
| high | An important feature is broken or unusable, with no workaround. |
| medium | Works with a noticeable problem; a workaround exists. |
| low | A cosmetic, text or polish detail, with no loss of the task. |

Calibration for accessibility, so that two runs give the same severity:
- **medium:** prevents or seriously hinders completing a task by keyboard or screen reader across the whole application (no focus indicator in navigation, a control unreachable by keyboard, an unnamed control on a main action).
- **low:** a one-off problem that does not prevent the task (contrast of secondary text, focus that does not return to a dialog's trigger, a clipped chart label).
- A raw technical message next to friendly handling is **low**; with no friendly handling at all, **medium**.

Calibration for layout:
- **medium:** an overlap or overflow that hides text or a control, or leaves a control unreachable.
- **low:** misalignment, different spacing between equal items, text touching the border, an element that overflows without hiding anything.

## Categories

Each issue has one primary category.
A root cause goes into only one category.

| Category | Examples |
|---|---|
| visual | Broken layout, broken image, z-index, font and color off the pattern, alignment, dark theme, clipped text. |
| functional | Button with no effect, broken link, wrong validation, wrong redirect, state not persisted, race condition, wrong search or filter, wrong sorting. |
| ux | Confusing navigation, no loading indicator, no feedback, vague error, destructive action without confirmation, dead end. |
| content | Typo, outdated text, wrong label, missing empty state, clipped text. |
| performance | Slow loading (more than 3 s without feedback), stuck scrolling, layout shift, more than 50 requests on the screen, heavy image. |
| console | Unhandled exception, 4xx or 5xx request, CORS, mixed content, CSP violation, deprecation. |
| accessibility | Image without alt, field without a label, broken keyboard, focus trap, incorrect ARIA, contrast, invisible focus. |
| privacy | Personal data shown to someone who should not see it, personal data in a URL, console or response without need, missing mask. |

## Per-screen checklist

For each screen, cover:

- **Visual sweep:** the whole screen loaded, with no broken item.
- **Each control:** click every button, link, tab, menu and sort.
- **Fields:** empty, invalid, minimum and maximum limit, long text, special characters, pasting a value, mask and formatting.
- **Lists and tables:** empty, one row, many rows, pagination, filters alone and combined, sorting, search with no result.
- **Actions:** double click, cancel, confirm, browser back, reload in the middle of the flow.
- **States:** loading, API error, success, no permission, expired session, empty, content overflow.
- **Keyboard:** Tab, Shift+Tab, Enter, Esc, visible focus, focus order.
- **Console and network:** new errors after each interaction, 4xx and 5xx responses, resources that failed to load.
- **Responsiveness:** mobile, tablet and desktop width with `browse emulate`.
- **Navigation:** direct link with parameters, back and forward keeping the state.
- **Authentication limits:** access without a session and without permission, without switching accounts or ending the person's session.
- **Privacy:** personal data shown, masked as the spec asks, absent from the URL and from error messages.
