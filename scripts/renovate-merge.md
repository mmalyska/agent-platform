# renovate-merge

[renovate-merge](renovate-merge) merges the Renovate PRs that `rudi-the-brain` approved under the [Renovate
policy](../agent-rules/renovate-policy.md), one at a time per repository, each watched before the next. It is a script and uses no
model. It runs as a container next to the Paseo daemon of `agent-rosie` in the trial pod, like `review-watch` in rudi's pod, because the
cluster reads of `merge-pr` and `merge-watch` are there. Stage 5 of the merge policy ([plan](../docs/plans/merge-policy/stage-5/plan.md),
"Who merges", D1, D6, D9, D13).

```sh
renovate-merge                      # run for ever, a cycle every 5 minutes
renovate-merge --once               # one cycle; waits for the watches it started
renovate-merge --dry-run [--now T]  # one cycle with merge-pr --dry-run; merges, watches and records nothing
```

`--now` (only with `--dry-run`) acts as if it were that time: ISO 8601, `2026-12-30T21:30:00` (Europe/Warsaw) or with an offset,
`2026-12-30T20:30:00+00:00`. It changes the window and the day the limit counts; GitHub's answers stay today's.

**A dry run only reads and says.** It runs `merge-pr --dry-run`, never `merge-watch` (not even for a saved attempt that GitHub shows as
merged, or a watch a restart cut off), sends no push, and does not write the state. An attempt whose outcome is not known is not
settled in a dry run: it says so.

**It knows no repository by name.** Each cycle reads [repositories.yaml](../agent-rules/repositories.yaml) and the policy's YAML block
from the default branch of agent-platform, through [merge-gate](merge-gate.md), as `merge-pr` does.

## A cycle

1. **The state** is read first. If it cannot be used, nothing happens at all (below, "The state").
2. **Watches cut off by a restart** run again, and **attempts whose outcome is not known** are settled (below).
3. **Holds** end where the owner wrote `Resume` (below).
4. Nothing merges while `merging: off`, or outside **06:00 to 22:00 Europe/Warsaw** (D9; 22:00 itself is outside). The clock is read
   again before each `merge-pr` attempt, in every repository, and once more right before `merge-pr` starts (after the attempt was
   written), so a cycle that started at 21:59 starts nothing at or after 22:00; and `merge-pr` may run only until 22:00 (its timeout is
   the time left, in whole seconds, rounded down). With less than a second left, `merge-pr` is not started, since a timeout of one second
   would run past 22:00. A watch goes on after 22:00.
5. Only repositories with **`renovate: merge`** are looked at, read at every cycle: a repository set to `report` or `off` gets no merge
   from the next cycle on. Of those, one whose last merge is still being watched, whose last attempt has no known outcome, or that
   is held, is skipped.
6. One GitHub search lists the open Renovate PRs (by `bendo-bot[bot]`, not drafts) of the remaining repositories whose head commit
   rudi approved, rudi's latest review of it being the approval. Oldest first.
7. **The daily limit**, only if the policy's block has `merges_per_repository_per_day`: the PRs by `bendo-bot[bot]` that `agent-rosie`
   merged in the repository since 00:00 Europe/Warsaw, from GitHub's search, together with its own merges of the day from its state (the
   search lags behind a merge). At the limit the rest wait for the next day. A merge by the owner does not count, and a restart does not
   reset the count, since it comes from GitHub. **Without the key there is no daily limit** (the owner's decision of 2026-12-30; the
   limit is added later); nothing is counted then.
8. In each repository, `merge-pr <repo> <n> --json` on the approved PRs in turn, each attempt (repository, PR, head) written to the
   state **before** `merge-pr` runs:
   - `merged`: `merge-watch <repo> <n> --json` starts in the background, and nothing more merges in that repository in this cycle;
   - `refused`: the next PR is tried, unless the refusal holds the whole repository (`switch`, `stop` or `pause` failed): then none
     of the others is tried in this cycle;
   - an error, a timeout or no answer: the outcome is not known (below).

**An attempt whose outcome is not known** (`merge-pr` failed or timed out, or a restart came between writing the attempt and its
answer) stays in the state, and nothing else merges in that repository until it is settled. `merge-pr` runs in a process group of its
own, which is killed when the call ends or times out, so no `gh` it started can merge later; a restart kills everything anyway. Then
GitHub says, for the saved PR and head:

| GitHub | What renovate-merge does |
|---|---|
| Merged by `agent-rosie` at the saved head | It is watched like any merge, before anything else merges there, also after 22:00 |
| Merged otherwise: by someone else (the owner, while it was down), at another head, or `merged_by` or the head cannot be read | Holds the repository, one push "needs you", no watch: the owner looks, and writes `Resume` on the PR |
| Not merged, the first time | The attempt stays: a merge may still land after this read. Read again in the next cycle |
| Not merged in a later cycle, the head unchanged | The attempt ends; the PR may be tried again. After three such errors in a row on the same PR, one push "needs you" |
| Not merged in a later cycle, another head | Holds the repository, one push "needs you" |
| Cannot be read | The attempt stays; the repository waits |


`merge-pr` checks everything again (the switch, rudi's approval of the head, the gate, the owner's paths, `hold_paths`, the stop issue,
the repository's Renovate pause, Argo CD); renovate-merge only chooses what to try and when.

## The watch

**One merge at a time per repository:** the next PR in a repository is tried only in a cycle after the watch of the last merge ended
`healthy`. Repositories do not wait for each other.

| merge-watch's verdict | What renovate-merge does |
|---|---|
| `healthy` | The next approved PR of the repository may merge from the next cycle on |
| `reverted` | Holds the repository. merge-watch already sent "broke, reverting" and "reverted"; renovate-merge sends "reverted" only if merge-watch's own push did not go out |
| `stopped`, `stop-failed` | Holds the repository; an urgent push "needs you" with the stop issue |
| `error`, or no answer | Holds the repository; a push "needs you" |

The other holds come from an attempt whose outcome was not known (above).

**A hold** ends when `mmalyska` writes `Resume` (read as `merge-pr` reads it) on the recovery PR, or on the PR itself when there is no
recovery PR, after the hold began. While a Renovate recovery PR is open or merged without `Resume`, `merge-pr` refuses the
repository's Renovate PRs anyway (D6); the hold also covers a watch that ended without a recovery PR.

The watch's progress is in the state file. **A watch cut off by a restart** of the container runs again (`merge-watch` started after its
window takes one look, and reuses a recovery PR it already opened), and nothing else merges in that repository until it ended.

## The state

`RENOVATE_MERGE_STATE` holds the repositories being watched, the attempts not yet settled, the holds, its own merges of the day and
the error counts; GitHub stays the source of the daily count. **Only a file that does not exist starts empty.** A file that cannot be
read, is not JSON, or does not have the shape renovate-merge writes stops it: nothing merges, the file is left as it is, one urgent
push "Renovate merges stopped: needs you", and it exits with 2 (`--once` and `--dry-run` at once; the loop after the watches it runs
ended). The owner checks that no merge is left unwatched, then fixes or removes the file.

## Pushes

Through ntfy, like the orchestrator: "broke, reverting" and "reverted" come from merge-watch (and from renovate-merge only when that
push failed); "needs you" from renovate-merge, for a watch that ended `stopped`, `stop-failed` or `error`, for `merge-pr` failing on
the same PR three cycles in a row, for an attempt that GitHub shows merged otherwise or at another head, and for a state it cannot
use. A dry run sends none. A healthy merge sends nothing: `merge-report` lists it in the daily summary.

## Settings

| Variable | Meaning |
|---|---|
| `RENOVATE_MERGE_STATE` | Its state, default `~/.local/state/renovate-merge/state.json`. Keep it on the home volume |
| `RENOVATE_MERGE_INTERVAL` | Seconds between cycles, default `300` |
| `MERGE_PR`, `MERGE_WATCH` | The commands, default `merge-pr` and `merge-watch` on the `PATH` |
| `NTFY_URL`, `NTFY_TOKEN` | The ntfy topic and token. Without them it only logs |
| `MERGE_PR_STATE` | As for merge-pr: where it records the baseline that merge-watch reads |

It needs `gh`, logged in as `agent-rosie`, `yq`, Python's time zone data, and what `merge-pr` and `merge-watch` need. It
logs to stderr: `kubectl logs <pod> -c renovate-merge`.

## Rollback

`merging: off` or `renovate: off` in repositories.yaml stops new merges at the next cycle; an open stop issue stops them in
`merge-pr`. A watch already running ends within its 30 minutes. Stopping the container stops new merges at once; a watch it cut off runs
again when it starts.

Tests: `python3 scripts/test-renovate-merge.py` (GitHub, `merge-pr`, `merge-watch`, ntfy and the clock are faked; the clock through the
script's own `now`).
