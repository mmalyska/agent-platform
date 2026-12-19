# Governance and merge policy: plan

**Date:** 2026-12-18 (reworked the same day around the owner's three flows)
**Status:** Proposed. **Merging the PR that adds it approves stage 1 and the decisions D1–D6.** Stages 2 to 5 are an outline;
each gets its own detailed plan, which the owner approves the same way.
**Spec:** [spec.md](spec.md), changed in the same PR. Tasks: [tasks.md](tasks.md).

## Scope of stage 1

What the approval covers. Anything else goes back to the owner as a change of this plan.

```yaml
stage: 1
repositories:
  mmalyska/dotfiles:                                 # dev-workspace works as agent-rosie
    - home/dot_gitconfig.tmpl
    - home/.chezmoidata/remote-workspace.yaml
    - home/.chezmoitemplates/workspace-agents.md
    - docs/remote-workspace.md
    - tests/ai/**
  mmalyska/home-ops:
    - provision/terraform/cloudflare/firewall.tf     # owner's path
    - cluster/apps/ai/paseo-hub/**                   # new app
    - cluster/apps/ai/agent-workspaces/values.yaml   # one new pod
    - cluster/apps/system/dev-workspace/**           # rosie's token and key (H01)
    - docs/src/k8s/**
    - .github/mkdocs/mkdocs.yml                      # the new page in the menu
  mmalyska/agent-platform:
    - docs/**                                        # state, results; idea.md only after the owner's yes
  mmalyska/agent-platform-scratch:                   # new, public, the owner creates it (H03)
    - "**"
secrets_new:                                         # the owner creates them in Bitwarden (H02)
  - PASEO_HUB_GITHUB_CLIENT_SECRET
  - PASEO_HUB_GITHUB_PRIVATE_KEY
  - PASEO_HUB_GITHUB_WEBHOOK_SECRET
  - PASEO_HUB_OWNER_PASSWORD
  - AGENT_RUDI_PASEO_PASSWORD
secrets_changed:
  - GITHUB_TOKEN of dev-workspace                    # deleted from its own project (H01)
secrets_reused:                                      # already used in the agent-workspaces namespace
  - HERMES_WORKER_GITHUB_TOKEN                       # agent-rosie, now also for dev-workspace (H01)
  - HERMES_WORKER_SIGNING_KEY                        # the same
  - HERMES_MAIN_GITHUB_TOKEN                         # rudi-the-brain
  - HERMES_MAIN_SIGNING_KEY
  - AGENT_TRIAL_NTFY_TOKEN                           # publishes to one topic only
deploys: [paseo-hub (new), one new pod for rudi, two Cloudflare firewall rules]
restarts: dev-workspace once (H01, ends its sessions); Hub, the rudi pod and the trial pod during the tests (H08)
public: one path, POST /webhook on its own hostname, for GitHub's addresses only
merges_by_agents: none
checks: the tests R1-R16 in tasks.md
rollback: revoke hub.execute in the rudi pod, remove the public route, then revert the home-ops PRs
```

## Resume state

```yaml
task: merge-policy
profile: deep
topology: solo
owner: the session that holds this plan (Claude Code or Codex in dev-workspace)
integrator: not applicable (solo)
base_sha: eeb27f5
branch: docs/merge-policy-plan, then <type>/merge-policy-<suffix>
worktree: one per branch, under .worktrees/ of the repository it changes
status: plan waits for approval
next_action: after the merge, T01 and T02 (agent) and H02, H03 (owner), in any order
```

Progress goes into `tasks.md`, not here, so that this file needs the owner once.

## Objective and non-goals

- **Objective of stage 1:** show that the first two flows of the spec work, except for the merge itself:
  1. The owner tells an agent in a Paseo chat to carry out a plan. It gives each task to a sub-agent, gets every PR reviewed
     by rudi through Hub, has findings fixed, and tells the owner about blockers.
  2. The owner opens a PR and gets a review by rudi. Nothing else happens to it.
- **And:** no agent holds the owner's GitHub token any more.
- **Ends when** R1–R16 have a recorded result and the owner decides on Hub: go on, or take the spec's fallback (a Paseo
  schedule starts rudi).
- **Non-goals:** moving interactive work out of dev-workspace (later, see the outline), merging by an agent (stage 4), the gate script (stage 3), real repositories, Renovate, Slack, Discord and
  alerts.

## Architecture

```text
owner ── Paseo chat ──> ORCHESTRATOR, in the trial pod, as agent-rosie
                          │  one sub-agent per task: own worktree, model from the task's grade
                          │  reads the state of its PRs, passes findings back, reports blockers
                          ▼
                        PR on GitHub (scratch repository) <──── PR of the owner, from the laptop
                          │ App mmalyska-paseo-hub: signed event
                          ▼
                        Cloudflare: GitHub's addresses only
                          ▼
                        envoy-external: POST /webhook only
                          ▼
owner ── home network ─> Paseo Hub ── outbound WebSocket of the daemon ── pod agent-rudi, as rudi-the-brain
                                                                            reviews; approves or returns it
```

**Hub reaches rudi only.** The trial pod is not connected to Hub, so Hub cannot start anything as rosie.

**Orchestrator** (a normal chat that the owner starts and can talk to at any time):

- Reads the plan and its tasks from `main`. Starts a sub-agent for each task whose dependencies are done, at most two at a
  time, in a worktree of its own, with the provider and model of the task's grade.
- A sub-agent does its task, opens the PR and labels it `by:claude` or `by:codex`.
- Paseo tells the orchestrator when a sub-agent ends. A review has no such signal, so a heartbeat asks every 10 minutes for the
  state of the open PRs, and is deleted when there are none.
- Findings go back to the sub-agent that wrote the change, from the second round to a strong model.
- When rudi has approved, it reports "would merge" and takes the next task. In stage 4 it merges here and checks the result.
- A question or a blocker goes to the owner in the chat and as a push. Tasks that do not depend on it go on.
- Keeps `tasks.md` current on its branch, so that a new chat can continue.

**Triggers in Hub,** three files:

| File | Event | Only from | rudi runs on | Does |
|---|---|---|---|---|
| `review-by-claude` | Label `by:claude` added, or new commits on a PR with it | `agent-rosie` | Codex, strong | Checks the PR against the plan; approves, or requests changes with findings |
| `review-by-codex` | The same with `by:codex` | `agent-rosie` | Claude, strong | The same |
| `review-owner` | PR opened, marked ready, or new commits | `mmalyska` | Codex, strong | Comments only; never approves or merges |

Each review is a new session. After three rounds without approval rudi says so, and the orchestrator brings it to the owner.

**Facts the design rests on,** read in the docs of Paseo 0.21.5 and Hub 0.12.0 and in Hub's source at `30fbca0` (2026-12-18,
newer than the release). None is tried yet:

- An agent with Paseo's tools can start sub-agents with any provider and model, in worktrees, is told when they finish, and
  can give itself a heartbeat.
- A Hub trigger names exactly one daemon and one fixed model. Every GitHub trigger must list its allowed authors.
- Without a webhook secret Hub rejects all GitHub events.
- A daemon connects outwards to Hub. Hub may start agents there only after `hub.execute` is granted in the pod.
- If the daemon is offline, Hub keeps the run until its `max_runtime` ends.
- Without `DATABASE_URL` Hub keeps its data in an embedded database in one directory, for one process at a time.
- Hub can give agents a token of the GitHub App (`run.github`), and its `reply` tool writes as the App. **We use neither:** a
  review must come from rudi's own account, or it does not count as a code owner's.
- The ruleset asks for a code owner's approval of the latest push. After that, any account with write access can merge, so
  the orchestrator will be able to, and cannot without rudi or the owner.

## Decisions for the owner

Merging this plan accepts the recommended option of each. To change one, comment on the PR.

- **D1. Which pods take part?** Recommended: **your trial pod as rosie, with the orchestrator, and one new pod
  `mmalyska-agent-rudi`.** The trial pod already has Paseo, rosie's account and your logins. Cost: 3 GiB more memory requested
  (mc1 and mc2 have about 8 GiB unrequested each) and two logins.
- **D2. Where does Hub keep its data?** Recommended: **the embedded database on a volume, with the usual backup.** PostgreSQL
  is decided at the end of stage 1, if Hub stays.
- **D3. The webhook gets its own hostname,** apart from the one of Hub's interface. The interface then never has a public
  name, as with Argo CD.
- **D4. The scratch repository is public:** `mmalyska/agent-platform-scratch`. GitHub Free has no rulesets or required
  code owners on private repositories, and the trial needs both.
- **D5. The model follows the work, not the account** (your answer of 2026-12-18; table in the [spec](spec.md), "Models").
  The grade is in each task; the orchestrator picks rosie's model from it, and the trigger files fix rudi's. Both pods are
  logged in to Claude Code and Codex.
- **D6. Triggers are deployed by you only.** The files live in the scratch repository under your `CODEOWNERS` path, and you
  paste them into Hub's dashboard. Whoever can deploy a trigger decides what runs as rudi, so no pod keeps a login to Hub.

**Already decided by you (2026-12-18):** dev-workspace gets rosie's token; yours is used only in the local container on your
laptop. It moves from stage 2 to the start of stage 1, because `review-owner` needs it: only then is a PR by `mmalyska`
really yours.

**What changes for you with it:** agents in dev-workspace can no longer bypass the ruleset, and you approve their PRs like
anybody's. Work that needs your account (repository settings, releases that need an admin) happens on the laptop or the website.

## Work split

| Where | What | Who | Delivery |
|---|---|---|---|
| dotfiles | Git name and address of a remote workspace: agent-rosie | T01 | Owner merges |
| GitHub, Bitwarden | Token and signing key of dev-workspace | H01 | Restarts dev-workspace |
| home-ops, Cloudflare firewall | PR A: the hook host admits GitHub only | T02 | Owner merges; Terraform applies it |
| home-ops, `paseo-hub` | PR B: Hub on the home network, not public | T03 | Owner merges |
| home-ops, `agent-workspaces` | PR C: the rudi pod | T04 | Owner merges |
| home-ops, `paseo-hub` | PR D: the public webhook route; first-login variables removed | T06 | Owner merges, after H05 |
| Bitwarden, GitHub App, scratch repository | Values, settings, creation | H02, H03 | |
| Scratch repository | Content, a small plan, `CODEOWNERS`, trigger files | T05 | Owner merges one PR |
| Pods, Hub's dashboard, the chat | Logins, enrolment, triggers, starting the orchestrator, restarts | H05–H08 | No `exec` from dev-workspace |
| agent-platform | Results | T10 | Owner merges one PR |

**Your time comes in five sittings:**

1. H01: dev-workspace changes to rosie. Independent of the rest, best first.
2. H02 and H03: secrets, the App, the scratch repository.
3. H04 and H05: merge A, B and C, then log in to Hub and the rudi pod.
4. H06 and H07: merge D, load three triggers, start the orchestrator's chat.
5. H08 and H09: restarts, then the decision.

## Order

```text
T01 ─> H01                      (dev-workspace as rosie; before H07)
T02 ──────────────┐
H02 ─> T03 ───────┼─> H04 ─> H05 ─> T06 ─> H06 ─> T07 ─> H07 ─> T08 ─> H08 ─> T09 ─> T10 ─> H09
   └─> T04 ───────┘                                        │
H03 ─> T05 ────────────────────────────────────────────────┘
```

PR D may not be merged before A is applied: the route would be open to everyone for that time.

## Quality gates

| Gate | Method | Result |
|---|---|---|
| dotfiles | `bash tests/ai/run.sh` and its CI | NOT RUN |
| home-ops manifests | `task lint:manifests -- paseo-hub`, `-- agent-workspaces`, and its CI | NOT RUN |
| No running agent workspace restarts | Rendered diff of PR C: only new objects | NOT RUN |
| Firewall | HCP plan of PR A: one ruleset changed, Argo CD's rules unchanged | NOT RUN |
| Public edge | R9 and R10 | NOT RUN |
| Trial | R1–R16 in [tasks.md](tasks.md) | NOT RUN |
| No secret, private hostname or Bitwarden ID in public repositories | Review of each diff, gitleaks (home-ops marks its IDs as it does today) | NOT RUN |

## Authorization and runtime impact

- **With the approval,** agents open the PRs of this plan without asking. In the scratch repository the orchestrator and its
  sub-agents create branches, PRs, labels and comments.
- **Still the owner's:** every merge, everything in Bitwarden, the GitHub App, logins, `hub.execute`, triggers, restarts.
- **Actors:** the build session works solo, without sub-agents. The orchestrator's sub-agents are what the trial tests.
- **Limits of dev-workspace:** no Paseo and no Hub is run here (memory). Hub is seen working for the first time after H04.
- **Quota:** each round costs Claude and Codex usage on your subscriptions. A review ends after 30 minutes at the latest.

## Rollback

| What goes wrong | Way back |
|---|---|
| dev-workspace cannot push as rosie | The old token stays valid until H01 is checked; put it back in Bitwarden and restart |
| The orchestrator does something unexpected | Stop it in the chat; stop its sub-agents in the Subagents track |
| rudi does something unexpected | Turn the triggers off in Hub, or `paseo hub permissions revoke hub.execute` in the pod. **Try this once in H08** |
| The public route looks wrong | Uncheck "Active" for the App's webhook, then revert PR D |
| Hub does not start or loses data | Restore the volume; nothing outside Hub depends on it |
| Hub fails the trial | Revert PRs D and B, then A; the rudi pod stays for the fallback with a schedule |

## Risks

- **Hub can start agents as rudi, whose token can approve and merge in all your repositories,** not only the scratch one.
  (GitHub has no narrower token for a collaborator on another user's repository.) Mitigation: the interface is on the home
  network only, registration is off, only GitHub's signed events come in, the version is pinned by digest, and the App is
  installed on the scratch repository only. What remains is the trust in Hub's own code. It cannot act as rosie, and the
  owner's paths of stage 2 narrow it later.
- **The orchestrator loses its thread in a long plan:** a full context, a usage limit or a restart. Mitigation: the state is in
  `tasks.md` and the PRs, not in the chat; R13 tests it. `platform-resume` continues the orchestrator after a limit but not its
  sub-agents, so the orchestrator has to start those again.
- **The heartbeat costs usage** even when nothing happens. Measured in the trial. If it is too much, the interval grows.
- **rosie sets the label that chooses the reviewer's provider.** A wrong label gives a review by the same provider, a missing
  one no review at all. Nothing is merged in the trial; in stage 3 the gate script checks the author's provider.
- **An agent is misled by a text on GitHub.** The triggers accept only named accounts, but an agent can read other comments.
  Mitigation: the instructions say to use only text of the three accounts; R8 includes such a comment.
- **Hub changes quickly** (four releases since September). It is pinned; updates wait until the trial ends.

## Outline of the later stages

| Stage | Main work | To settle in its plan |
|---|---|---|
| 2. Paths | `CODEOWNERS` with owner-only paths in each repository; the orchestrator's instructions as a skill, so that "carry out plan X" works in any repository | Whether the trial pod is renamed and gets more memory for more sub-agents |
| 3. Merging switched off | The gate script, run by rudi before it approves and tested against planted mistakes; triggers for real repositories; rudi reports "would approve" | Where the gate runs and where the switch is; where trigger files live; PostgreSQL or not |
| 4. Merging | The setting per repository; the orchestrator merges, watches the result and reverts; reports | What counts as healthy for each kind of app |
| 5. Renovate without Hermes | rudi reviews, merges and checks Renovate PRs by Hermes' policy; its jobs are paused the same day; later Hermes is removed | How rudi groups several Renovate PRs |

**After stage 2, beside the others: interactive work moves to Paseo.** You want to leave dev-workspace for this at some point
(2026-12-18). Stage 1 already gives a taste: the orchestrator's chat is interactive work in Paseo. It gets a plan of its own,
since the trial pod lacks what sessions in dev-workspace rely on:

- read access to Kubernetes, Talos, Argo CD, Prometheus and Loki;
- the repositories, dotfiles, plugins and global instructions, which chezmoi sets up in dev-workspace;
- an editor view of the files, where Paseo's own is not enough;
- memory for interactive chats beside an orchestrator and its sub-agents.

**dev-workspace is then removed** (your decision of 2026-12-18): when Paseo is down, you use the local devcontainer on your
laptop, which has the same image. Before that, the plan has to replace what only dev-workspace does today: it is the jump
host for SSH to the agent pods, and its volumes may hold work that was never pushed.

To settle there: whether one pod serves both or interactive work gets its own.

R14 already tries two questions of stage 2 in the scratch repository, since it costs nothing there.

## Plan validation

A local pass by the author on 2026-12-18, not an independent review. It compared this plan with the owner's three flows, the
spec, `idea.md`'s decisions on Hub and pods, and home-ops and dotfiles as they are on `main`.

- **Covered:** flow 1 up to the merge (R1–R6, R13, R15, R16), flow 2 (R7), strangers (R8–R10), restarts (R11–R13). Flow 3 is
  stage 5. The merge and the check after it are stage 4.
- **Changed in the rework:** (1) The first version had Hub start rosie from issue labels. Nobody then held the plan as a whole
  or could be asked; now a chat does. (2) With that, Hub no longer needs rosie's pod: one new pod instead of two, three
  triggers instead of eight. (3) The merge moves from rudi to the orchestrator, after rudi's approval. GitHub enforces the
  approval either way, and the one who goes on with the plan knows when a merge fits. (4) PRs of the owner were missing.
- **Changed before:** `paseo hub login` leaves a login in the pod that could change triggers, so H05 logs out after the
  enrolment. The firewall rule and the public route are two PRs, so that the route is never open without the rule. Hub's
  first login uses an address under the private domain, not the owner's.
- **Not checked:** anything against a running Hub, and the orchestrator's behaviour over a whole plan. Whether Hub runs as a
  normal user with a read-only file system is found out in T03 and after H04.
