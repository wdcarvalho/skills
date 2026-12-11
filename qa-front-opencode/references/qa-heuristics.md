# QA heuristics: how to find the bug the happy path hides

The happy path almost always passes.
Bugs live in invariants nobody checked, in timing, in state, and in the mismatch between what the screen says and what actually happened.
For each feature, pick the heuristics that apply and record in the charter which ones you will use.

## 1. Oracles: how to know it is right

A probe without an oracle only proves that the click did not freeze.
Before acting, decide what you will compare.

| Oracle | How to apply it |
|---|---|
| Screen against network | Every success or error message on the screen has a matching request. "Saved" with a 4xx or 5xx response, or with no request, is a bug. A network error with no message on the screen is too. |
| Screen against server after reloading | After writing, reload and check that the data is there. What only exists in local state was not saved. |
| One view against another | If it changed in the detail, it has to change in the list, in the counter and in the filter. Check every view of the same data. |
| Count | The announced total ("23 results", "Page 2 of 3") matches what can be paged through. |
| Predicate | Every displayed item satisfies the applied filter. One item outside the filter is a bug, even if the rest is right. |
| Order | A sorted list is monotonic by the field's real type: number as number, date as date, text with accents. Check at least one digit rollover (9 to 10, 99,999 to 100,000). |
| Format | Currency, date, mask and unit in the spec's format, including at zero, large values and negatives. |

## 2. List and pagination invariants

- Go through every page and gather the items: each item appears exactly once, none repeated across pages, none missing, and the sum matches the total.
- Compare the last item of one page with the first of the next.
- Combine filter, search, sorting and page: does changing the filter on page 3 go back to page 1 or show an empty page?
- Sort in both directions and check the first and the last item.

## 3. Timing and concurrency

- **Fast filter changes:** change a filter and, before it finishes loading, change another one or type in the search. Once it settles, the list has to match the filters visible on the screen. Repeat a few times: a race shows up in only part of the attempts.
- **Double click and repeated click** on every button that writes or sends: count the requests on the network and the resulting items.
- **Action during loading:** click, navigate or close while the request is in flight.
- **Intermittent failure:** repeat the same action several times (at least 5) with the network capture on. Any status outside 2xx must have a visible and correct reaction on the screen. One failure in 5 attempts is a finding, with the rate.
- **Hanging request:** an exchange with no response after a few seconds. The screen must give feedback (loading, error, timeout) and cannot get stuck in a dialog or a button with no way out.
- **Arrival order:** when the screen shows something that does not match the visible filters, compare the last request sent with the last response that arrived. An old response arriving after the new one is a race, and it explains symptoms that look like a filter or search bug.

## 4. State, URL and navigation

- Reload in each relevant state (filter applied, page 2, detail open, sorting reversed) and compare with what the spec promises.
- Open the current link in a new tab.
- Use the browser's back and forward after changing filters and opening a detail.
- Read the URL after each action: it carries the promised state and nothing beyond it.

## 5. Edge states

- Empty: a filter or search with no result. Loading finishes and the empty message shows up.
- Error: network down (`emulate` with `offline: true`) during loading and during submission. The screen explains and offers a way out.
- Slow: the loading indicator appears and disappears, and the interface does not accept a duplicated action.
- One item, many items, the last item of the last page.

## 6. Input data that breaks things

Use on every text field, always with synthetic data:

- Accents and cedilla (`Conceição`), apostrophe (`D'Ávila`), quotes, hyphen, leading and trailing spaces.
- Long text (200 characters), emoji, pasting with a line break.
- Number: zero, negative, decimal with comma and with period, thousands separator, the exact limit, the limit plus one.
- Mask: paste already formatted, paste digits only, delete in the middle.

A value the spec says is valid has to save, show up the same in the list and survive a reload.

## 7. Dialogs and focus

- On open: focus goes inside the dialog.
- Esc closes it when the spec or the product standard asks for it.
- Tab cycles inside the dialog and does not escape to the page behind it.
- On close: focus returns to the button that opened it.
- Read the console right after opening and closing the dialog: an error that only shows up at that instant gets lost among the other readings.
- Cancel or back changes nothing; confirm changes everything it should (see the "one view against another" oracle).

## 8. Privacy (LGPD)

For every piece of personal data the screen handles (CPF, phone, email, address, bank data):

- Display: masked as the spec says.
- URL: never appears, not even after opening a detail or sharing a link.
- Console: never appears.
- Network: does not go in the query string; the response does not carry more than the screen needs. In a synthetic environment, turn on `bodies:true` only in the probe that opens the screen with the data and check whether the API already returns the masked value or the full value: a mask applied only on the screen, with the full data in the response, is a privacy finding. Record only the field names and the format, never the value.
- Error message: never echoes the data.

A privacy finding goes in as `privacy`, with high or critical severity, and the evidence records the format, never the value.

## 9. Responsiveness and accessibility

- 390 px, 768 px and desktop: nothing essential cut off, no horizontal page scroll, clickable targets large enough.
- Measure horizontal scroll: `browse eval "document.documentElement.scrollWidth > innerWidth"`.
- Every field with an accessible label (in the `snapshot`, a field with no name or with only a placeholder is a finding).
- Everything reachable and operable with the keyboard alone.

## 10. Before wrapping up

Ask for each feature: which of these families did I not try?
If an applicable family is left without a probe, run the probe or record in `limits` why you did not.
