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
| 1 | `reverted` | It broke; the revert is merged and healthy. The plan is paused until the owner writes `Resume` on the recovery PR (for a Renovate PR: Renovate merges in the repository) |
| 1 | `broken` | Only with `--watch-only`: it broke, and nothing was done (`--watch-only` sends no push either) |
| 2 | `error` | It could not tell, and saw nothing fail (GitHub or the cluster did not answer, the PR is not merged, merge-pr's record is of another PR). Nothing was reverted. Ask the owner |
| 3 | `stopped` | It broke, and the revert did not go through in time, or broke as well. **The stop issue is open** (its link is in the verdict) |
| 4 | `stop-failed` | As 3, but **the stop issue could not be opened**: agent merges are not stopped. Tell the owner at once and open the issue by hand |

**Act on the exit code and the short verdict.** The verdict has one line per check and per affected app, at most 10 of each, and
the notes. For 3 and 4 it says `- stop issue <link>` or `- stop issue NOT OPENED`; whenever it sent a push, `- push sent`,
`- push failed` or `- push no ntfy` (no `NTFY_URL`/`NTFY_TOKEN`). A push that did not go out is the orchestrator's to raise
another way. `--json` gives everything, also the recovery PR, its checks and the raw `diagnostics`. Never put raw cluster JSON into
the chat; merge-watch does not print any.

## The checks

For the merge commit of the pull request, for **at most 15 minutes after the merge**:

| Check | Passes when |
|---|---|
| workflows | Every workflow run on the default branch, every check suite of the default branch and its check runs, and every status of the merge commit ended with success, skipped or neutral. A suite without check runs yet counts as running. Suites and runs of another branch (the same commit pushed elsewhere) do not count. An empty list is an answer only 3 minutes after the merge ("nothing runs on the default branch"); a run that appears later is waited for. **A Renovate run does not count** (below) |
| app `<namespace>/<name>` | One line per Argo CD Application, in any namespace, that a push of the changed files refreshes: one of its sources (`spec.source` or `spec.sources`) is this repository, and its `path` holds a changed file, or, if the app has the annotation `argocd.argoproj.io/manifest-generate-paths`, a changed file is under one of the annotation's paths (below). Passes when the merge was applied and the app's health is not worse than before |

**A Renovate run does not count.** A workflow run that calls the owner's reusable Renovate workflow, `mmalyska/github-workflows/.github/workflows/run-renovate.yaml` at any ref, is neither a failure nor waited for, and its check suite and check runs go with it (stage 5, T12; seen in test N5, where the scheduled Renovate workflow started on the merge commit and the watch waited for it). Renovate's workflow runs on a schedule, by hand and on a push to the default branch, so it often starts on the merge commit; it tests nothing of the merge, and a failure of its own (a flake, a token) would revert a good merge. The rule is GitHub's own record: every run lists the reusable workflows it called in `referenced_workflows`, so it needs no extra read, no list per repository, and no name of a workflow file or job, which differ between the owner's repositories (home-ops, containers, the scratch repository). It matches only that one workflow of the owner, by repository and path: a test that calls another reusable workflow, or a `run-renovate.yaml` from elsewhere, still counts. Keep tests out of a workflow that calls it, since the whole run is skipped. **Without the list of runs** a check suite of GitHub Actions cannot be told apart from Renovate's: it stays unknown, neither failed nor waited for, as for an ignored workflow; statuses and suites of other apps still count, and a look with the list judges it.

**Which apps a push refreshes is Argo CD's rule.** An app with `argocd.argoproj.io/manifest-generate-paths` is refreshed by a
push only if a changed file is under one of its paths; otherwise Argo CD keeps its cached manifests for the new commit and
reconciles it only with the next hard reconciliation (an hour in home-ops). merge-watch would wait for it and, after 15 minutes,
count "not observed yet" as a failure: that reverted home-ops #6917 (azerothcore images, stage 5, T09), where `argocd/root-app`
has the source path `cluster`, which holds every change, and the annotation `/cluster/projects;/cluster/appsets;/cluster/bootstrap-application.yaml`;
`argocd/wow` (`.`) deployed it. So, as Argo CD does it
([Manifest Paths Annotation](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#manifest-paths-annotation),
and the webhook's code, `GetSourceRefreshPaths` and `AppFilesHaveChanged` in
[util/app/path/path.go](https://github.com/argoproj/argo-cd/blob/master/util/app/path/path.go), used by `HandleEvent` in
[util/webhook/webhook.go](https://github.com/argoproj/argo-cd/blob/master/util/webhook/webhook.go)):

- the value is split at `;`, each item trimmed, empty items dropped; an empty value counts as no annotation;
- an item starting with `/` is from the repository root; any other (`.`, `..`, `../x`, `x`) is relative to the source's path;
- for a multi-source app, the annotation is the app's, but only the sources of this repository count, each with its own path
  (Argo CD checks each source whose repository matches the push); absolute items are the same for all of them;
- a changed file counts if it is the item (so an item that names a file covers that file), lies under it, or matches it as a
  glob with Go's `filepath.Match` semantics, not Python's: `*` and `?` stay within one path segment, `[...]` is a class and
  `[^...]` its negation (`[!a]` is `!` or `a`), `\` escapes the next character; a malformed pattern (`[a`, `[]`, `[-a]`)
  matches nothing as a glob;
- with the annotation, the source path alone no longer counts: an app is watched for a change the annotation covers, also
  outside its source path, and not for one it does not.

**Without the annotation the rule stays as before** (a source path that holds a changed file), and so it does when the annotation
cannot be read: a record cut short falls back to the path, toward watching, never toward ignoring. (Argo CD's webhook refreshes
an app without the annotation for any push to its repository; merge-watch still watches only those whose path holds a change.)
The branch a source tracks (`targetRevision`) is not compared. The same matching serves the watch of the merge and of its
recovery PR. merge-pr picks the apps of its record of the health before the merge with the same function (`refreshed_sources`), so every
app the watch counts has its baseline there, and one already `Degraded` or `Missing` is refused before the merge.

**Each check is read on its own,** and so is each list GitHub gives for the first one (workflow runs, check suites, check runs,
statuses). A failure counts at once, even when another check or list could not be read (that line says `unknown`). At the end of
the window, whatever still waits has expired and fails first (an app that never applied, a run still going, also when another list
of GitHub could not be read in the same look); "could not tell" (exit 2) is only for a last look in which nothing failed or
expired and something could not be read.

**The window bounds every call.** No call of a watch outlasts its window (15 minutes after the merge, or the `watch:` minutes),
and no look starts once it is over: the last look is judged instead, so a stalled read cannot eat into the recovery. Only a
watch started after its window gets one look, of at most two minutes.

**Applied** means a sync operation for the merge commit, or a later commit, ended `Succeeded`; or Argo CD reconciled the merge commit
or a later one (`status.sync.revision`) and no resource is `OutOfSync` apart from those waiting for pruning (a change that renders to
the same manifests runs no operation). A revision Argo CD has not observed yet is waited for. A sync operation that `Failed` fails at
once. An app without automated sync passes with "deploy waits for a manual sync".

**Health** is compared with the baseline: the state of each app before the merge, from merge-pr's record. merge-watch reads
`$MERGE_PR_STATE/<owner>.<name>-<number>.json` (default `~/.local/state/merge-pr/`), or the file given with `--baseline`; it takes
`health` of each entry of `applications`, keyed by `namespace/name`, and refuses a record of another PR. Without a record it takes
the first look after the merge, and says so in a note. It fails when an app became `Degraded` or `Missing` from something better.
`Progressing` (and `Unknown`) is always waited for, also when the app was `Progressing` before; at the end of the 15 minutes it
fails only if the app was better before, else it passes with a note. An app that was `Degraded` before and still is passes, with a
note. Resources waiting for pruning are a note, "needs prune, the owner's step", never a failure: deleting live objects is
the owner's.

Whatever is still waiting after 15 minutes fails. A repository nothing deploys from passes the second check at once.

**To keep the chat small** merge-watch first reads only the namespace, name, `repoURL` and `path` of every Application and its
`manifest-generate-paths` annotation (about 8 KB for 77 apps), matches the changed files itself, and reads the full Application only for those that match, keeping a few fields.

## If something fails

1. It opens the **recovery PR**: `git revert` of the merge commit on top of the default branch, signed as git is set up, on a
   branch `revert/pr-<number>-<commit>`. The title is `<task>: revert #<number>`; the text names what failed and ends with the
   lines `Plan:` and `Task:` of the original PR and `Revert-of: <owner/name>#<number>`. It pushes "broke, reverting". If a
   recovery PR for the merge is already open, it uses that one. From this moment merge-pr refuses every other PR of the plan.

   **A Renovate PR** (its author is `bendo-bot[bot]`) has no plan. Its recovery PR is titled `Revert #<number>`, has no `Plan:` and
   `Task:` lines, and ends with `Policy: renovate` and the `Revert-of:` line. Its text says that Renovate merges in the repository are
   paused until the owner writes `Resume` on it (stage 5, D6); the final push says the same. Plan merges there are not paused. The
   gate's Renovate path and `merge-pr` (T02) take the PR from there.
2. Until 30 minutes after the original merge, it runs `merge-pr <owner/name> <recovery PR>` every 20 seconds, so the revert merges
   as soon as rudi approved it and its checks passed. A call that fails, times out or cannot start is followed by a fresh look at
   the PR, so a merge that went through anyway counts. Then it checks the revert's merge commit as above, against the health
   before the original merge, within the same 30 minutes.

   **No call outlasts the 30 minutes:** every call of GitHub, kubectl, git and merge-pr, and the push, may take only the time
   left, none starts when it is spent, and no new look starts then; the last look is judged instead. Only the stop issue and
   its push go out after that. Started late (the orchestrator ran it after the 30 minutes), it still takes one look, of at most
   two minutes; a break found then goes straight to the stop issue, without a revert.
3. **"Reverted"** (exit 1, a push) only when the revert is merged and seen healthy, both within the 30 minutes.
4. Otherwise it opens the **stop issue** in agent-platform, `STOP: agent merges`, by `agent-rosie` (or comments on the open one),
   and sends an urgent push: at the latest 30 minutes after the original merge, at once when the revert cannot be made (a
   conflict, a failed push), and whenever the recovery cannot go on. Once the recovery PR is open, every way out of merge-watch
   leads here. merge-pr refuses every merge while the issue is open; the owner closes it.

**Public texts hold no raw output.** The recovery PR and the stop issue name the failed checks, a fixed reason and links. Raw
output of git, GitHub, kubectl and merge-pr (which may name a private host) goes to stderr and to `diagnostics` in `--json` only. A refusal of merge-pr on the recovery PR is kept there whole, from its
first line (the decision) to its last, up to 4000 characters.

**A revert is never reverted:** a pull request with a `Revert-of:` line that breaks gets the stop issue, not a revert.

## Exceptions per repository

The script knows no repository by name. If a repository ever needs an exception, its entry in
[repositories.yaml](../agent-rules/repositories.yaml) on the default branch takes an optional `watch:` key:

```yaml
  mmalyska/example:
    mode: merge
    watch:
      minutes: 25            # time to find a break, instead of 15 (the recovery still ends 30 minutes after the merge)
      ignore: [Codespaces]   # names of workflows, checks, statuses or check-suite apps that do not count; a workflow takes its checks along
                             # (if the workflow runs cannot be read, every GitHub Actions suite stays unknown, never failed)
      argocd: false          # skip the Argo CD check
```

## What it needs

`gh`, logged in as `agent-rosie`, and git's credential helper for pushes (`gh auth setup-git`); git set to sign commits; `kubectl`
with read access to `applications.argoproj.io` in all namespaces; `yq`; `merge-pr` on the `PATH`
(`MERGE_PR` changes it); `MERGE_PR_STATE` as for merge-pr; `NTFY_URL` and `NTFY_TOKEN` for pushes (without them, a line on stderr). Tests:
`python3 scripts/test-merge-watch.py` (GitHub, Argo CD, merge-pr and the clock are faked; the revert runs a real git against a
local remote).
