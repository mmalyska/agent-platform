# Governance and merge policy: plan

**Date:** 2026-12-18
**Status:** Proposed. **Merging the PR that adds it approves stage 1 and the decisions D1–D6.** Stages 2 to 5 are an outline;
each gets its own detailed plan, which the owner approves the same way.
**Spec:** [spec.md](spec.md), accepted 2026-12-18. Tasks: [tasks.md](tasks.md).

## Scope of stage 1

What the approval covers. Anything else goes back to the owner as a change of this plan.

```yaml
stage: 1
repositories:
  mmalyska/home-ops:
    - provision/terraform/cloudflare/firewall.tf     # owner's path
    - cluster/apps/ai/paseo-hub/**                   # new app
    - cluster/apps/ai/agent-workspaces/values.yaml   # two new pods
    - docs/src/k8s/**
    - .github/mkdocs/mkdocs.yml                      # the new page in the menu
  mmalyska/agent-platform:
    - docs/**                                        # state, results; idea.md only after the owner's yes
  mmalyska/agent-platform-scratch:                   # new, public, the owner creates it (H02)
    - "**"
secrets_new:                                         # the owner creates them in Bitwarden (H01)
  - PASEO_HUB_GITHUB_CLIENT_SECRET
  - PASEO_HUB_GITHUB_PRIVATE_KEY
  - PASEO_HUB_GITHUB_WEBHOOK_SECRET
  - PASEO_HUB_OWNER_PASSWORD
  - AGENT_ROSIE_PASEO_PASSWORD
  - AGENT_RUDI_PASEO_PASSWORD
secrets_reused:                                      # already allowed in the agent-workspaces namespace
  - HERMES_WORKER_GITHUB_TOKEN                       # agent-rosie
  - HERMES_WORKER_SIGNING_KEY
  - HERMES_MAIN_GITHUB_TOKEN                         # rudi-the-brain
  - HERMES_MAIN_SIGNING_KEY
  - AGENT_TRIAL_NTFY_TOKEN                           # publishes to one topic only
deploys: [paseo-hub (new), two new agent pods, two Cloudflare firewall rules]
restarts: none of the running workspaces; Hub and the two new pods during the tests
public: one path, POST /webhook on its own hostname, for GitHub's addresses only
merges_by_agents: none
checks: the tests R1-R12 in tasks.md
rollback: revoke hub.execute in both pods, remove the public route, then revert the home-ops PRs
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
next_action: after the merge, T01, T02 and T03 (agent) and H01, H02 (owner), in any order
```

Progress goes into `tasks.md`, not here, so that this file needs the owner once.

## Objective and non-goals

- **Objective of stage 1:** show whether a self-hosted Paseo Hub can carry the work between `agent-rosie` and
  `rudi-the-brain`: an issue becomes a PR by rosie, rudi reviews it, rosie fixes it, rudi approves, and no person takes part.
- **Ends when** R1–R12 have a recorded result and the owner decides on Hub: go on, or take the spec's fallback (Paseo
  schedules).
- **Non-goals:** merging by an agent (stage 4), the gate script (stage 3), moving dev-workspace off the owner's token (stage
  2), real repositories, Renovate, Slack, Discord and alerts.

## Architecture

```text
GitHub (scratch repository only)
  │ App mmalyska-paseo-hub: signed events
  ▼
Cloudflare: GitHub's hook addresses only ─> envoy-external: POST /webhook only ─┐
                                                                                ▼
owner, home network ─> envoy-internal ───────────────────────────────> Paseo Hub (namespace paseo-hub)
                                                                          ▲            ▲
                                                    outbound WebSocket    │            │
                                                              pod agent-rosie    pod agent-rudi
                                                              Claude and Codex   Claude and Codex
                                                              token of rosie     token of rudi
```

**The round, and what starts each step:**

| Trigger files | Event | Only from | Starts | Does |
|---|---|---|---|---|
| `rosie-implement-*` | Label `run:<provider>-<grade>` on an issue | `mmalyska` | rosie, new worktree | Makes the change, opens a PR, labels it `by:claude` or `by:codex` |
| `rudi-review-*` | That label is added, or new commits on a PR with it | `agent-rosie` | rudi, PR checked out, new session each time | Reviews. Approves, or comments `CHANGES REQUESTED (<grade>)` with findings |
| `rosie-fix-*` | PR comment containing that text | `rudi-the-brain` | rosie | Fixes and pushes, which starts the review again |

After three rounds rudi writes `OWNER NEEDED` instead, which starts nothing, and sends a push.

**Models.** Hub fixes provider and model in the trigger, so each combination in use has a file of its own, chosen by the
label. Eight files for the trial, with the models of the spec's table:

| Files | Runs on |
|---|---|
| `rosie-implement-claude-standard`, `-claude-strong`, `-codex-standard` | As named |
| `rudi-review-by-claude` | Codex, strong |
| `rudi-review-by-codex` | Claude, strong |
| `rosie-fix-claude-standard`, `-claude-strong`, `-codex-strong` | As named. The second round of findings always asks for strong; changes by Codex get strong at once, to save a file |

**How it answers the spec's open question on two daemons:** a trigger names exactly one daemon (read in the schema of Hub),
so each agent gets its own files.

**Facts the design rests on,** read in Hub 0.12.0's changelog and docs and in its source at `30fbca0` (2026-12-18, newer
than the release). None is tried yet:

- Hub 0.12.0 needs daemons of 0.17.5 or newer; the image has 0.21.5.
- Every GitHub trigger must list its allowed authors. Without a webhook secret Hub rejects all GitHub events.
- A daemon connects outwards to Hub. Hub may start agents there only after `hub.execute` is granted in the pod.
- If a daemon is offline, Hub keeps the run until its `max_runtime` ends.
- Without `DATABASE_URL` Hub keeps its data in an embedded database in one directory, for one process at a time.
- Hub can give agents a token of the GitHub App (`run.github`), and its `reply` tool writes as the App. **We use neither:**
  changes and approvals must come from rosie's and rudi's own accounts, or GitHub cannot tell them apart.

## Decisions for the owner

Merging this plan accepts the recommended option of each. To change one, comment on the PR.

- **D1. Which pods take part?** Recommended: **two new pods, `mmalyska-agent-rosie` and `mmalyska-agent-rudi`.** Stage 2
  needs them anyway, and they keep your decision of 2026-12-16: one pod per credential set, and Hub only on daemons meant
  for it. The trial pod stays yours for interactive work. Cost: 6 GiB more memory requested (3 GiB each, enough for one
  agent at a time; the nodes mc1 and mc2 have about 8 GiB unrequested each) and a login in each pod. Alternative: use the
  trial pod as rosie, which lets Hub reach your own sessions there.
- **D2. Where does Hub keep its data?** Recommended: **the embedded database on a volume, with the usual backup.** It needs
  nothing else. PostgreSQL is decided at the end of stage 1, if Hub stays.
- **D3. The webhook gets its own hostname,** apart from the one of Hub's interface. The interface then never has a public
  name, as with Argo CD. The alternative, one name for both, needs different DNS answers inside and outside.
- **D4. The scratch repository is public:** `mmalyska/agent-platform-scratch`. GitHub Free has no rulesets or required
  code owners on private repositories, and the trial needs both. It also lets strangers in, which is what R6 tests.
- **D5. The model follows the work, not the account** (your answer of 2026-12-18; table in the [spec](spec.md), "Models").
  Both pods log in to Claude Code and Codex. Most rounds use the default pair: rosie on Claude, standard; rudi on Codex,
  strong. One round swaps the providers (R11), and one gives rosie a hard task on a strong model (R12). The trial records
  rounds and usage, to see whether the standard model saves anything once its extra rounds are counted.
- **D6. Triggers are deployed by you only.** The files live in the scratch repository under your `CODEOWNERS` path, and you
  paste them into Hub's dashboard (eight for the trial). Whoever can deploy a trigger decides what runs in both pods, so no pod and no agent
  session keeps a login to Hub. Cost: a few minutes per change of a trigger.

## Work split

| Where | What | Who | Delivery |
|---|---|---|---|
| home-ops, Cloudflare firewall | PR A: the hook host admits GitHub only | T01 | Owner merges; Terraform applies it |
| home-ops, `paseo-hub` | PR B: Hub on the home network, not public | T02 | Owner merges |
| home-ops, `agent-workspaces` | PR C: the two pods | T03 | Owner merges |
| home-ops, `paseo-hub` | PR D: the public webhook route; first-login variables removed | T05 | Owner merges, after H04 |
| Bitwarden, GitHub App, scratch repository | Values, settings, creation | H01, H02 | |
| Scratch repository | Content, `CODEOWNERS`, trigger files | T04 | Owner merges one PR |
| Pods, Hub's dashboard | Logins, enrolment, triggers, restarts | H04–H07 | No `exec` from dev-workspace |
| agent-platform | Results | T09 | Owner merges one PR |

**Your time comes in four sittings:**

1. H01 and H02, any time after approving this plan.
2. H03 and H04: merge A, B and C, then log in to Hub and the pods.
3. H05 and H06: merge D, then load the triggers.
4. H07 and H08: two restarts, then the decision.

## Order

```text
T01 ──────────────┐
H01 ─> T02 ───────┼─> H03 ─> H04 ─> T05 ─> H05 ─> T06 ─> H06 ─> T07 ─> H07 ─> T08 ─> T09 ─> H08
   └─> T03 ───────┘                                        │
H02 ─> T04 ────────────────────────────────────────────────┘
```

T01–T04 are independent of each other. T02 and T03 can be written before H01 but need the Bitwarden IDs to be opened as
PRs. PR D may not be merged before A is applied: the route would be open to everyone for that time.

## Quality gates

| Gate | Method | Result |
|---|---|---|
| home-ops manifests | `task lint:manifests -- paseo-hub`, `-- agent-workspaces`, and its CI | NOT RUN |
| No running workspace restarts | Rendered diff of PR C: only new objects | NOT RUN |
| Firewall | HCP plan of PR A: one ruleset changed, Argo CD's rules unchanged | NOT RUN |
| Public edge | R7 and R8 | NOT RUN |
| Trial | R1–R12 in [tasks.md](tasks.md) | NOT RUN |
| No secret, private hostname or Bitwarden ID in public repositories | Review of each diff, gitleaks (home-ops marks its IDs as it does today) | NOT RUN |

## Authorization and runtime impact

- **With the approval,** agents open the PRs of this plan without asking, and in the scratch repository create issues, labels
  and branches for the tests.
- **Still the owner's:** every merge, everything in Bitwarden, the GitHub App, logins, `hub.execute`, triggers, restarts.
- **Actors:** solo, no subagents.
- **Limits of dev-workspace:** no Paseo and no Hub is run here (memory). Hub is seen working for the first time after H03.
- **Quota:** each round costs Claude and Codex usage on your subscriptions. Run limits are 30 minutes each.

## Rollback

| What goes wrong | Way back |
|---|---|
| An agent does something unexpected | Turn the triggers off in Hub, or `paseo hub permissions revoke hub.execute` in the pod. **Try this once in H07** |
| The public route looks wrong | Uncheck "Active" for the App's webhook, then revert PR D |
| Hub does not start or loses data | Restore the volume; nothing outside Hub depends on it |
| Hub fails the trial | Revert PRs D and B, keep A until the hostname is gone; the pods stay for the fallback with schedules |

## Risks

- **Hub can reach both agents, and so both accounts.** Whoever controls Hub can let rosie write and rudi approve, and rudi's
  token is valid in all your repositories, not only the scratch one. (GitHub has no narrower token for a collaborator on
  another user's repository.) Mitigation: the interface is on the home network only, registration is off, only GitHub's
  signed events come in, the version is pinned by digest, and the App is installed on the scratch repository only. What
  remains is the trust in Hub's own code. The owner's paths of stage 2 narrow it later.
- **rosie or rudi is misled by a text on GitHub.** The triggers accept only the three accounts, but an agent can read
  other comments. Mitigation: the prompts say to use only text of the three accounts; R6 includes such a comment.
- **Agents talk in a circle.** Mitigation: three rounds, run limits, and only a marked comment starts rosie.
- **rosie sets the label that chooses the reviewer's provider.** A wrong label gives a review by the same provider, a missing
  one no review at all. Nothing is merged in the trial; in stage 3 the gate script checks the author's provider.
- **The daemon's own features interfere,** for example `platform-resume` continuing a run that Hub has ended. Looked for in
  T07.
- **Hub changes quickly** (four releases since September). It is pinned; updates wait until the trial ends.

## Outline of the later stages

| Stage | Main work | To settle in its plan |
|---|---|---|
| 2. Accounts and paths | `CODEOWNERS` with owner-only paths in each repository; rosie's token for dev-workspace (restarts it); the owner's token leaves every pod | How you approve from your own account without its token in a pod; whether the trial pod stays |
| 3. Merging switched off | The gate script, tested against planted mistakes; rudi's report "would merge"; triggers for real repositories | Where the gate runs and where the switch is; where trigger files live; PostgreSQL or not |
| 4. Merging | The setting per repository; the watch after a merge; the revert; reports | What counts as healthy for each kind of app |
| 5. Renovate without Hermes | Hermes' policy moves over; its jobs are paused the same day; later Hermes is removed | How rudi groups several Renovate PRs |

R10 already tries two questions of stage 2 in the scratch repository, since it costs nothing there.

## Plan validation

A local pass by the author on 2026-12-18, not an independent review. It compared this plan with the spec's stage 1, must-haves
and open questions, with `idea.md`'s decisions on Hub and pods, and with home-ops as it is on `main`.

- **Covered:** every end condition of stage 1 has a test: the round without a person (R1–R4), strangers (R6–R8), restarts of
  Hub and pod (R5, R9).
- **Changed in this pass:** (1) The first draft used the trial pod as rosie. That conflicts with the decision that Hub gets
  only daemons meant for it, so D1 has two new pods. (2) `paseo hub login` leaves a login in the pod that could change
  triggers; H04 now logs out after the enrolment. (3) The firewall rule and the public route were one PR; they are two, so
  the route is never open without the rule. (4) The owner's email would have stood in a public repository as Hub's first
  login; an address under the private domain is used instead.
- **Changed on 2026-12-18 after the owner's question on D5:** models by grade, both logins in each pod, R11 and R12, and eight
  trigger files instead of three. Principle 1 of `idea.md` and the spec changed with it, in the same PR.
- **Not checked:** anything against a running Hub. Whether Hub runs as a normal user with a read-only file system is
  found out in T02 and after H03.
