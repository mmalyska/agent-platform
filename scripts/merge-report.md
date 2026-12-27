# merge-report

[merge-report](merge-report) sends one push a day with what agents merged. It uses no model. Stage 4 of the merge policy,
decision D6 ([plan](../docs/plans/merge-policy/stage-4/plan.md)). The agent image installs it as `/usr/local/bin/merge-report`.

**The repositories** are those in mode `merge` in `agent-rules/repositories.yaml` on the default branch of
`mmalyska/agent-platform`, read at every run (like `merge-gate`). The script knows no repository by name: a repository switched
to `merge` is in the next report, with no other change. The switch `merging:` is not read; the report tells what was merged.

**The interval.** The windows are consecutive, from one 20:00 up to, not including, the next, by the clock of `MERGE_REPORT_TZ`
(default `Europe/Warsaw`; daylight saving time is handled). The run at 20:00 reports the 24 hours before it, so a merge at 21:00
is in the next day's report: none is lost and none is reported twice. Without `--date` it reports the latest window that has
ended (before 20:00: the one that ended yesterday); `--date D` reports the window that ends at 20:00 on D.

It asks GitHub (`gh pr list --state merged`, searched by the dates around the window) for each repository and keeps the pull
requests that an agent merged (`mergedBy` is in `MERGE_REPORT_BOTS`, default `agent-rosie`) inside the window.

- **A window with merges** sends one ntfy push: the title is `Agents merged <n> PR(s) up to <date> 20:00`, the body one line per
  pull request, `<owner/repo>#<n> <title> <url>`, in the order of the merge across all repositories. The same text goes to
  standard output.
- **A window without merges** sends nothing and prints nothing.
- **No repository in mode `merge`** (the list as it is until the first one is switched) is a valid list: the run asks GitHub
  nothing, sends nothing, prints nothing and exits 0. The file works with and without the `merging:` line.
- Merges by the owner do not count; they are not what the report is for.
- Without `NTFY_URL` and `NTFY_TOKEN` it only prints. `--dry-run` prints and never sends.
- Exit code 1 (so a schedule shows the failure): the list cannot be read, is not YAML, or has no `repositories:` map; `gh` fails for a repository (the others are still
  reported); a repository returns 1000 results in the search, so the list may be incomplete; ntfy does not answer `200`.

## Tests

`bash scripts/test-merge-report.sh` uses a fake `gh` and `curl` (and the real `yq`): a window with merges (two repositories, the
owner's merge, the borders of the window), a repository added to the list, two successive scheduled runs with an evening merge
reported once, a window without merges, a list with no repository in mode `merge` (with and without `merging:`), a list without
`merging:`, a failing repository, an unreadable or unusable list, a full result page, `--dry-run`, a missing
or bad `--date`.

## Schedule (the owner's steps)

Paseo keeps schedules in its daemon, not in a file of the repository, so there is nothing under `.paseo/` for this task. The
plan puts the schedule in the trial pod, at 20:00 Europe/Warsaw. Create it once, in the trial pod's Paseo:

1. Make sure the pod has `gh` logged in as `agent-rosie` (or any account that reads the repositories), `NTFY_URL` and
   `NTFY_TOKEN` (the agent image already sets the last two for `agent-ntfy`), and `yq` and `jq`. No list of repositories is needed: it comes from `repositories.yaml`.
2. Create a schedule: cron `0 20 * * *`, time zone `Europe/Warsaw`, running the command `merge-report` in the trial pod
   (Paseo's `create_schedule`, or the Schedules screen). If Paseo's schedules only start an agent and cannot run a command,
   use a prompt that says: "Run `merge-report` and end. Change nothing." and keep the agent's mode read-only.
3. Try it once with `run_schedule_once`, or by hand: `merge-report --dry-run`.

To stop the reports, pause or delete the schedule. Nothing else depends on it.
