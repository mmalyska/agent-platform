# Governance and merge policy, stage 2: paths and instructions

**Date:** 2026-12-19
**Status:** Proposed. **Merging the PR that adds it approves stage 2 and the decisions D1–D7.**
**Spec:** [spec.md](../spec.md). Stage 1: [results](../../../research/hub-trial.md). Tasks: [tasks.md](tasks.md).

## Scope of stage 2

What the approval covers. Anything else goes back to the owner as a change of this plan.

```yaml
stage: 2
repositories:
  mmalyska/agent-platform:
    - agent-rules/**                                  # new: orchestrator, sub-agent, reviewer
    - scripts/**                                      # the Hub watch, the hook files
    - .github/CODEOWNERS
    - AGENTS.md
    - docs/**                                         # state, results; idea.md only after the owner's yes
  mmalyska/containers:
    - apps/dev-workstation/**                         # the image gets the rules, the watch, the setting
    - .github/CODEOWNERS
  mmalyska/home-ops:
    - .github/CODEOWNERS
    - .agents/policy/hermes-merge-policy.md           # Hermes skips what it can no longer approve
    - cluster/apps/ai/agent-workspaces/values.yaml
    - cluster/apps/ai/paseo-hub/values.yaml           # memory request
    - docs/src/**
  mmalyska/claude-plugins: [.github/CODEOWNERS]
  mmalyska/dotfiles: [.github/CODEOWNERS]
  mmalyska/github-workflows: [.github/CODEOWNERS]
  mmalyska/renovate-config: [.github/CODEOWNERS]
  mmalyska/argocd-secret-replacer: [.github/CODEOWNERS]
  mmalyska/homelab-portal: [.github/CODEOWNERS]
  mmalyska/helm-charts: [.github/CODEOWNERS]
  mmalyska/vintagestory-mods-downloader: [.github/CODEOWNERS]
  mmalyska/agent-platform-scratch: ["**"]             # the test
secrets_new: [PASEO_HUB_REVIEW_WEBHOOK_SECRET]         # Hub creates it, the owner stores it (H02)
secrets_changed: none
deploys: [a new dev-workstation image, one small container in the rudi pod]
restarts: the trial pod, the rudi pod and both Hermes workspaces once (T09); Hub once (T09)
public: nothing new
merges_by_agents: none
checks: the tests S1-S7 in tasks.md
rollback: revert the PR; each repository stands alone
```

## Objective and non-goals

- **The owner's paths are enforced by GitHub in every repository,** not by instruction.
- **"Carry out plan X" works in any repository,** with one set of rules that no agent can change.
- **The gaps of the trial that do not need the gate are closed:** nobody notices a disconnected reviewer, a review that never comes
  (also on the owner's PRs), AI attribution in commits.
- **Claude's usage for one plan is known.**
- **Non-goals:** triggers for real repositories, the gate script (both stage 3), merging by an agent (stage 4), Renovate without Hermes
  (stage 5), moving interactive work to Paseo.

## The owner's paths

In these, `CODEOWNERS` names only `@mmalyska`. Everything else keeps `@rudi-the-brain @mmalyska`.

| Repository | Only the owner | Why |
|---|---|---|
| Every one | `.github/`, `AGENTS.md`, `CLAUDE.md`, `.claude/` | Workflows, `CODEOWNERS` itself, the agents' rules |
| Every one with plans | every `plan.md` and `spec.md` in its plan folder | The approval of work. `tasks.md` and `handoff.md` stay with the agents |
| agent-platform | `docs/idea.md`, `agent-rules/`, `scripts/`, `plugins/` | Rules, and code that runs in every agent pod |
| home-ops | `.agents/`, `provision/`, `cluster/bootstrap-application.yaml`, `cluster/projects/`, `cluster/appsets/`, `cluster/apps/core/` | Nodes, the core, how apps are deployed |
| home-ops, `cluster/apps/system/` | `external-secrets`, `cert-manager`, `keycloak`, `envoy-gateweay`, `kubelet-csr-approver`, `resource-guardrails`, `tuppr`, `talos-backup`, `volsync`, `cloudnative-pg`, `dev-workspace` | Secrets, login, the entrance, guardrails, backups and databases |
| home-ops, `cluster/apps/ai/` | `agent-workspaces`, `paseo-hub`, `hermes-agent` | What the agents run on and which secrets they get |
| containers | `apps/dev-workstation/`, `apps/argocd-secret-replacer/` | The agents' own image; the program that handles secrets |
| claude-plugins | `plugins/`, `.claude-plugin/` | Rules and hooks of every agent |
| dotfiles | `home/` | Installs rules and settings on every machine |
| github-workflows, renovate-config | everything | They change every other repository |

The spec lets agents merge changes to the home-ops workspaces from stage 4 on. Their `values.yaml` also holds the list of secrets a workspace
may read. So that folder is the owner's for now, and stage 4 separates the two.

## Agent rules

The trial kept the rules in the scratch repository's `AGENTS.md`. They move to `agent-rules/` in this repository, without anything that
belongs to one repository:

| File | For | New compared with the trial |
|---|---|---|
| `orchestrator.md` | The chat that carries out a plan | No review after 45 minutes: ask. Until then `review-watch` takes care of it. A fix counts as a sub-agent. State written at every review it sees. Remove heartbeats at the end |
| `sub-agent.md` | One task | Reads the plan's rules for the result, not only the task |
| `reviewer.md` | rudi | Looks at the commits for AI attribution. Never runs code of the branch. Does not repeat a suggestion it has already made |
| `models.md` | The table of grades and models | |

The image installs them under `/opt/agent-rules/`, owned by root, next to the resume plugin. A repository adds only what is special to it
(its checks, its plan folder) in its own `AGENTS.md`. The owner's message becomes:

> Carry out `<path of the plan>` as its orchestrator. Your rules are in /opt/agent-rules/orchestrator.md.

## Watch over the reviewer

A script in the image, `review-watch`, runs as a second container in the rudi pod. It uses no model, so it costs no usage. Every five
minutes it does two things.

**1. Is the reviewer there?** It reads `paseo hub status`. If the daemon is not connected, or `hub.execute` is missing, twice in a row, it
sends one push, and another when it is well again.

**2. Is a review missing?** It asks GitHub for the open PRs of the connected repositories that are not drafts and are by `agent-rosie` or
`mmalyska`, and whether `rudi-the-brain` has reviewed their latest commit. One query answers it for all of them.

| The latest commit has no review | What it does |
|---|---|
| First seen less than 10 minutes ago, or rudi is working on a review | Waits |
| After 10 minutes | Starts the review again |
| 15 minutes after that, still none | Starts it once more |
| 15 minutes after that, still none | One push to the owner: which PR, and that rudi did not review it |

It does not matter why the review is missing: an event lost while Hub was down, a run cut off by a restart, a failed agent. **It covers the
owner's PRs as well.** The orchestrator no longer repairs reviews, it only waits, and asks after 45 minutes.

**How it starts a review:** through a third trigger in Hub, `review-missing`, with the event `webhook.received`. The script sends the
repository, the PR and the commit to Hub's internal address, with a secret that can start this one trigger and nothing else. The
run has the same rules, model, time limit and entry in Activity as any other, and the off switch stops it too. Each attempt has a key of commit and
number, so Hub never starts the same one twice. The reviewer checks author and state of the PR itself, as always.

The public route stays as it is: only `/webhook` for GitHub. The new address is reachable in the home network only.

## Decisions for the owner

Merging this plan accepts the recommended option of each. To change one, comment on the PR.

- **D1. The list of your paths above.** It is meant to be strict at first. Each path given to the agents later is one line in
  `CODEOWNERS`.
- **D2. Workflows are yours too, also in Renovate PRs.** Of 93 Renovate PRs that rudi merged in the last month, about 10 changed
  `.github/` and 3 were in github-workflows. Those would wait for you. GitHub cannot tell a new digest from another change in the same file. The
  alternative leaves `.github/workflows/` to rudi: less work for you, but an agent could then change what runs with a repository's secrets.
- **D3. The rules are files in the image, not a skill** (the outline said skill). Both CLIs read them, every pod has the same version, and
  an agent cannot change them, since they belong to root. An installed skill lies on the home volume, where an agent could edit it, and each
  pod would have to be updated by hand.
- **D4. The trial pod keeps its name, its size and the limit of two sub-agents.** A new name means new volumes, logins and
  addresses. It used 2.0 of 4.5 GiB. The name can change when interactive work moves to Paseo.
- **D5. The watch sends to ntfy from the rudi pod.** If the whole pod is down, the cluster's own alerts report it.
- **D6. This plan is carried out by one session in dev-workspace, as in stage 1.** Nearly every PR is on your paths, so rudi could
  approve almost nothing.
- **D7. Missing reviews are found by a script and started again through Hub** (added 2026-12-20 at the owner's wish). Looked at and not taken:
  draft and back to ready by a script (it would act as rudi, and the triggers only listen to rosie and you); starting the agent directly in the pod
  (no secret needed, but it goes past the off switch, the time limit and Activity); a schedule in Hub (it would start a model every time, also
  when nothing is missing). The price: one secret, one trigger, and two PRs in home-ops instead of one.

## Your part

| When | What |
|---|---|
| Now | Merge this plan |
| H01 | Merge 11 small `CODEOWNERS` PRs, home-ops first, the rest in any order |
| H02 | Save the trigger `review-missing` in Hub and store its secret in Bitwarden. Merge the rules (agent-platform), the image (containers), then two PRs in home-ops. The last one restarts four pods |
| H03 | One evening for the tests: approve two PRs as rudi, start one chat, revoke and grant `hub.execute` |
| H04 | Decide on stage 3 |

## Order

```text
T01..T05 (CODEOWNERS) ──────────────> H01 ─┐
T06 (rules, watch) ─> T07 (image) ─> T08 ─> H02 ─> T09 (scratch) ─> H03 ─> T10
```

**The PR of home-ops (T01) is merged first:** Hermes reads its denylist from there, for every repository. The one of agent-platform
comes before T06 is merged, so that the rules are on your path from the start.

## Quality gates

| Gate | Method | Result |
|---|---|---|
| `CODEOWNERS` is valid | GitHub's `codeowners/errors` for the branch is empty; every path in it exists | NOT RUN |
| The right owner for each path | A script resolves a list of sample paths per repository | NOT RUN |
| Hermes goes on | Its policy on `main` lists every path it can no longer approve, before the paths change elsewhere | NOT RUN |
| Scripts | `shellcheck`, a test with a fake `paseo`, GitHub, Hub and ntfy | NOT RUN |
| The query finds missing reviews | Tried on 2026-12-20 on the trial's 12 open PRs: 11 reviewed, 1 without, all correct; cost 1 of 5,000 points | PASS |
| Image | Goss checks in containers: files there, owned by root, valid JSON | NOT RUN |
| home-ops | `task lint:manifests -- agent-workspaces`, `-- paseo-hub`, and the rendered diff | NOT RUN |
| Live | S1–S8 in [tasks.md](tasks.md) | NOT RUN |

## Authorization and runtime impact

- **With the approval,** the session opens the PRs of this plan without asking.
- **Still yours:** every merge, restarts, `hub.execute`, approving as rudi.
- **Restarts:** T08 restarts the trial pod, the rudi pod and both Hermes workspaces. Merge it when none of them is working.
- **A new image also reaches dev-workspace,** through its own Renovate PR, when you merge that.

## Risks

- **You become the bottleneck.** Most of the last month's work was on paths that are now yours. The share falls when rules and
  plans settle. If it does not, D1 is the place to loosen.
- **A wrong pattern leaves a path open or locks one by mistake.** The script over sample paths and S2 are there for this.
- **Hermes tries to merge what it cannot.** It reads its denylist from the policy in home-ops at each run, so that PR comes first, with an
  entry for each repository. Its exception for digest updates in github-workflows ends with it.
- **A commit is reviewed twice,** when a review ends just as the watch starts another. It waits while rudi works, and the reviewer looks for
  its own review before it sends one. What remains is harmless.
- **The rules say more than agents keep.** In the trial the limit of two sub-agents was broken once. Paseo 0.21.5 has no setting for it. The
  gate of stage 3 checks results, not behaviour.

## Rollback

| What goes wrong | Way back |
|---|---|
| A path blocks normal work | One line in `CODEOWNERS`; you can always approve yourself |
| The new image is broken | Revert the digest in home-ops |
| The watch sends too much, or starts too many reviews | Turn off `review-missing` in Hub, or remove the container from the rudi pod's entry. It never starts more than two per commit |

## Plan validation

A local pass by the author on 2026-12-19, not an independent review. Compared with the spec ("What stays with the owner", must-haves 2, 3
and 8), the results of stage 1, and the current files of the 11 repositories.

- **Changed on the way:** the skill became files in the image (D3). The watch was planned for stage 3; it moved here because it does not
  need the gate.
- **Checked:** Hermes holds no copy of the denylist in its scripts or skills, so changing the policy deploys nothing.
- **Not checked:** how the shared start script names its pod
  without more than the one restart.
