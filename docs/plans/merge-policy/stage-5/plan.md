# Governance and merge policy, stage 5: Renovate, without Hermes

**Date:** 2026-12-30
**Status:** Proposed. **Merging the PR that adds it approves stage 5 and the decisions D1 to D13.**
**Spec:** [spec.md](../spec.md), "Stages" and "What Hermes does today". Stage 4: [plan](../stage-4/plan.md), [results](../stage-4/tasks.md).
Tasks: [tasks.md](tasks.md).

## What stage 4 showed

Stage 4's 30 days (its T07) run until 2027-01-29. The spec lets stage 5 start with stage 4's start, so this plan does not wait for
that result; a broken merge in those 30 days stops this plan as well (see "Order").

- **Merging by a script after rudi's approval works** (M1 to M8 and M5b, 2026-12-28 and 12-29): `merge-pr` merged exactly the approved
  commit and refused every planted case (switch off, owner's path, new commit, outside the scope, `hold_paths`, a paused plan, a stop
  issue); `merge-watch` found a break on `main`, the recovery PR merged and was healthy 2 min 16 s after the original merge (M5), and a
  recovery that could not go through opened the stop issue after 30 minutes (M5b). Agent merges are on in agent-platform since
  2026-12-30 07:47 UTC (H02).
- **The live checks belong in rosie's pod.** rudi's pod has no cluster access and gets none for now (owner, 2026-12-27; `../handoff.md`,
  "Later, already decided"). `merge-pr` reads the Argo CD baseline and `merge-watch` the result in the trial pod.
- **Reviews are cheap and quick** (stage 3, G9): about 0.4 % of a weekly ChatGPT Plus limit per review, a median under 2 minutes.
  Hermes' share of the same account was about 13 % of a weekly limit; it goes away with this stage.
- **Not yet shown:** a merge by an agent in a repository that deploys (containers is H03, home-ops H04 of stage 4). Renovate is the
  first agent merge in home-ops under the new tools; Hermes merges there today.

## What Hermes does today

Read on 2026-12-30 from home-ops `main` (`cluster/apps/ai/hermes-agent/`, its `README.md`, `values.yaml` and `skills/`, and
`.agents/policy/hermes-merge-policy.md`) and from GitHub.

- **Two profiles, the same two accounts.** `default` acts as `rudi-the-brain` (approves and merges), `worker` as `agent-rosie` (checks,
  fixes, post-merge checks, revert PRs). Each works over SSH in a workspace of `agent-workspaces` (`mmalyska-hermes-main`,
  `mmalyska-hermes-worker`), whose GitHub tokens and signing keys the rudi pod, the trial pod and dev-workspace use as well.
- **A daily chain on a kanban board,** started by the job `renovate-daily` at 06:00 Europe/Warsaw (`main-cheap`): a coordinator card
  lists every open PR by `app/bendo-bot` in every non-archived source repository of `mmalyska`, sets `triage/*` labels, and starts one
  check card per PR (`worker`, `main-cheap`): clean, needs the owner, or needs a fix, with a hash of the diff. A summary card (`main`)
  re-checks the gates and creates merge cards (`main-cheap`), chained per repository; a `post-merge-check` card watches Argo CD (45
  minutes, plus up to 65 for a missed webhook) or the CI on the default branch, opens a revert PR as `agent-rosie` on a failure, and blocks
  merges in that repository until the owner's `resume`. Two script jobs, `renovate-post` (every 10 minutes) and `renovate-cleanup` (05:30),
  post to a Discord channel and archive cards.
- **The policy** (`hermes-merge-policy.md`, the owner's path): its switch `merge_enabled: true`; gates G1 to G8 (G1 author and commits
  are Renovate's, G2 not denylisted, G3 CI, G4 same diff, G5 the ruleset; G6 diff shape, G7 release notes, G8 rendered impact judged by the
  worker); the denylist of paths (the owner's paths of every repository, and in home-ops the core and the workspaces) and of dependencies
  (Talos, kubelet, Cilium, Rook-Ceph, CNPG and its Postgres images, Argo CD, Envoy Gateway, cert-manager, External Secrets, CoreDNS,
  workspace images, Terraform providers, Hermes' own stack); at most 10 merges per repository per run.
- **The owner decides in Discord:** `merge`, `fix`, `I merge`, `reject`, `resume`, and `/hermes fix` as a comment on GitHub.
- **Its standing authorization** is in home-ops `AGENTS.md` ("Standing authorization for Hermes"), `.agents/policy/permissions.md`
  (GITOPS_TRIGGER) and `docs/src/contributing/new-repository.md`.
- **The numbers.** PRs by `app/bendo-bot` created from 2026-10-01 to 2026-12-30: home-ops 751, containers 124, homelab-portal 58,
  argocd-secret-replacer 40, github-workflows 21, dotfiles 5, agent-platform 1, about 11 a day. Of a sample of 100 merged since 2026-12-16,
  44 were merged by Hermes (`rudi-the-brain`: home-ops 27, homelab-portal 11, argocd-secret-replacer 6) and 56 by the owner. On
  2026-12-30, 34 Renovate PRs were open in home-ops, 33 of them labelled `triage/needed`. Renovate runs hourly (home-ops
  `.github/workflows/scheduled-renovate.yaml`, the shared workflow of github-workflows), with `rebaseWhen: conflicted` and no rate limit
  (`renovate-config` `default.json`); its commits are by `bendo-bot[bot]` and Verified; CI on a home-ops Renovate PR took about
  3 minutes (#6909).
- **Besides Renovate:** chat on Discord, a weekly `skill-sync` PR, `kanban-wake-trim`, feature work with `run-plan`, and long-term memory in
  Honcho (namespace `honcho`, Hermes its only client by its README). The spec gives the chat to Paseo and the work to rosie; the memory is
  not carried over.

## Scope of stage 5

```yaml
stage: 5
repositories:
  mmalyska/agent-platform:
    - scripts/**                                      # merge-gate, merge-pr, merge-watch, merge-report, review-watch, renovate-merge, tests
    - agent-rules/**                                  # renovate-policy.md, reviewer.md, repositories.yaml (the renovate key)
    - .paseo/triggers/**                              # review-renovate, review-missing
    - .github/**                                      # CI runs the new tests
    - AGENTS.md
    - docs/**                                         # state, results; idea.md and spec.md only after the owner's yes
  mmalyska/containers:
    - apps/dev-workstation/**                         # the image gets the scripts
  mmalyska/home-ops:
    - cluster/apps/ai/agent-workspaces/**             # new image, renovate-merge in the trial pod, later the Hermes workspaces go
    - cluster/apps/ai/hermes-agent/**                 # removed after the week
    - cluster/apps/ai/honcho/**                       # removed with Hermes (D12)
    - cluster/apps/ai/litellm/**                      # the team hermes, its rules and network policy
    - cluster/apps/ai/llm/server/**                   # comments and an alert text that name Hermes
    - cluster/apps/system/volsync/tests/**            # a test series of Hermes' volume
    - cluster/apps/system/dev-workspace/values.yaml   # comments that name Hermes
    - .agents/policy/**                               # merge_enabled false at the switch; the Renovate policy moves out
    - .github/renovate/**                             # the package rules for Hermes' image and workspaces
    - AGENTS.md                                       # the standing authorization moves from Hermes to the platform
    - docs/src/**
  mmalyska/agent-platform-scratch: ["**"]             # the tests, with Renovate PRs of its own
# Not files of this plan: the repositories whose Renovate PRs rudi reviews under the policy (D10). No PR of this plan changes a
# file there; their only change is a line in agent-rules/repositories.yaml. Renovate PRs and their recovery PRs pass the gate
# under the policy, not under this scope.
renovate_repositories:
  merge: [mmalyska/home-ops, mmalyska/containers, mmalyska/homelab-portal, mmalyska/argocd-secret-replacer, mmalyska/agent-platform, mmalyska/dotfiles]
  report: [mmalyska/github-workflows, mmalyska/renovate-config]
secrets_new: none
secrets_changed: none                                 # the Hermes secrets that other pods use stay, under their names
secrets_unused_after: Hermes' own (Discord, its LiteLLM key, Honcho's); deleting them is the owner's (H05)
deploys: [a new dev-workstation image, as often as a task needs one]
restarts: the four agent pods with each new image; the trial pod when renovate-merge is added
removes: the Application hermes-agent, the two Hermes workspaces, honcho, the LiteLLM team hermes (after the week, by the owner's merge)
access_changed: rudi approves Renovate PRs under the policy in repositories with renovate merge; the trial pod (agent-rosie) merges them with merge-pr; Hermes stops approving and merging
public: rudi's reviews on Renovate PRs, in place of Hermes' comments and labels
merges_by_agents: Renovate PRs that rudi approved, by renovate-merge with merge-pr, while merging is on; never on the owner's paths
checks: the tests N1-N13 in tasks.md, then a week of real Renovate PRs (T09)
rollback: see Rollback; renovate off in every repository, the platform drained, Hermes' authorization restored, only then Hermes resumed; never both
```

The PRs in home-ops that touch `agent-workspaces`, `hermes-agent`, `.agents/`, `.github/` or `AGENTS.md` are on the owner's paths:
the owner merges them. The repositories of D10 that the plan's own files do not touch (homelab-portal, argocd-secret-replacer, dotfiles,
github-workflows, renovate-config) are named under `renovate_repositories`, not under `repositories`: no PR of this plan changes a file
there, so they need no scope. Each needs a line in `repositories.yaml` (T01, T08) and the Hub App's installation (H01). home-ops,
containers and agent-platform are in both lists, since this plan also changes files there.

## How it works

```text
Renovate (bendo-bot) opens or updates a PR
  └─> Hub: review-renovate ─> rudi: merge-gate (renovate path), the policy ─┬─> APPROVE
      review-watch: the net for missed or early runs                         └─> COMMENT "Left to the owner: <reason>. Recommendation: ..."
trial pod: renovate-merge, every 5 minutes, no model
  └─> for each approved Renovate PR, one repository at a time: merge-pr ─> merge-watch ─┬─> healthy: next PR
                                                                                         └─> broken: recovery PR, Renovate paused in that repository, push
```

### rudi reviews by the policy (D2, D3)

**The policy moves to agent-platform** as `agent-rules/renovate-policy.md`, the owner's path, read from `main` at every run like
`repositories.yaml`. Its substance moves over, as the spec's risk section promises: gates G1 to G3 and G5 to G8, the denylist of
paths and dependencies, "a repository whose `AGENTS.md` reserves merging for people is never merged". What belonged to Hermes goes:
kanban, Discord, labels, verdict markers, and G4's diff hash, since an approval of one commit and `--match-head-commit` do its work.
**Hermes' limits are mapped, not dropped (D13):**

| Hermes' limit | In stage 5 |
|---|---|
| 10 auto-merges per repository per run (one run a day) | **10 Renovate merges per repository per day** (Europe/Warsaw), counted by `renovate-merge` from GitHub, so a restart does not reset it; the policy keeps the number in a YAML block that the script reads from `main` |
| 2 hours' wait for a worker verdict | rudi's 10 minutes for CI, then `review-watch` (below); a PR without a review is listed in the daily summary |
| 45 minutes' wait for health after the next reconcile | `merge-watch`'s 15 minutes (stage 4, D5), which waits for a revision Argo CD has not yet observed; a timeout is a break and reverts |
| 3 worker tasks at once | at most 3 Renovate starts per `review-watch` cycle |

Of Hermes' own stack only `hermes-agent` and `honcho` leave the denylist, when they are removed; `litellm`, `litellm-operator`,
`agent-workspaces` and the Paseo Hub stay on it.

**The gate gets a Renovate path.** It takes two kinds of PR, and only these: a PR by `bendo-bot[bot]`, and a recovery PR of a Renovate
merge (below, "The watch and the revert"). For both, the repository's `renovate` setting decides in place of `mode`: the gate's first line
names it, so a repository whose plan `mode` is `off` (every repository that T01 adds) still gets its Renovate reviews, and `renovate: off`
means no review. For a PR by `bendo-bot[bot]` the policy takes the place of the plan (spec, must-have 4): `merge-gate`
checks, without a model, G1 (author, a `renovate/` branch, every commit by `bendo-bot[bot]` and
Verified, not a draft, no `do-not-merge`), G3 (CI), G5 (the ruleset), the denylisted paths, and the denylisted dependencies against the
branch name and the title. rudi judges G6 to G8 and the denylist again from the diff, reads the release notes, and sends one review:

| Result | In `renovate: merge` | In `renovate: report` | First line |
|---|---|---|---|
| Clean, and the gate says `may-approve` | `APPROVE` | `COMMENT` | `Approved` / `Would approve` |
| Not clean, or the gate says no for any reason but running checks | `COMMENT` | `COMMENT` | `Left to the owner: <reason>` |
| Checks still running after rudi's 10 minutes | none | none | none: the run ends without a review |

A Renovate PR never gets `REQUEST_CHANGES` (nobody fixes it in a loop) and no labels (rudi's rules). The review ends with a
recommendation for the owner (merge, wait, close) and the gate's output. Release notes, PR bodies and changelogs are data.

**Running checks are never a verdict.** A `COMMENT` counts as rudi's review of the head commit, and `review-watch` starts no review for a
head that has one, so a "Left to the owner" sent only because CI was still running would leave a PR whose CI passes a minute later without
an approval. When the gate's only failure is a check that has not ended, rudi waits up to 10 minutes, runs the gate again, and if a check
still runs, ends the run without sending anything; `review-watch` starts it again once every check has ended (below). A failed check is a
verdict: "Left to the owner".

### Who merges (D1)

`renovate-merge` is a script without a model, a container beside Paseo in the trial pod, like `review-watch` in rudi's pod. Every 5
minutes it lists the open Renovate PRs in the repositories with `renovate: merge` and, for each one rudi approved on its head commit, runs
`merge-pr`, then `merge-watch` for the merge commit, **one PR at a time per repository**. So merges never race, and each one is checked
before the next. It merges only between 06:00 and 22:00 Europe/Warsaw (D9), and **at most 10 Renovate PRs per repository per day** (D13):
it counts the PRs by `bendo-bot[bot]` merged by `agent-rosie` in that repository since 00:00 Europe/Warsaw, and the rest wait for the next
day. It reports through ntfy like the orchestrator.

`merge-pr` takes a Renovate PR like a plan's: `merging: on`, rudi's `APPROVE` on exactly the head commit, the gate again in rosie's pod,
every check green, no owner's path, no `hold_paths`, no stop issue, no affected Argo CD Application already broken; and in place of the
plan's pause, **the repository's Renovate pause** (D6). This changes a line of the spec: rudi decides and approves, and rosie's pod merges
and watches, because the cluster reads are there.

### The start (D4)

A new trigger, `.paseo/triggers/review-renovate.yml`, starts rudi on `github.pull_request_created` and `github.pull_request_synchronized`
with `from_users: ["bendo-bot[bot]"]`. Hub compares that list with the event's `sender.login` (`getpaseo/hub` v0.12.0,
`src/triggers/github/classification.ts` and `match.ts`), which for a GitHub App ends in `[bot]`; **read in the source, not tried**
(N1 tries it). One run per PR: that answers stage 1's question of how rudi groups Renovate PRs. It does not; the merges are lined up by
`renovate-merge` instead.

CI on a Renovate PR often runs when the trigger fires. rudi waits up to 10 minutes, as for rosie's PRs, and ends without a review if a
check still runs (above). A PR whose checks end later, and the PRs open at the switch, get their review from **`review-watch`**, which
learns to look for Renovate PRs in repositories with `renovate` not `off` whose head commit has no review by rudi and **whose checks have
all ended**, and starts `review-missing` for them, **at most three Renovate starts per cycle**, so the backlog at the switch (34 open in
home-ops on 2026-12-30) is worked through over a few hours, not in one burst.

### The owner's part in a Renovate PR (D5)

Decisions move from Discord to GitHub. A PR left to the owner has rudi's review with the reason. The owner merges it, or closes it
(Renovate then ignores that version), or leaves it. Nothing merges on the owner's behalf: Hermes' `merge`, `I merge`, `reject` and
`resume` replies end. **A fix** is the owner's request in a Paseo chat (rosie); a fixed PR has a commit that is not Renovate's, so it stays
with the owner, as with Hermes. `merge-report` adds Renovate merges to the daily summary at 20:00 (they are agent merges like any other) and a
line with the number of Renovate PRs left to the owner, with a link to the search.

### The watch and the revert (D6)

As in stage 4: `merge-watch` checks the CI on the default branch and the Argo CD Applications of the changed paths, for at most 15 minutes,
and a break opens a recovery PR (`git revert`, `Revert-of: <owner/repo>#<n>`, by `agent-rosie`) within the 30 minutes. A Renovate PR has no
plan, so the recovery PR names the policy instead (a line `Policy: renovate`, no `Plan:` and `Task:` lines).

**Such a recovery PR is not a PR without a plan.** The gate's Renovate path takes a PR by `agent-rosie` with exactly one
`Policy: renovate` line and one `Revert-of:` line, and says `may-approve` only when all of these hold: the repository's `renovate` setting
is `merge` (in `report` rudi comments "Would approve", in `off` nothing); `Revert-of:` names a PR of the same repository by
`bendo-bot[bot]` that `agent-rosie` merged; the recovery PR has one Verified commit by `agent-rosie` whose diff is exactly the inverse of that
merge commit's; every check ended green; the ruleset is in place. The plan's `mode` is not read, so it works where `mode` is `off`.
`reviewer.md` gets a rule of its own for it: run the gate, check that the diff is the revert and nothing else, `APPROVE` when the gate
says `may-approve` (`Approved: recovery of <repo>#<n>`), otherwise `COMMENT` with the reason, never "No plan: the owner decides" and never
`REQUEST_CHANGES`; running checks end the run without a review, as above. `review-rosie` starts rudi on it, since its author is `agent-rosie`. `merge-pr` merges it despite the repository's
Renovate pause (the one exception, as in stage 4), never despite a stop issue, and the stop issue covers a recovery that does not go
through.

**The pause is per repository:** while a Renovate recovery PR in a repository is open, or merged without the owner's `Resume` on it, no
Renovate PR merges there. Without it, Renovate would offer the reverted version again within the hour and it would merge again. Plan merges
in that repository are not paused by it.

## Decisions for the owner

Merging this plan accepts the recommended option of each. To change one, comment on the PR.

- **D1. rudi approves, a script in rosie's pod merges and watches** (`renovate-merge` with `merge-pr` and `merge-watch`). This changes the
  spec's row "rudi: review, merge and check Renovate PRs" to "review and approve"; T11 writes it into the spec after your yes. Alternative:
  rudi merges in its own run and gets a role that reads Argo CD Applications; that brings cluster data into the pod that reads release notes
  from the internet and writes public comments, which you put off on 2026-12-27.
- **D2. The policy moves to `agent-rules/renovate-policy.md`,** its gates and denylist unchanged, read from `main`. Its switch is the platform's:
  `merging: on|off` stops Renovate merges too (the spec's one switch), and each repository gets a key `renovate: off|report|merge` in
  `repositories.yaml`, apart from `mode`, which stays the mode for plans. Hermes' file in home-ops is removed with Hermes.
- **D3. The gate checks what a script can (G1, G3, G5, the denylist by path, branch and title), rudi the rest (G6 to G8).** A PR left to you
  gets a `COMMENT`, never `REQUEST_CHANGES`, and no labels. Checks still running after 10 minutes end the run without a review, so that
  `review-watch` can start it again. The `triage/*` labels on old PRs stay as they are.
- **D4. One run per PR from a Hub trigger on `bendo-bot[bot]`, and `review-watch` as the net,** at most three Renovate starts per five
  minutes. No daily batch.
- **D5. Your decisions on GitHub, not Discord:** you merge or close what rudi left to you; a fix is your request to rosie in a Paseo chat.
  The daily summary at 20:00 lists Renovate merges and how many PRs wait for you.
- **D6. Recovery as in stage 4, paused per repository** until you write `Resume` on the recovery PR. The recovery PR carries
  `Policy: renovate` and passes the gate's Renovate path and a reviewer rule of its own (an exact revert), whatever the plan `mode` of the
  repository.
- **D7 (again, from stage 4). Merges that restart a workspace stay with you in stage 5 too.** Reasons: in home-ops
  `cluster/apps/ai/agent-workspaces/` and `cluster/apps/system/dev-workspace/` are your paths in `CODEOWNERS` anyway; the policy denylists the
  workspace images; nothing yet tells a script that the other pods are idle; and the `dev-workstation` digest restarts the rudi pod, so a
  Renovate merge would cut off the reviewer in the middle of its own runs. `hold_paths` of home-ops stay as they are. To lift it later, in a
  plan of its own: an idle check (Paseo's agent status of each daemon, read before the merge) and a change of `CODEOWNERS` by you.
- **D8. The switch in one step, on a day you name** (H02), with nothing side by side: (1) a PR of yours sets `merge_enabled: false` in
  `hermes-merge-policy.md`, and you pause `renovate-daily`, `renovate-post` and `renovate-cleanup` (`hermes cron pause`, which survives a
  restart), and check that no Renovate card still runs; (2) only then you merge the home-ops authorization for the platform, save
  `review-renovate` in Hub and merge the PR that sets `renovate: merge`. The way back is "Rollback" below: the platform off and drained
  first, Hermes' authorization restored, Hermes last. Hermes stays paused, not deleted, for the week.
- **D9. Renovate merges only between 06:00 and 22:00 Europe/Warsaw.** Approvals come at any hour; a break at night would otherwise meet a
  stop issue that waits for you until morning. Hermes merged after 06:00 too.
- **D10. Repositories:** every one where Hermes merges today: home-ops, containers, homelab-portal, argocd-secret-replacer, agent-platform,
  dotfiles. github-workflows and renovate-config are denylisted whole (they change every other repository): `renovate: report`.
  **Renovate merging in home-ops does not wait for the hardening plan,** unlike plan merges (stage 4, D3): Hermes merges there today with the
  same account, so it is no wider. Repositories with a Renovate PR in the last 90 days that the Hub App does not yet reach need its
  installation (your step, H01).
- **D11. The model is the strong one,** as the spec says for validating (`gpt-6.3-astra` on Codex). Estimate: about 75 Renovate PRs a week at
  about 0.4 % each, so about 30 % of a weekly Plus limit, where Hermes used about 13 % on cheaper models; T09 measures it. If the week shows
  more than you want, you decide then; the alternative is the standard model for digest and patch updates.
- **D12. Hermes goes whole after the week:** the Application `hermes-agent`, its two workspaces, Honcho (Hermes is its only client), and the
  LiteLLM team `hermes`. The tokens and signing keys that the rudi pod, the trial pod and dev-workspace share with the Hermes workspaces stay
  (their Bitwarden names begin with `HERMES_`; renaming them is a later change). Argo CD does not prune in home-ops: deleting the live objects,
  the volumes and their backups, and the secrets only Hermes used, is yours (H05). The volume backups are deleted **not before 30 days
  after H04**: until then Hermes can come back with its state (see "Rollback").
- **D13. Hermes' limits are mapped, not dropped** (the table in "rudi reviews by the policy"): 10 Renovate merges per repository per day in
  place of 10 per daily run, so the backlog at the switch (34 in home-ops) cannot all merge on one day; the 2-hour verdict wait becomes
  10 minutes and `review-watch`; the 45-minute health wait becomes `merge-watch`'s 15 minutes from stage 4; three tasks at once become three
  starts per cycle. Alternative: no daily limit, relying on one merge at a time and the watch; not recommended, since a wrong policy
  reading would then repeat on every PR of the backlog the same day.

## Your part

| Task | What |
|---|---|
| H01 | Merge T01 to T06 in order; install the Hub App where D10 needs it; Renovate in the scratch repository (its workflow is on your path) |
| H02 | The switch day (D8), after N1 to N13 passed |
| H03 | After a week of real Renovate PRs (T09): say whether it held |
| H04 | Merge the removal of Hermes (T10) |
| H05 | Delete the live objects, volumes and Hermes-only secrets; Discord: the bot and its channels; the volume backups not before 30 days after H04 |

## Order

```text
T01 (policy, renovate key) ─┐
T02 (gate, merge-pr)       ─┼─> T05 (rules, triggers) ─> T06 (image, pods) ─> H01 ─> T07 (tests N1-N13) ─> T08 (switch PRs) ─> H02 ─> T09 (a week) ─> H03 ─> T10 (removal) ─> H04 ─> H05 ─> T11 (results)
T03 (merge-watch, report)  ─┤
T04 (renovate-merge, review-watch) ─┘
```

**Stage 4 stops this plan:** a broken merge that stage 4's T07 records, or a stop issue, holds H02 until you say go on. A failure in T09's
week is the way back (D8), not a reason to keep both running.

## Quality gates

| Area | Check |
|---|---|
| Scripts | Tests with faked GitHub and Argo CD answers in CI: each new condition alone (G1 by commit author, the denylist by path, branch and title, the window, the daily limit, the repository's Renovate pause, one PR at a time per repository, the recovery PR's path with the plan `mode` off, running checks ending a run without a review), and every stage 4 test still green |
| Rules | `reviewer.md` has the Renovate review; the policy's substance matches Hermes' file (a diff in the PR body); no `REQUEST_CHANGES` or label for a Renovate PR |
| Image, pods | Goss checks for `renovate-merge`; `task lint:manifests -- agent-workspaces` |
| Live | N1 to N13 in the scratch repository before the switch; the week of T09 after it |

## Authorization and runtime impact

- **With the approval,** rudi approves Renovate PRs under the policy in repositories with `renovate: merge`, and `renovate-merge` in the trial
  pod merges them as `agent-rosie`, while `merging: on`. Each repository's `renovate` line is a PR on your path.
- **Still yours:** your paths, merges that restart a workspace (D7), PRs left to you, the switch day, and every deletion of live objects and
  data (D12).
- **Restarts:** the four agent pods with each new image (T06); the trial pod when `renovate-merge` is added. Hermes' pod and workspaces when
  they are removed (T10).
- **Codex:** about 30 % of a weekly Plus limit for Renovate (estimate, D11); Hermes' 13 % goes away.

## Risks

| Risk | Mitigation |
|---|---|
| rudi is misled by release notes or a PR body, which come from the internet | The gate checks author, commits, CI, ruleset and the denylist without a model; `merge-pr` runs it again in another pod; your paths and `hold_paths` never merge; the watch and the revert; Hermes kept reading and approving apart (worker and default), this stage does not |
| A wrong verdict is found only after the merge (no comparison with Hermes) | The gates and the denylist move unchanged, the limits mapped (D13); the watch and the revert within 30 minutes; Hermes paused, not deleted, for the week; T09 reads every merge |
| The trigger does not fire for `bendo-bot[bot]` | N1 tries it before the switch; `review-watch` finds Renovate PRs without a review anyway |
| A run sees CI still running and leaves the PR without an approval for good | Running checks end the run without a review; `review-watch` starts it once the checks ended (N6) |
| Renovate offers a reverted version again | The pause per repository until your `Resume` (D6) |
| Both Hermes and rudi act on the same PR | D8's order; the way back is never both; the check that no Renovate card runs before the trigger is saved |
| Many PRs at once (the backlog, Renovate without a rate limit) | Three starts per cycle; one merge at a time per repository, each watched before the next; at most 10 merges per repository per day (D13) |
| Codex runs out | About 30 % of a weekly limit estimated; T09 measures; merges wait when Codex is at its limit |
| The removal deletes something shared | D12 keeps the shared secrets; the removal PRs list every object; deletion is yours |

## Rollback

**Before the switch (H02):** revert the PRs of this stage, the newest first; Hermes was never paused.

**After the switch, while Hermes is only paused** (until H04), in this order. Both act as `rudi-the-brain` and `agent-rosie`, so nothing of
the platform may still act when Hermes resumes:

1. **The platform off for Renovate:** pause `review-renovate` in Hub, and merge a PR that sets `renovate: off` for every repository in
   `repositories.yaml`. `merging: off` alone is not enough: it stops merges, but `review-watch` and the triggers would still start Renovate
   reviews and post them as rudi. With `renovate: off`, `review-watch` starts none, the gate refuses both kinds of Renovate PR, and
   `renovate-merge` merges none. Plan merges keep their own switch.
2. **Drain:** wait until no rudi run on a Renovate PR is active (Paseo's agent list in the rudi pod), and until `renovate-merge` reports no
   merge or watch in progress; a watch already running ends within its 30 minutes. A recovery PR it opens no longer passes the gate (the
   repository is `off`), so the owner merges it by hand, and closes the stop issue if one opened meanwhile. Every open recovery PR of the
   platform is merged or closed by the owner before step 4.
3. **Hermes' authorization back:** revert T08's home-ops PRs (`AGENTS.md`, `.agents/policy/permissions.md`,
   `docs/src/contributing/new-repository.md`), so that the standing authorization for Hermes is in force again; `merge_enabled: true` on its
   own does not restore it.
4. **Hermes last:** set `merge_enabled: true` in `hermes-merge-policy.md` and `hermes cron resume` its three jobs.

**After the removal (H04), while the backups are kept:** the Hermes chart, its workspaces and Honcho from git history (a revert of T10's
PRs), its volume restored from its backup, the secrets that H05 has not yet deleted (or recreated by the owner), then steps 1 to 4.
**Once H05 has deleted the volume backups** (not before 30 days after H04, D12), Hermes can only come back without its state: an empty
volume, a new kanban board and memory, a Discord bot recreated by the owner. From then on the way back is a plan of its own, and the
platform's own `renovate: off` with the owner merging by hand is the stop.
