# Discovery v2: switches and rollback

Merging adds code only. With the committed `data/settings.json`, both switches are off and the daily run writes the same files as before.

| Setting in `data/settings.json` | Value | Effect |
|---|---|---|
| `discovery_mode` | absent or `"v1"` | Off (default) |
| | `"shadow"` | Also writes `results/v2/`. Existing files stay the same |
| | `"v2"` | `results/latest.json` becomes the v2 list; the old list is kept as `results/latest_v1.json` |
| `reader_fixes` | absent or `false` | Current Phenom and Oracle readers (default) |
| | `true` | Corrected readers. This changes what the current list reads too |

An error inside v2 is caught and logged, and the normal results are kept.

**Note:** the daily workflow also starts when `checker/` changes on `main`, so merging starts one normal run straight away.

## Rollback

1. **Switch off (no code change):** remove `discovery_mode` and `reader_fixes` from `data/settings.json` and commit. The next run is the old behaviour.
2. **Remove the code:** `git revert -m 1 <merge commit>` for a merge commit, or `git revert <commit>` for a squash merge, then push. Later daily results are kept.
3. **Last resort:** `claude/rollback-2026-12-23` holds `main` as it was before this work (a60d46a). Restore only the code from it, so that newer results are not lost: `git checkout origin/claude/rollback-2026-12-23 -- checker .github data/settings.json && git commit -m "Restore checker before v2"`, and delete `checker/v2`.

After any rollback, run the workflow by hand once and check that `results/summary.md` shows a normal number of companies answered.

## Tests

```
python checker/v2/test_v2.py                         # rules
python tests/test_default_off.py <checkout of main>  # default settings and shadow leave production results unchanged
python tests/privacy_check.py                        # no credentials or personal details in tracked files
```
