# Job Radar Watch

Checks about 1,500 employers' career pages every morning for new IT support, help desk, service desk, desktop support, IT technician and security technician jobs in Dallas–Fort Worth or fully remote in the US.

## How it works

1. `checker/discover.py` works out which job system each company uses (Greenhouse, Lever, Ashby, Workday, Oracle, iCIMS, SmartRecruiters, Workable, Jobvite, UKG, ADP, Phenom, Eightfold…). Companies with no detectable system fall back to a page check in a headless browser.
2. `checker/run.py` pulls each company's openings, keeps titles and locations that fit, and reports only jobs it hasn't reported before (and only those posted in the last 3 days when the post date is known).
3. The GitHub Actions workflow is offered a slot every 4 hours and runs whenever the last completed check is over 10 hours old (about twice a day), then commits the results. GitHub often starts scheduled runs hours late, so this keeps fresh results available before the 6:52 AM Central dashboard run.
4. A Claude scheduled task reads `results/latest.json` each weekday morning, scores the jobs against the resume, and adds them to the Morning Job Radar dashboard.

## Files

| Path | What it is |
|---|---|
| `data/companies.csv` | The watchlist. Add a row to watch another company. |
| `data/resolved.json` | Which job system each company uses. |
| `data/boards.json` | Multi-company job boards checked daily (e.g. the a16z portfolio board). |
| `results/latest.json` | New matches from the last run. |
| `results/summary.md` | Readable summary of the last run. |
| `results/open_now.json` | Every currently open matching job at watched companies, new or not. |
| `results/status.json` | Per-company health: system, jobs seen, errors. |
| `results/seen.json` | Everything already reported, so nothing repeats. |
| `results/open_now.json` | Every open matching job at watched companies (used to confirm listings are still open). |
| `results/relocation.json` | Open matching roles in approved relocation metros (`data/settings.json`), kept separate so the files above keep their meaning. |

## Data contract (stable for other tools that read these files)

Other workflows (the dashboard's morning run, and a separate ChatGPT/Jarvis workflow) read these files, so changes are additive only: existing files, keys and value meanings stay as they are, and new information goes in new keys or new files.

- `latest.json`: `{run_at, date, count, jobs: [...]}`; each job has `company, board, priority, title, role_band, location, location_kind (dfw | remote | tx_metro | texas | unknown), url, canonical_url, req_id, posted (YYYY-MM-DD or null), first_seen, system`.
- `open_now.json`: `{date, count, jobs: [...]}` with the same job keys plus `posted_source, last_verified`.
- `status.json`: per company `{company, adapter, ok, state (ok | no_listings_found | failed), extracted, last_success, error, jobs, role_matches, matches, dupes, priority}`; `feed_error` (added Dec 2026) appears when a company's job feed failed and only a page check ran.
- `relocation.json` (added Dec 2026): `{date, note, count, jobs: [...]}`; each job has the `latest.json` keys except `location_kind`, plus `metro`.
- A page check never supplies a posted date, and a page that loads with no job links counts as `no_listings_found`, not success.

## Rolling back

Branch `claude/rollback-2026-12-22` holds the code exactly as it was before the Dec 22, 2026 fixes. To restore a file: `git checkout claude/rollback-2026-12-22 -- checker/run.py` (or any path), commit and push.

## Run by hand

Actions tab → **Daily watchlist check** → **Run workflow**. Tick "Re-detect the job system for every company" after a big change to the list.
