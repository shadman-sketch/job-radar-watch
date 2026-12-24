# Discovery v2: switches and rollback

Merging adds code only. With the committed `data/settings.json`, both switches are off and the daily run writes the same files as before.

| Setting in `data/settings.json` | Value | Effect |
|---|---|---|
| `discovery_mode` | absent or `"v1"` | Off (default) |
| | `"shadow"` | Also writes `results/v2/`. Existing files stay the same |
| | `"v2"` | `results/latest.json` becomes the v2 list; the old list is kept as `results/latest_v1.json`. `results/open_now.json` also gains the v2 jobs (old one: `open_now_v1.json`), because the dashboard closes a saved job that is missing from it |
| `reader_fixes` | absent or `false` | Current Phenom and Oracle readers (default) |
| | `true` | Corrected readers. This changes what the current list reads too |

## When v2 has a problem

The normal results are always saved first. Then the run turns **red**, so GitHub sends its usual failure email, and the reason appears in three places: the run page, an error note on the run, and `results/v2/status.json`.

| What goes wrong | What you see |
|---|---|
| v2 crashes, cannot be loaded or did not run | Red run with the error and the step it failed in |
| It finishes but the numbers look wrong (listings lost, far fewer sources or jobs than the last good run) | Red run with the numbers |
| A private or unknown field gets into the output | Red run. Nothing from v2 is published |
| `discovery_mode` is misspelled | Red run that lists the allowed values |
| The corrected readers cannot be loaded | Red run. The current readers are used |

After a failure the files in `results/v2/` are those of the last good run. `status.json` says so with `"ok": false`, `last_good` and `failures_in_a_row`. **Anything that reads v2 output must check `status.json` first.**

## Privacy

`checker/v2/guard.py` lists every field v2 may write. Anything else stops publication. To also check for your own name, address or numbers, save them one per line as a repository secret called `PRIVACY_TERMS`; they are never printed. `python tests/privacy_check.py --history` checks every branch, old version and commit.

**Note:** the daily workflow also starts when `checker/` changes on `main`, so merging starts one normal run straight away.

**Before merging on the website:** GitHub signs web merges with your account's email address. Turn on "Keep my email addresses private" in your GitHub email settings first.

## Rollback

1. **Switch off (no code change):** remove `discovery_mode` and `reader_fixes` from `data/settings.json` and commit. The next run is the old behaviour.
2. **Remove the code:** `git revert -m 1 <merge commit>` for a merge commit, or `git revert <commit>` for a squash merge, then push. Later daily results are kept.
3. **Last resort:** `claude/rollback-2026-12-23` holds `main` as it was before this work (a60d46a). Restore only the code from it, so that newer results are not lost: `git checkout origin/claude/rollback-2026-12-23 -- checker .github data/settings.json && git commit -m "Restore checker before v2"`, and delete `checker/v2`.

After any rollback, run the workflow by hand once and check that `results/summary.md` shows a normal number of companies answered.

**After switching v2 off:** `open_now.json` goes back to the old filters, so the dashboard's morning update would mark saved v2 jobs as closed. Before switching off, stop that rule for jobs v2 supplied.

## Tests

```
python checker/v2/test_v2.py                         # rules
python tests/test_default_off.py <checkout of main>  # default settings and shadow leave production results unchanged
python tests/test_guard.py                           # what the output guard stops
python tests/test_integration.py <checkout of main>  # the real daily workflow steps, with faults (needs pyyaml)
python tests/privacy_check.py --history              # no credentials or personal details in files or history
```
