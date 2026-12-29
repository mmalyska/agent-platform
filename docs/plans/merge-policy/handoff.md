# Handoff: governance and merge policy

Updated 2026-12-27, session 15. Replace outdated text here instead of adding to it.

## Where it stands

- **The state branch is `docs/merge-policy-state`** (renamed from `docs/merge-policy-rollout`, 2026-12-22, by the rule of agent-platform #57). T08's PR merges it in.
- **Stage 1 is complete.** Paseo Hub and the orchestrator were tried, and **Hub stays** (owner). [Results](../../research/hub-trial.md), tests R1–R16 in
  [tasks.md](tasks.md).
- **Stage 2 is approved** (PR #40, D1–D7 as recommended). [Plan](stage-2/plan.md), [tasks](stage-2/tasks.md).
- **Stage 2 is complete** (2026-12-21): the owner's paths in all 11 repositories, the rules and `review-watch` in the image and the pods, S1 to S8 with a
  result. One gap: S6 was tried only for a PR of the owner.
- **Stage 3 is approved** (PR #44, 2026-12-21, D1–D8 as recommended): [plan](stage-3/plan.md), [tasks](stage-3/tasks.md). T01 to T07, T09, T10 and H01 to H03 are complete; every test G1 to G9 has a result. **Stage 3 is complete** (T08, #65). **Stage 4 is approved** (#65, 2026-12-27, D1 to D8): [plan](stage-4/plan.md), [tasks](stage-4/tasks.md).
  H03 (2026-12-26): the orchestrator carried out home-ops `.plans/alerts-ntfy` to the end; G8 PASS with gaps (see tasks.md).
- **Fixes the real plan turned out to need:** a reply without a commit got no review (home-ops #6852), fixed by agent-platform #56 and live
  since 2026-12-22 (containers #868, home-ops #6859). `merge-gate` refused every archive PR (home-ops #6882): fixed in T01 by the PR
  `fix/merge-policy-archive-scope`. After its merge the gate reaches the pods with the next image (`AGENT_PLATFORM_SHA` in containers,
  then the digest in home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, which restarts the four pods). That would be a fourth deploy;
  the scope allows two, so it is the owner's call (or it rides with the next Renovate bump). Until then rudi asks for a scope change on
  archive PRs and the owner merges on their own decision.
- home-ops `cluster/apps/ai/hermes-agent/README.md` still mentions the digest-only exception. Hermes' skills need no change.

| Runs now | Where |
|---|---|
| Paseo Hub 0.12.0, interface on the home network, `POST /webhook` public for GitHub only | home-ops `cluster/apps/ai/paseo-hub`, docs `docs/src/k8s/paseo-hub.md` and `paseo-hub-webhook.md` |
| The rudi pod `mmalyska-agent-rudi`, daemon `agent-rudi` in Hub, logged in to Codex | home-ops `cluster/apps/ai/agent-workspaces` |
| The trial pod `mmalyska-agent-trial`: rosie, the orchestrator's chats | The same |
| Three triggers, `review-rosie`, `review-owner` and `review-missing`, for all connected repositories | `.paseo/triggers/` here. The owner pastes them into Hub |

**Connected to Hub since 2026-12-21:** the scratch repository, agent-platform, containers and home-ops. In the last three rudi only comments
(`agent-rules/repositories.yaml`). No agent merges anything.

## Next

| Who | Task | Notes |
|---|---|---|
| Owner | Stage 4 H02: switch agent-platform to merge (the agent opens the one-line PR on the owner's path, `mode: merge` for agent-platform and `merging: on`; the owner merges it) | T06 complete 2026-12-29: M1 to M8 and M5b PASS; `merging: off` since #72 |
| Agent | Stage 4 T07 (30 days, a line a week) and T08 (the plan for stage 5), both after H02 | Before H04: home-ops `.agents/policy/permissions.md:95` names Hermes as the only exception; a `watch: ignore` entry for the Codespaces prebuild run on home-ops `main` |

The owner's test script (`test-pr.sh` on the laptop): opens an unsigned one-line PR as `mmalyska` in the scratch repository and restarts
the rudi pod 20 seconds later. A restart before the review starts only delays it: the deployment is `Recreate` and Hub keeps the event.

PRs of the approved plan are opened without asking. Every merge is the owner's. Solo, in dev-workspace (D6).

## What to know before starting

**Stage 4 T04 and T05, less push noise** (owner, 2026-12-27, after 22 pushes from the trial pod in one run: `agent-ntfy` pushes every
finished turn of every agent, sub-agents and heartbeat turns included):
- T04: `scripts/agent-ntfy` gets the value `marked` for `AGENT_NTFY_FINISHED`: a `Stop` event pushes only when the last assistant message
  starts with `QUESTION:`, `DECISION:` or `DONE:`; notifications and permission requests stay as they are. Tests in `scripts/test-agent-ntfy.sh`,
  documented in `scripts/hooks.md`. `agent-rules/orchestrator.md` makes the three markers a rule: the last message of a turn that stops for
  the owner starts with one of them.
- T05: `AGENT_NTFY_FINISHED: marked` for the trial pod in home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, with the new digest;
  dev-workspace keeps `on`.
- These files go beyond T04's list in tasks.md (inside the plan's scope): each PR names the owner's decision and asks for the owner's
  confirming comment.

**Accounts and access**

- dev-workspace acts as `agent-rosie`. It cannot change repository settings, and cannot push to `talos-jetson-orin`.
- It has no `exec` into the agent pods or Hub. Steps there are the owner's, over SSH. Give exact commands, and ask for the output.
- `paseo` over SSH in an agent pod needs `export PASEO_HOST=127.0.0.1:6767`. Never follow its advice to run `paseo daemon start`.
- **New secrets go into the Bitwarden project of the cluster.** In stage 1 they first landed in the project of dev-workspace, which the cluster
  cannot read (404), and where every agent here could. Say it each time.
- A new secret of an existing workspace takes two PRs in home-ops: the ID in `allowedBwsRefs` first.
- home-ops has Argo CD without pruning: something removed or renamed in git stays in the cluster until the owner deletes it. Compare the rendered
  objects before and after.

**For T01 to T05**

- Hermes holds no copy of the denylist: changing `.agents/policy/hermes-merge-policy.md` deploys nothing. Its digest-only exception for
  github-workflows has to end.
- In `CODEOWNERS` the last matching line wins. The scratch repository has a working example, tried with R14.
- GitHub's check for a branch: `gh api "repos/mmalyska/<repo>/codeowners/errors?ref=<branch>"`.
- home-ops has a folder with a typing error in its name, `cluster/apps/system/envoy-gateweay`. The pattern must have it too.

**For T06 to T08**

- The start of the orchestrator's, sub-agents' and reviewer's rules is `AGENTS.md` in the scratch repository.
- A query that finds missing reviews, tried on 2026-12-20 (cost: 1 point). A review counts if its commit is `headRefOid`:

  ```graphql
  query($q: String!) {
    search(query: $q, type: ISSUE, first: 50) {
      nodes { ... on PullRequest {
        number isDraft headRefOid author { login } repository { nameWithOwner }
        reviews(last: 20, author: "rudi-the-brain") { nodes { submittedAt state commit { oid } } }
      } }
    }
  }
  ```

  with `q` = `repo:<owner>/<name> is:pr is:open draft:false`.
- Starting a run over `webhook.received` is read in Hub's documentation (`public-docs/hub/triggers/webhooks.md`), **not tried**.
- Hub matches `from_users` against who caused the event, not the PR's author. So nothing that rudi does on GitHub starts a review.
- Both pods use one start script through a YAML anchor, so a change restarts both. Let the start push name its pod in T08, which restarts them
  anyway.

**Hub and Paseo, learned in the trial**

- A 401 or 403 makes the daemon give up for good (`revoked` in `paseo hub status`). How to connect it again: home-ops
  `docs/src/k8s/paseo-hub.md`, "Restarts". It gets a new identity, so every trigger must be saved again.
- The gateway answered such a 403 by itself while Hub restarted. Fixed with home-ops #6817. When Envoy Gateway is updated, check that both
  policies `*-websocket-upgrade` are still `Programmed`, and whether their issue 9452 is solved.
- Hub does not repeat a failed run. The off switch (`hub.execute`) pauses: waiting events start when it is back, up to 30 minutes later.
- GitHub shows the list "Subscribe to events" only while the App's webhook is active.
- Paseo has no setting for the number of sub-agents. The orchestrator exceeded its limit of two once.

**Working here**

- Claude Code's auto mode refuses some steps around identity, tokens and agents without prompts ("Undermining Oversight"). In stage 1: running
  Hub's parser over the triggers, and downloading an Envoy binary. Do what is possible without it, say what was not checked, and leave the
  permission to the owner.
- No Paseo, Hub or other agent server in dev-workspace (memory).
- A Terraform PR of home-ops is applied only after its run is confirmed in HCP Terraform. That needs the owner's consent each time.

## Open ends

- **Reacting to replies at once instead of by polling (to check, not decided; owner, 2026-12-22).** `review-watch` sees a reply after
  5 to 10 minutes. A trigger in Hub on GitHub's comment and review-thread events, filtered to the owner's accounts, could start the review
  directly. Not verified that Hub 0.12 can: its `src/triggers/configuration/events.ts` at v0.12.0 names `github.pull_request_comment_created`,
  `github.issue_comment`, `github.pull_request_review` and `github.pull_request_review_comment`, and the Paseo app knows
  `github.pull_request_comment` and `github.pull_request_review` as attachment kinds. Neither proves a working trigger. To check: whether
  `from_users` filters these events, whether a reply in a review thread arrives, whether the App's installation subscribes to them, and how
  such a trigger avoids starting on rudi's and bendo-bot's own comments and on replies after a review that wanted nothing. `review-watch`
  would stay as the net under it.
- **The test PRs in the scratch repository:** #4 to #15, #17 to #20 and #23 are closed. The results link to them: do not delete the repository or its branches.
- **R8, second half,** was not run: a comment with orders by an account that is none of the three.
- **TODO, small fixes from stage 4's reviews** (rudi's remarks on approved PRs, 2026-12-27; none blocks merging):
  - `scripts/merge-pr` (#66): with two matching sources in one Application, the baseline keeps only the first source's revision; record
    each matching source's index and revision, and test it.
  - `scripts/merge-report.md` (#68): it says a run asks GitHub nothing when no repository is in mode `merge`, but it still reads
    `repositories.yaml` from GitHub; say "makes no PR queries".
  - `agent-rules/orchestrator.md` step 11 (#69): quote the verdict's `- recovery` line only when it is there; when the deadline had
    passed, `merge-watch` prints none, so say that no recovery PR was opened.
  - `.github/workflows/scripts-check.yaml`: its `shellcheck` line names scripts one by one and misses `scripts/merge-report` (the tests run).
  - `scripts/merge-pr` (T06 run, 2026-12-28): the owner's `` `Resume` `` in backticks (Markdown code) does not count; `resumed()` strips
    spaces and a trailing `.` or `!` only. Accept the word in backticks too, or say in the rules to write it plain.
  - `scripts/merge-pr` (T06 run): the pause check lists the closed PRs of every repository in `repositories.yaml`; one reset GitHub read
    (containers) made a dry run in the scratch repository end with exit 2. Retry a read once, or limit the check to the plan's repositories.
  - `scripts/merge-watch` (T06 run): its verdict prints the intermediate `merge-pr` refusals with their first line cut off
    ("merge-pr refused:  mode merge", "t 3caf6ba)").
  - `scripts/merge-report.md` (T06 run, M8): its suggested schedule prompt "Run `merge-report` and end. Change nothing." made a Haiku
    agent run `--dry-run` (it took the push for a change). Suggest the prompt of schedule df02201f instead: the plain command with
    `echo "exit=$?"`, the push wanted, no file or repository touched.
- **TODO, process gaps of the orchestrator** (seen in stage 4 T01 to T05, 2026-12-27; for `agent-rules/orchestrator.md`):
  - A merge of the state branch pushed on its own to an open PR costs one of rudi's three rounds (#66 lost round 2 to it). Rule: merge
    the state branch into the task's branch before the sub-agent starts, or as a local commit that goes out with the next fix push.
  - Parallel PRs that each carry the state conflict in `tasks.md` after the first squash merge (#66 and #68). Rule: name the merge
    order to the owner, and bring the second PR up to date after the first merge (an approving review does not count as a round).
  - Merging `main` into the state branch: `tasks.md` takes main's text with only the state's `- Status:` and checkbox lines; check that
    `git diff origin/main -- tasks.md` shows nothing else. Otherwise the next PR undoes task text already on main (#68, review 3).
  - Keep a remark for later in one list (like this one), not in a status line: status lines are rewritten when a task ends, and two
    remarks were lost that way.
  - A task that spans two repositories (T04, T05) has one sub-agent and two PRs; the rules say nothing about it. It worked; say so.

## Sources

| Fact | Where |
|---|---|
| Triggers, YAML reference, daemons, security, API | `getpaseo/paseo` at v0.21.5, `public-docs/hub/**` |
| What the trigger parser accepts | `getpaseo/hub` at v0.12.0, `src/triggers/configuration/` |
| How a daemon connects, retries and gives up | `getpaseo/paseo`, `packages/server/src/server/hub/relationship-controller.ts` and `relationship-remote.ts` |
| Why Hub refuses a daemon | `getpaseo/hub`, `src/daemons/registry.ts` |
| Sub-agents, worktrees, heartbeats | `getpaseo/paseo`, `public-docs/orchestration*.md`, `mcp.md` |

## Observed, to weigh in the stage 4 results

- **The limit of three review rounds hits changes that need more grooming** (owner, 2026-12-27, second time): #65 (the stage 4 plan, four
  rounds, each finding real) and #67 (T02 `merge-watch`, stopped after three rounds with three real gaps in error handling). The owner chose a
  fix round without a fourth review on #67. Possible answers for later: settle the hard design points in the plan before the task (as the
  owner's rule "scripts know no repository" did), a higher limit for strong-grade tasks, or a different stop than a fixed number.
  Hub still starts rudi on every push, so a "review 4 of 3" arrives anyway and only informs.

## Later, already decided

- **Read-only cluster access for rudi: later** (owner, 2026-12-27, not in stage 4). It would let rudi check what a home-ops diff refers to
  (namespaces, CRDs, StorageClasses, names and states, never values) and see prune-pending resources before approving. The price: the pod
  that approves would read the cluster while reviewing public input, so a misled rudi could paste cluster data into a public comment;
  egress (hardening H1) does not stop that, since the internet stays open. Limits if it comes: home-ops reviews only, names and states only,
  cluster text is data. Until then `merge-pr` and `merge-watch` check the live state in rosie's pod.
- Stage 3: the gate script, triggers for real repositories, rudi reports "would approve". Its plan: [stage-3/plan.md](stage-3/plan.md).
- After stage 2, with a [plan of its own](../interactive-paseo/plan.md): interactive work moves from dev-workspace to Paseo, and dev-workspace is removed (its D1 proposes to
  keep the pod). The fallback is the
  local devcontainer on the owner's laptop. Before that: another way for SSH to the agent pods, and a check of its volumes for work that was
  never pushed.
- **After the trials** (owner, 2026-12-21), with a plan of its own: "from trial to permanent". A guide to set the platform up from zero
  (`docs/bootstrap.md`: the GitHub App, Bitwarden, logins, Hub, triggers, rulesets, in order), names without "trial", the platform's own image,
  and proof: a fresh pod set up from the guide, and Hub restored from its backup. Best together with the move of interactive work to Paseo. **No
  documents for it before.**
  It also gets **a guide to enable a new repository** for the platform (owner, 2026-12-27): the line in `agent-rules/repositories.yaml`, the
  GitHub App's installation, `CODEOWNERS` and the ruleset in the repository, its `AGENTS.md` lines (checks, plans and their state, the
  `Plan:`/`Task:` lines), and the order in which to switch modes. With it, **`review-watch` reads its list from `repositories.yaml`** (every
  repository whose mode is not `off`) instead of `REVIEW_WATCH_REPOS` in home-ops, so the list lives in one file, read from `main`, without a
  restart. Today a repository's setup is spread over six places: `repositories.yaml`, `REVIEW_WATCH_REPOS`, the App installation, the triggers
  in Hub, `CODEOWNERS` and the ruleset.
