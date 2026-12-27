# merge-watch

[merge-watch](merge-watch) checks whether an agent's merge broke something and, if it did, reverts it through a pull request. It
is a script and uses no model. The orchestrator runs it right after each merge by [merge-pr](merge-pr.md). Stage 4 of the
[merge policy](../docs/plans/merge-policy/stage-4/plan.md), decision D5.

```sh
merge-watch <owner/name> <number> [--baseline FILE] [--watch-only] [--json]
```

It can run for up to 30 minutes: **start it in the background** and wait for it to end.

| Exit | Verdict | Meaning |
|---|---|---|
| 0 | `healthy` | Every check passed. Go on with the next task |
| 1 | `reverted` | It broke; the revert is merged and healthy. The plan is paused until the owner writes `Resume` on the recovery PR |
| 1 | `broken` | Only with `--watch-only`: it broke, and nothing was done |
| 2 | `error` | It could not tell (GitHub or the cluster did not answer, the PR is not merged). Nothing was reverted. Ask the owner |
| 3 | `stopped` | It broke, and the revert did not go through in time, or broke as well. The stop issue is open and an urgent push went out |

**Act on the exit code and the short verdict.** The verdict has one line per check and per affected app, at most 10 of each, and
the notes. `--json` gives everything, also the recovery PR and its checks. Never put raw cluster JSON into the chat; merge-watch
does not print any.

## The checks

For the merge commit of the pull request, for **at most 15 minutes after the merge**:

| Check | Passes when |
|---|---|
| workflows | Every workflow run on the default branch, every check run and every status of the merge commit ended with success, skipped or neutral. An empty list is an answer only 3 minutes after the merge ("nothing runs on the default branch"); a run that appears later is waited for |
| app `<name>` | One line per Argo CD Application whose `spec.source.repoURL` (or one of `spec.sources`) is this repository and whose `path` holds a changed file. Passes when the merge was applied and the app's health is not worse than before |

**Applied** means a sync operation for the merge commit, or a later commit, ended `Succeeded`; or Argo CD reconciled the merge commit
or a later one (`status.sync.revision`) and no resource is `OutOfSync` apart from those waiting for pruning (a change that renders to
the same manifests runs no operation). A revision Argo CD has not observed yet is waited for. A sync operation that `Failed` fails at
once. An app without automated sync passes with "deploy waits for a manual sync".

**Health** is compared with the baseline: the state of each app before the merge, which merge-pr records and passes on with
`--baseline FILE` (JSON, `{"<app>": "<health>"}`; also `{"apps": ...}` or `{"baseline": ...}`, with `"<health>"` or
`{"health": "<health>"}` per app). Without it, merge-watch takes the first look after the merge. It fails when an app became
`Degraded` or `Missing` from something better, and waits for `Progressing`. An app that was `Degraded` before and still is passes,
with a note. Resources waiting for pruning are a note, "needs prune, the owner's step", never a failure: deleting live objects is
the owner's.

Whatever is still waiting after 15 minutes fails. A repository nothing deploys from passes the second check at once.

**To keep the chat small** merge-watch first reads only the name, `repoURL` and `path` of every Application (about 6 KB for 79
apps), matches the changed files itself, and reads the full Application only for those that match, keeping a few fields.

## If something fails

1. It opens the **recovery PR**: `git revert` of the merge commit on top of the default branch, signed as git is set up, on a
   branch `revert/pr-<number>-<commit>`. The title is `<task>: revert #<number>`; the text names what failed and ends with the
   lines `Plan:` and `Task:` of the original PR and `Revert-of: <owner/name>#<number>`. It pushes "broke, reverting". If a
   recovery PR for the merge is already open, it uses that one. From this moment merge-pr refuses every other PR of the plan.
2. Until 30 minutes after the original merge, it runs `merge-pr <owner/name> <recovery PR>` every 20 seconds, so the revert merges
   as soon as rudi approved it and its checks passed. Then it checks the revert's merge commit as above, against the health
   before the original merge.
3. **"Reverted"** (exit 1, a push) only when the revert is merged and healthy.
4. Otherwise, at the latest 30 minutes after the original merge, it opens the **stop issue** in agent-platform, `STOP: agent
   merges`, by `agent-rosie` (or comments on the open one), and sends an urgent push. The same at once when the revert cannot be
   made (a conflict, a failed push). merge-pr refuses every merge while the issue is open; the owner closes it.

**A revert is never reverted:** a pull request with a `Revert-of:` line that breaks gets the stop issue, not a revert.

## Exceptions per repository

The script knows no repository by name. If a repository ever needs an exception, its entry in
[repositories.yaml](../agent-rules/repositories.yaml) on the default branch takes an optional `watch:` key:

```yaml
  mmalyska/example:
    mode: merge
    watch:
      minutes: 25            # time to find a break, instead of 15 (the recovery still ends 30 minutes after the merge)
      ignore: [Codespaces]   # names of workflows, checks or statuses that do not count; a workflow takes its own checks along
      argocd: false          # skip the Argo CD check
```

## What it needs

`gh`, logged in as `agent-rosie`, and git's credential helper for pushes (`gh auth setup-git`); git set to sign commits; `kubectl`
with read access to `applications.argoproj.io` in `argocd` (`ARGOCD_NAMESPACE` changes it); `yq`; `merge-pr` on the `PATH`
(`MERGE_PR` changes it); `NTFY_URL` and `NTFY_TOKEN` for pushes (without them, a line on stderr). Tests:
`python3 scripts/test-merge-watch.py` (GitHub, Argo CD, merge-pr and the clock are faked; the revert runs a real git against a
local remote).
