# Fast and regression modes

The `deep` mode is the runbook in `SKILL.md` and the only one allowed on the first run of a screen.
This file only applies when the person asked for `fast` or `regression`.

## Fast

Only valid with a previous `map.json` of the same screen, pointed to by the person or found in the output directory.
It reruns the map without rethinking the screen:

- Reuses the recorded targets (`role=...[name="..."]`), the inventory and the expected behaviors from the map, without rewriting the charters.
- Runs `scripts/check-screen.sh` on every screen of the inventory, same as deep: the sweeps are cheap and they are what catch visual regressions.
- Uses `snapshot` with `find`, `interactive` or `delta` instead of the full one, and takes a screenshot only when something fails.
- Checks the observable final state of each feature, and never marks `ok` just because the click worked.
- Falls back to the deep runbook, for that feature, when the target no longer exists, the expected behavior changed or the screen changed structure. Record the reason in `limits`.
- A target that is missing because of a known injected failure or a transient error is not a screen change: recover (retry, reload), check that the screen reacted as the spec asks, and carry on in fast mode.
- Updates `map.json` with what changed.

Fast mode shortens the execution path, not the proof criterion: `scripts/check-run.sh` is still mandatory.

## Regression

With `regression <previous report>`, use the `map.json` in the same folder as the previous report.
Without a `map.json`, rebuild the map from the previous report's `coverage` and `issues[].repro_steps`, write the charters and save the new `map.json`.
Run the same map and compare: `fixed since the baseline`, `new since the baseline` and `still open`, by feature ids and issue signature.
Compare only against the same coverage.
