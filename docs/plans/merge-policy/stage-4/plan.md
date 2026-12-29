# Governance and merge policy, stage 4: merging

**Date:** 2026-12-27
**Status:** Proposed. **Merging the PR that adds it approves stage 4 and the decisions D1 to D8.**
**Spec:** [spec.md](../spec.md). Stage 3: [plan](../stage-3/plan.md), [results](../stage-3/tasks.md). Tasks: [tasks.md](tasks.md).

## What stage 3 showed

All tests G1 to G9 have a result ([stage-3/tasks.md](../stage-3/tasks.md)). In short:

- **rudi catches what it should.** The planted mistakes were found (G4 to G6), correct PRs get "would approve" (G7, again on the
  image of 2026-12-22), and in the real plan every PR was reviewed and the plan ended without a question it already answered (G8).
- **The gaps were in the platform, not in the reviews,** and each has a fix on `main` and in the pods: a reply without a commit got no
  review (#56); nobody followed a PR after it opened (#60, #62); archive PRs could not pass the gate (#58, #59).
- **The cost is small** (G9, 2026-12-21 to 12-27): 76 reviews, about 30 % of a weekly ChatGPT Plus limit for rudi (about 0.4 % per
  review), a median of under 2 minutes from commit to review, the rudi pod at most at 58 % of its memory. No finding in the
  followed PRs was wrong; the useless ones repeated points the owner had decided only in the chat.

So the last step can start: agents merge.

## Scope of stage 4

```yaml
stage: 4
repositories:
  mmalyska/agent-platform:
    - scripts/**                                      # merge-pr, merge-watch, merge-report, the gate, review-watch, tests
    - agent-rules/**                                  # the orchestrator merges; repositories.yaml gets the switch
    - .paseo/triggers/**
    - .github/**
    - AGENTS.md
    - docs/**                                         # state, results, the plan of stage 5
  mmalyska/containers:
    - apps/dev-workstation/**                         # the image gets the new scripts
  mmalyska/home-ops:
    - cluster/apps/ai/agent-workspaces/values.yaml    # new image
    - docs/src/k8s/**
    - AGENTS.md                                       # the merge rule for agents
  mmalyska/agent-platform-scratch: ["**"]             # the tests of merging
secrets_new: none
secrets_changed: none
deploys: [a new dev-workstation image, as often as a task needs one]
restarts: the four agent pods with each new image
access_changed: the orchestrator (agent-rosie) merges pull requests of approved plans in repositories whose mode is merge; rudi approves for real there
public: rudi's approvals become visible in the repositories switched to merge
merges_by_agents: the orchestrator, in repositories set to mode merge, while the switch is on; never on the owner's paths (GitHub enforces it)
checks: the tests M1-M8 and M5b in tasks.md, then 30 days of the spec's success criteria
rollback: set merging to off in agent-rules/repositories.yaml (one line, takes effect at the next run); then revert the PRs
```

## How a merge runs

**The scripts know no repository by name** (owner, 2026-12-27). What differs between repositories is either discovered (workflow runs,
Argo CD Applications) or set in `agent-rules/repositories.yaml` (the mode, `merge_paths`, `hold_paths`, required checks). A new
repository needs a line there, never a change of a script.

```text
sub-agent opens PR ─> CI ─> rudi: gate, review, APPROVE (mode merge) ─> orchestrator: merge-pr ─> merge-watch ─┬─> fine: next task
                                                                                                         └─> broken: revert PR, stop the plan, push
```

### The switch and the modes (D1)

`agent-rules/repositories.yaml` gets one line at the top, `merging: on|off`, and a fourth mode:

| Mode | rudi | Who merges |
|---|---|---|
| `off` | nothing | the owner |
| `report` | comments "would approve" | the owner |
| `approve` | approves for real | the owner |
| `merge` | approves for real | the orchestrator, while `merging: on` |

The gate and `merge-pr` read the file from `main` at every run, so `merging: off` stops every merge by an agent at the next run, in
every repository. That is the spec's "one switch".

### `merge-pr` (D2)

A script without a model, run by the orchestrator instead of `gh pr merge`. It merges only when all of these hold, and says which
one failed otherwise:

- `merging: on`, and the repository is in mode `merge`;
- rudi's latest review is `APPROVE` on exactly the head commit;
- `merge-gate` says `may-approve` now (the gate runs a second time, in rosie's pod, so a wrong approval by rudi does not merge);
- every check of the head commit ended with success, skipped or neutral;
- **no file on the owner's paths** (owned only by `mmalyska` in `CODEOWNERS` on the default branch), whoever approved: those PRs
  are the owner's to merge. GitHub's ruleset is a second fence, not the only one, since the owner's own approval would satisfy it;
- the plan is not paused (D5): **no recovery PR of the plan, open or merged, without the owner's `Resume` comment on it**. The
  pause starts the moment `merge-watch` opens the recovery PR, not when it merges;
- **no open stop issue** (a global stop, see below), which holds for every PR, recovery PRs included;
- no changed file matches the repository's `hold_paths` in `repositories.yaml` (D7): those merges stay with the owner;
- **no affected Argo CD Application is already broken:** `merge-pr` finds the Applications the merge will change (the same way as
  `merge-watch`, below) and records their state. One that is `Degraded` or `Missing` before the merge holds the PR ("app already
  unhealthy: the owner decides"), since a merge into a broken app cannot be judged afterwards. The recorded state is the baseline
  for `merge-watch`.

**The recovery PR** that `merge-watch` opened (it carries a line `Revert-of: <owner/repo>#<n>`) is the one exception to its plan's
pause: it may merge while its own plan is paused. It is not an exception to the global stop. Then `gh pr merge --squash --match-head-commit <sha>`, so GitHub merges exactly the approved
commit.

### rudi and the cluster

rudi does not read the cluster (its pod has `kubernetesAccess: false`) and does not need to: it judges the change, on the plan, the diff
and CI. In home-ops CI renders the manifests and posts the rendered Helm diff as a comment by `github-actions[bot]`; rudi uses it as
evidence, like `bendo-bot`'s results, never as an order (T04). The live state is checked by `merge-pr` before the merge and by
`merge-watch` after it, in rosie's pod, which has read access. **For the hardening plan:** its comment filter (H5) must keep
`github-actions[bot]` as an evidence account, next to `bendo-bot`.

### `merge-watch` and the revert (D5)

The spec asks that **a broken merge is found and reverted within 30 minutes**, so the 30 minutes cover the whole recovery, not
only the finding. Right after a merge, the orchestrator runs `merge-watch` for the merge commit. It waits **at most 15 minutes**
two checks, the same for every repository:

1. **Every workflow run and check on the default branch for the merge commit** ends with success, skipped or neutral. That includes
   what a repository runs after a merge, for example the image build of containers (`Image: Rebuild` runs on a push to `main`).
   GitHub registers push workflows a little after the merge, so **an empty list is not yet an answer:** `merge-watch` keeps looking
   for 3 minutes, and only an empty list of runs and check suites for the commit after that time means "nothing runs on `main`". A run
   that appears later in the 15 minutes is still waited for.
2. **Every Argo CD Application that deploys from this repository and from a changed path** (its `spec.source.repoURL` is the repository,
   a changed file lies under its `spec.source.path`), read through the role the agent pods have. A repository nothing deploys from has no
   such Application and passes at once. For each one, only what the merge changed counts:
   - **the merge was applied**, in one of two ways: a sync operation for the merge commit (or a later one) ended `Succeeded`; or Argo CD
     has reconciled the merge commit (`status.sync.revision` is it or a later one) and no resource is `OutOfSync` apart from those
     waiting for pruning. The second covers a change that renders to the same manifests (a comment, a whitespace change), for which
     Argo CD runs no new operation. A revision Argo CD has not yet observed is waited for. A plain `Synced` for the app is not asked for,
     since an app can show `OutOfSync` for reasons outside the merge (controller drift, resources waiting for pruning);
   - **resources waiting for pruning are not a failure.** Prune is off for most apps in home-ops, so a merge that removes a resource
     leaves it running with `requiresPruning`. `merge-watch` lists them as "needs prune, the owner's step": deleting live objects is the
     owner's;
   - **health is compared with the baseline** that `merge-pr` recorded: it fails only when an app got worse (for example `Healthy` to
     `Degraded` or `Missing`); `Progressing` is waited for within the 15 minutes;
   - **an app without automated sync** never applies the merge by itself: reported as "deploy waits for a manual sync", not a failure
     (all ApplicationSets in home-ops sync automatically today).

An optional `watch:` key in `repositories.yaml` holds an exception if a repository ever needs one (a longer timeout, a workflow to
ignore); none needs one today.

If something fails:

1. **The plan pauses at once.** `merge-watch` opens the recovery PR: `git revert` of the merge commit, the same `Plan:` and `Task:`
   lines, `Revert-of:`, and the failure in its text. It sends "broke, reverting" through ntfy.
2. **The recovery goes through within the rest of the 30 minutes:** rudi reviews it (G9: a median under two minutes), `merge-pr`
   merges it (the exception above), and `merge-watch` checks the revert's own merge commit the same way.
3. **"Reverted" is reported only when the revert is merged and healthy.** The plan stays paused until the owner writes `Resume` on
   the recovery PR, after reading the report.
4. **If the revert is not merged and healthy 30 minutes after the original merge** (its review wants changes, its CI is red, it
   breaks something itself), `merge-watch` opens a **stop issue** in agent-platform (title `STOP: agent merges`, by `agent-rosie`)
   and sends an urgent push. `merge-pr` refuses every merge, in every repository, while a stop issue by `agent-rosie` or `mmalyska`
   is open; the owner closes it. **A revert is never reverted.** The switch in `repositories.yaml` stays the owner's, since it is on
   the owner's path; the stop issue is the agents' own emergency brake.

A revert changes exactly the files of the merged PR, so it is inside the plan's scope.

### Reports (D6)

ntfy for "plan done", "broke and reverted" and "needs you" (the last one already exists). `merge-report` sends one daily summary of
what agents merged, with links, at 20:00 Europe/Warsaw, from a Paseo schedule in the trial pod. A day without merges sends nothing.

## Decisions for the owner

Merging this plan accepts the recommended option of each. To change one, comment on the PR.

- **D1. One switch and a fourth mode,** as above. The alternative, a setting per repository only, has no single stop.
- **D2 (again, from stage 3). No required check on GitHub; the gate runs twice instead.** rudi runs it before approving, `merge-pr`
  runs it again in another pod before merging, and `review-watch` still reports an approval against the gate. A required check
  would need a workflow and a ruleset change in every repository and a token in Actions; two runs in two pods, by two accounts, give
  most of its value without that. Weighed again after 30 days.
- **D3. Order of repositories:** the scratch repository (the tests), then agent-platform, then containers, each by one line in
  `repositories.yaml` after your yes. **home-ops waits for the hardening plan's T01 to T08** (its D3: comment filter, drift check,
  egress on all workspaces) and for your yes.
- **D4. In home-ops, merging is limited by path,** not only by the plan's scope: `repositories.yaml` gets `merge_paths` for
  home-ops, first apps without data that you name when you switch it on. `merge-pr` refuses a PR that changes anything outside.
- **D5. 30 minutes for the whole recovery, and the revert is a PR,** reviewed by rudi, never a push to the default branch: 15 minutes
  to find the break, the rest to review, merge and check the revert. The plan pauses until you write `Resume` on the recovery PR. A
  revert that does not go through in time opens a stop issue that halts every agent merge, and you get an urgent push.
- **D6. Reports** as above: three kinds of push, one daily summary at 20:00.
- **D7. A merge that restarts a workspace stays with you in this stage.** Set as `hold_paths` of home-ops in `repositories.yaml`, not
  in a script: `cluster/apps/ai/agent-workspaces/**` (it also holds the `dev-workstation` digest) and `cluster/apps/system/dev-workspace/**`.
  `merge-pr` refuses a PR that changes one; the orchestrator reports "would merge" for it, as in stage 3.
  The spec wanted home-ops to start with the workspaces; but a restart cuts off the reviewer, Hermes and the orchestrator itself, and
  nothing yet tells the orchestrator that the other pods are idle. Weighed again for stage 5.
- **D8. Hermes keeps Renovate until stage 5.** Its Codex use (about 13 % of a weekly limit in G9) goes away then.

## Your part

| Task | What |
|---|---|
| H01 | Merge T01 to T05 in order. T05 restarts the four agent pods |
| H02 | After M1 to M8 and M5b passed in the scratch repository, and T09 to T11 (fixes, rules, image): switch agent-platform to `merge`, with `hold_paths` for its merge tools and rules (a PR the agent opens) |
| H03 | After a week without a broken merge there: containers |
| H04 | When the hardening plan's T01 to T08 are done: home-ops, with the first `merge_paths` |
| H05 | Decide on the plan for stage 5 (T08), and after 30 days whether the success criteria held (T07) |

## Order

```text
T01 (merge-pr, switch) ─┐
T02 (merge-watch)      ─┼─> T04 (rules) ─> T05 (image, pods) ─> H01 ─> T06 (tests M1-M8) ─┬─> T09 (fixes) ─┬─> T11 (image) ─> H02 ─┬─> H03 (containers, a week later)
T03 (merge-report)     ─┘                                                                 └─> T10 (rules) ─┘                       ├─> T08 (plan for stage 5) ─> H05
                                                                                                                                   ├─> T07 (30 days) ─> H05
                                                                                                        hardening T01-T08 ─> H04 (home-ops)
```

## Quality gates

| Area | Check |
|---|---|
| Scripts | Tests with faked GitHub and Argo CD answers, `shellcheck`/`python3`, in CI: each condition of `merge-pr` alone; a revert of a broken merge; the switch |
| Rules | The orchestrator's steps name `merge-pr` and `merge-watch`; no `gh pr merge` left in `agent-rules/` |
| Image, pods | Goss checks for the three scripts; `task lint:manifests -- agent-workspaces` |
| Live | M1 to M8 and M5b in the scratch repository, before any real repository is switched |

## Authorization and runtime impact

- **With the approval,** the orchestrator may merge in repositories set to `merge`, while `merging: on`. Switching a repository is a PR
  on your path, so each one is your decision.
- **Still yours:** your paths (GitHub enforces it), merges that restart a workspace (D7), the switch, the order of repositories.
- **Restarts:** the four agent pods with T05, and again with T11.

## Risks

| Risk | Mitigation |
|---|---|
| rudi approves something wrong and it merges | The gate runs twice (D2); `merge-pr` refuses the owner's paths itself; `merge-watch` reverts within 30 minutes; the switch and the stop issue stop everything |
| A broken merge is not seen by any check | Health per repository (CI, image, Argo CD); the 30-day criteria; the daily summary for the owner |
| A revert does not go through (its own review fails, CI is red) | 30 minutes after the original merge: the stop issue halts every agent merge and an urgent push goes out; a revert is never reverted |
| A merge restarts the pod that is working | D7: those merges stay with you |
| Codex runs out with more rounds | G9: about 0.4 % of a weekly limit per review; the 5-hour windows never passed 43 % |

## Rollback

`merging: off` in `agent-rules/repositories.yaml` stops every merge at the next run. Then revert the PRs of this stage, the newest
first. The pods go back to the image tested in T06 with a revert of T11's digest change in home-ops, and to the image before stage 4
with a revert of T05's after that; reverting T05's first would conflict with T11's and skip the tested image.
