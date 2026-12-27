# merge-report

[merge-report](merge-report) sends one push a day with what agents merged. It uses no model. Stage 4 of the merge policy,
decision D6 ([plan](../docs/plans/merge-policy/stage-4/plan.md)). The agent image installs it as `/usr/local/bin/merge-report`.

It asks GitHub (`gh pr list --state merged`) for each repository in `MERGE_REPORT_REPOS` and keeps the pull requests that
an agent merged (`mergedBy` is in `MERGE_REPORT_BOTS`, default `agent-rosie`) within one calendar day by the clock of
`MERGE_REPORT_TZ` (default `Europe/Warsaw`, from 00:00 up to, not including, the next 00:00; daylight saving time is handled).
It knows no repository by name.

- **A day with merges** sends one ntfy push: the title is `Agents merged <n> PR(s) on <date>`, the body one line per pull
  request, `<owner/repo>#<n> <title> <url>`, in the order of the merge. The same text goes to standard output.
- **A day without merges sends nothing** and prints nothing.
- Merges by the owner do not count; they are not what the report is for.
- Without `NTFY_URL` and `NTFY_TOKEN` it only prints. `--dry-run` prints and never sends. `--date YYYY-MM-DD` reports another day.
- If `gh` fails for a repository, the others are still reported and the exit code is 1 (so a schedule shows the failure).
  A push that ntfy does not accept with `200` also exits 1.

## Tests

`bash scripts/test-merge-report.sh` uses a fake `gh` and `curl`: a day with merges (two repositories, the owner's merge, the
borders of the day), a day without, a failing repository, `--dry-run`, a bad date.

## Schedule (the owner's steps)

Paseo keeps schedules in its daemon, not in a file of the repository, so there is nothing under `.paseo/` for this task. The
plan puts the schedule in the trial pod, at 20:00 Europe/Warsaw. Create it once, in the trial pod's Paseo:

1. Make sure the pod has `gh` logged in as `agent-rosie` (or any account that reads the repositories), `NTFY_URL` and
   `NTFY_TOKEN` (the agent image already sets the last two for `agent-ntfy`), and the variable
   `MERGE_REPORT_REPOS`, for example `mmalyska/agent-platform mmalyska/containers` (add a repository when it is switched to `merge`).
2. Create a schedule: cron `0 20 * * *`, time zone `Europe/Warsaw`, running the command `merge-report` in the trial pod
   (Paseo's `create_schedule`, or the Schedules screen). If Paseo's schedules only start an agent and cannot run a command,
   use a prompt that says: "Run `merge-report` and end. Change nothing." and keep the agent's mode read-only.
3. Try it once with `run_schedule_once`, or by hand: `merge-report --dry-run`.

To stop the reports, pause or delete the schedule. Nothing else depends on it.
