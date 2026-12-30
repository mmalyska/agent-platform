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

**It knows no repository by name.** Each cycle reads [repositories.yaml](../agent-rules/repositories.yaml) and the policy's YAML block
from the default branch of agent-platform, through [merge-gate](merge-gate.md), as `merge-pr` does.

## A cycle

1. **Watches cut off by a restart** run again first (below).
2. **Holds** end where the owner wrote `Resume` (below).
3. Nothing merges while `merging: off`, or outside **06:00 to 22:00 Europe/Warsaw** (D9; 22:00 itself is outside). A watch goes on after
   22:00.
4. Only repositories with **`renovate: merge`** are looked at, read at every cycle: a repository set to `report` or `off` gets no merge
   from the next cycle on. Of those, one whose last merge is still being watched, or that is held, is skipped.
5. One GitHub search lists the open Renovate PRs (by `bendo-bot[bot]`, not drafts) of the remaining repositories whose head commit
   rudi approved, rudi's latest review of it being the approval. Oldest first.
6. **The daily limit**, only if the policy's block has `merges_per_repository_per_day`: the PRs by `bendo-bot[bot]` that `agent-rosie`
   merged in the repository since 00:00 Europe/Warsaw, from GitHub's search, together with its own merges of the day from its state (the
   search lags behind a merge). At the limit the rest wait for the next day. A merge by the owner does not count, and a restart does not
   reset the count, since it comes from GitHub. **Without the key there is no daily limit** (the owner's decision of 2026-12-30; the
   limit is added later); nothing is counted then.
7. In each repository, `merge-pr <repo> <n> --json` on the approved PRs in turn:
   - `merged`: `merge-watch <repo> <n> --json` starts in the background, and nothing more merges in that repository in this cycle;
   - `refused`: the next PR is tried, unless the refusal holds the whole repository (`switch`, `stop` or `pause` failed): then none
     of the others is tried in this cycle;
   - an error: nothing more in that repository in this cycle; the PR is tried again in the next one. After three cycles in a row with
     an error on the same PR, one push "needs you".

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

**A hold** ends when `mmalyska` writes `Resume` (read as `merge-pr` reads it) on the recovery PR, or on the merged PR itself when there
is no recovery PR, after the hold began. While a Renovate recovery PR is open or merged without `Resume`, `merge-pr` refuses the
repository's Renovate PRs anyway (D6); the hold also covers a watch that ended without a recovery PR.

The watch's progress is in the state file. **A watch cut off by a restart** of the container runs again (`merge-watch` started after its
window takes one look, and reuses a recovery PR it already opened), and nothing else merges in that repository until it ended.

## Pushes

Through ntfy, like the orchestrator: "broke, reverting" and "reverted" come from merge-watch (and from renovate-merge only when that
push failed); "needs you" from renovate-merge, for a watch that ended `stopped`, `stop-failed` or `error`, and for `merge-pr` failing on
the same PR three cycles in a row. A healthy merge sends nothing: `merge-report` lists it in the daily summary.

## Settings

| Variable | Meaning |
|---|---|
| `RENOVATE_MERGE_STATE` | Its state, default `~/.local/state/renovate-merge/state.json`. Keep it on the home volume |
| `RENOVATE_MERGE_INTERVAL` | Seconds between cycles, default `300` |
| `MERGE_PR`, `MERGE_WATCH` | The commands, default `merge-pr` and `merge-watch` on the `PATH` |
| `NTFY_URL`, `NTFY_TOKEN` | The ntfy topic and token. Without them it only logs |
| `MERGE_PR_STATE` | As for merge-pr: where it records the baseline that merge-watch reads |

The state holds the repositories being watched, the holds, its own merges of the day and the error counts; GitHub stays the source of
the daily count. It needs `gh`, logged in as `agent-rosie`, `yq`, Python's time zone data, and what `merge-pr` and `merge-watch` need. It
logs to stderr: `kubectl logs <pod> -c renovate-merge`.

## Rollback

`merging: off` or `renovate: off` in repositories.yaml stops new merges at the next cycle; an open stop issue stops them in
`merge-pr`. A watch already running ends within its 30 minutes. Stopping the container stops new merges at once; a watch it cut off runs
again when it starts.

Tests: `python3 scripts/test-renovate-merge.py` (GitHub, `merge-pr`, `merge-watch`, ntfy and the clock are faked; the clock through the
script's own `now`).
