# merge-pr

[merge-pr](merge-pr) merges a pull request of an approved plan, or a Renovate PR under the [Renovate
policy](../agent-rules/renovate-policy.md), or says why not. The orchestrator and `renovate-merge` run it instead of `gh pr merge`.
It is a script and uses no model. Stage 4 of the [merge policy](../docs/plans/merge-policy/stage-4/plan.md), decision D2; Renovate PRs
since stage 5 ([plan](../docs/plans/merge-policy/stage-5/plan.md), "Who merges" and D6).

```sh
merge-pr <owner/name> <number> [--dry-run] [--json]
```

| Exit | Decision | Meaning |
|---|---|---|
| 0 | `merged` | Every condition held and GitHub merged the approved commit. With `--dry-run`: `would merge`, nothing merged |
| 1 | `refused` | At least one condition failed; the lines say which and why. Nothing merged |
| 2 | `error` | It could not tell (GitHub or `kubectl` did not answer, a new commit arrived meanwhile), or the merge call failed. Nothing merged |

`--json` also names the `kind` of the PR, as merge-gate does: `plan`, `renovate` or `renovate-recovery`.

**It knows no repository by name.** What differs between repositories comes from
[repositories.yaml](../agent-rules/repositories.yaml) on the default branch (the switch, the mode, `merge_paths`, `hold_paths`, the
required checks, the `renovate` setting), or is found (Argo CD Applications). A new repository needs a line there, never a change of this script.

## The conditions

It merges only when all of them hold, and names every one that does not.

| Check | Passes when |
|---|---|
| switch | `merging: on` in repositories.yaml, and the repository's mode is `merge`; for a Renovate PR or its recovery PR, its `renovate` is `merge` instead. merge-pr reads only the list and the PR (for its kind) for this: when it fails, nothing else is asked, not even the gate |
| gate | [merge-gate](merge-gate.md), run once more in this pod, says `may-approve`. That covers CI: every check of the head commit ended with success, skipped or neutral, and the required ones are there |
| approval | rudi-the-brain's latest review (not pending) is `APPROVED` on exactly the head commit |
| owner's paths | No changed file is only `mmalyska`'s in `CODEOWNERS` on the default branch, whoever approved: those PRs are the owner's to merge. GitHub's ruleset is a second fence |
| hold_paths | No changed file matches the repository's `hold_paths` (D7) |
| merge_paths | If the repository has `merge_paths`, every changed file matches one of them (D4) |
| stop | No open issue in agent-platform (the repository that holds repositories.yaml) whose title starts with `STOP:`, by `agent-rosie` or `mmalyska`. An issue by anyone else does not count. It holds every PR, recovery PRs too |
| pause | The plan is not paused: no recovery PR of the same plan, open or merged, by `agent-rosie`, without the owner's `Resume` comment on it. A recovery PR itself is not held by its plan's pause. For a Renovate PR, the repository's Renovate pause instead (below). The row says what it checked: `no plan recovery PR without Resume` for a plan's PR, which also names a Renovate pause in its repository, `(a Renovate pause on <owner/name>#<n> holds only Renovate merges)`, since that does not hold it; `no Renovate recovery PR of <owner/name> without Resume (a plan's pause does not hold it)` for a Renovate PR |
| Argo CD | No affected Application is `Degraded` or `Missing` ("app already unhealthy: the owner decides") |

**A recovery PR** is one by `agent-rosie` with a line `Revert-of: <owner/repo>#<n>` and the same `Plan:` line as the PR. merge-watch
opens it. The pause starts the moment it is open. GitHub's search lags: it may miss a PR that was just opened, and still index one
that was just merged as open. So per repository of repositories.yaml merge-pr **lists** the open pull requests and the closed ones
updated in the last 7 days (newest first, until an older one); only merged pull requests older than that come from the search, long
after it indexed them. A read of this check that fails (a reset connection, an incomplete search) is tried once more 5 seconds
later; only a second failure ends the run with exit 2.

**Renovate PRs** (stage 5). The kind comes from the gate (`kind` in its `--json`, the same in merge-pr's): a PR by `bendo-bot[bot]`,
or a recovery PR by `agent-rosie` with a line `Policy: renovate`. They merge under the same conditions as a plan's, with two
differences: the switch asks for `renovate: merge` in place of `mode: merge`, and the pause is **the repository's Renovate pause**:
while a recovery PR in this repository by `agent-rosie` with `Policy: renovate` and `Revert-of:` is open, whatever is written on it, or
merged without the owner's `Resume` on it, no Renovate PR merges there (found the same way as above, in this repository only).
`Resume` counts only on a merged one (D6); the plan's pause keeps its stage 4 reading. A Renovate recovery PR is not held
by it (the one exception), and the stop issue holds it like every PR. The Renovate pause does not hold a plan's PR, and a plan's pause
does not hold a Renovate PR. Naming a Renovate pause in a plan PR's row is only words: a read that fails there leaves them out and changes no decision. The window (06:00 to 22:00) and the daily limit are `renovate-merge`'s, not merge-pr's.

**`Resume`** is a comment by `mmalyska` on the recovery PR whose first line is the word `Resume`, in any case, with or without a full
stop, bare or in backticks (`Resume.` then a reason on the next lines is fine, and so is `` `Resume` ``; `Resume later` and
`` `Resume` later `` are not). The same comment by anyone else does not count.

**Affected Applications** are found the way merge-watch finds them: every `applications.argoproj.io` in the cluster with a source
(`spec.source`, or one of `spec.sources`) whose `repoURL` is this repository on `github.com` (https or ssh, with or without `.git`, host
and name in any case) and whose `path` holds a changed file. The path is normalized first (`./deploy/web/`, `deploy//web` and
`deploy/x/../web` are `deploy/web`); an empty path or `.` holds all. An app with the annotation
`argocd.argoproj.io/manifest-generate-paths` is affected instead when a changed file is under one of its paths, Argo CD's rule
for which apps a push refreshes ([merge-watch.md](merge-watch.md)). merge-pr calls merge-watch's own `refreshed_sources`, so the
baseline holds every app the watch counts, and an app already broken is refused before the merge. A repository nothing deploys
from has none and passes.

## The merge and the baseline

Then `gh pr merge <number> --repo <owner/name> --squash --match-head-commit <sha>`, so GitHub merges exactly the commit that rudi
approved and the gate judged.

The state of the affected Applications before the merge is the baseline for merge-watch. merge-pr prints it and, after a merge, writes it to
`$MERGE_PR_STATE/<owner>.<name>-<number>.json` (default `~/.local/state/merge-pr/`):

```json
{"repository": "owner/name", "pull_request": 7, "head": "<sha>", "merge_commit": "<sha>", "recorded_at": 1766800000,
 "applications": [{"name": "web", "namespace": "argocd", "health": "Healthy", "sync": "OutOfSync", "revision": "<sha>",
                   "sources": [{"index": 0, "revision": "<sha>"}], "automated": true, "needs_prune": ["ConfigMap/web/old"]}]}
```

- `revision`: `status.sync.revision`; for a multi-source app the entry of `status.sync.revisions` at the place of the matching source
  (with a chart first and the Git source second, the second one). With more than one matching source, the first one's.
- `sources`: every source of the app that matches (this repository, a path that holds a changed file), each with its `index` in
  `spec.sources` (0 for `spec.source`) and its revision as above. Two matching sources in one app give two entries.
- `automated`: as Argo CD reads `spec.syncPolicy.automated`: set, also as `{}`, is on; `enabled: false` in it, `null` or no key is off.
- `needs_prune`: resources `OutOfSync` with `requiresPruning`. An app that is `OutOfSync` only through them merges; pruning is the
  owner's step.
If GitHub gives no merge commit right after the merge, it still counts as merged (exit 0); the file has `"merge_commit": null` and
the error line says so.

## Rollback

`merging: off` in repositories.yaml stops every merge at the next run, in every repository. An open stop issue does the same, and is
the agents' own brake: the switch is on the owner's path.

It needs `gh`, logged in as `agent-rosie`, `yq`, `kubectl` with read access to Argo CD's Applications, and `merge-gate` and `merge-watch`
in its own folder. Tests: `python3 scripts/test-merge-pr.py` (GitHub's and Argo CD's answers are faked; merge-gate runs on the same fakes).
