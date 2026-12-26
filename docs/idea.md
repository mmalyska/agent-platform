# Agent platform: idea statement

Status: agreed with the owner on 2026-12-15; principles confirmed by the owner on 2026-12-15, principle 4 changed on 2026-12-18. Working title. This document fixes the goal before
research, specs and plans. Specs and plans come later and may be several; each must trace back to this document, and a
change of direction is made here first.

## Problem

- **dev-workspace** works well for working together with an agent, but sessions get cut off, long sessions are fragile,
  and everything runs in one container.
- **Hermes** runs cron jobs and the Renovate pipeline well, but could not finish spec-driven feature work that
  succeeded interactively in dev-workspace (see "Evidence").
- **Long work is costly and lossy.** Resuming a chat after the prompt-cache window (about 60 minutes) re-reads the whole
  context, which on a subscription comes out of the usage limits. Very long sessions hit compaction and lose context
  that is needed later.
- **There is no single view** of what is running, what is blocked and what waits for the owner.

## Goal

One platform in the owner's Kubernetes cluster where Claude Code and Codex work on the repositories under `mmalyska`
on GitHub, in five modes:

| Mode                    | Example                                                                                |
| ----------------------- | -------------------------------------------------------------------------------------- |
| Interactive             | Debugging an alert together; grooming an idea, a spec or a plan                        |
| Long-running, resumable | A spec or plan that spans days, or waits for results before it continues               |
| Scheduled               | Daily PR checks; later a morning brief from email and calendar                         |
| Reactive                | A new PR gets a review; an alert gets a pre-analysis before the owner sits down        |
| Dispatched              | An approved plan is executed, validated by a second agent, merged and checked; the owner hears of the result |

It is reachable from a laptop and a phone. The client does not matter (VS Code, a terminal, a web or mobile app,
Discord, Signal); what matters is one clear view of every chat and every running job, their progress, their blockers,
and the approvals waiting for the owner.

## Principles

1. **Same harness for interactive and background work.** Background agents run the real `claude` and `codex` CLIs, with
   the same base image, the same `AGENTS.md`, skills and plugins as interactive sessions. No separate agent framework
   calls the models directly. Hermes failed exactly where this did not hold. The model follows the work: a standard
   model carries out tasks that an approved plan describes exactly; planning, hard tasks and validation get a strong one.
2. **Memory lives in files, not chats.** Ideas, specs, plans, decisions and progress notes in a repository are the source
   of truth. A session can be thrown away: any agent on any day picks the work up from the files. This, not keeping
   chats alive, answers cache expiry and compaction.
3. **Free inside, fenced at the edge.** Inside its sandbox an agent works without prompts: it runs commands, installs
   tools, builds. Safety comes from outside the agent: resource limits, network policy, scoped tokens and identities,
   read-only cluster access by default, and changes that leave only as commits, branches and PRs.
4. **The owner governs, agents carry out.** (Changed 2026-12-18; before: "Approvals by risk, in one place".)
   - The owner approves specs, plans and the agents' rules.
   - Within an approved plan, agents change, open PRs, validate, merge and check the result without asking.
   - Work without an approved plan follows a written policy (for example app upgrades with green CI) or waits for the
     owner.
   - Outside git the cluster is read-only; a mutation there needs the owner's approval for that action.
   - Every approval sits in one inbox (and also in the session, if one is open) and shows what the agent wants to do,
     why, the diff or command, and its impact, so the decision is clear without digging.
5. **One identity per role.** Pushing and approving are separate accounts, and the forge enforces the split (code-owner
   approval of the latest push), not the agent's own settings.
6. **Agents never rewrite their own rules.** Skills and instructions come from git and change only through a PR.
7. **Compact coordination state.** Handoff between agents uses small files and links, never whole threads, and status is
   queryable without reading everything.
8. **Trusted input only, to start.** Reactive work responds only to events authored by the owner and by agents the owner
   controls (an author allowlist). Untrusted input (strangers' PRs, email) needs a separate, lower trust tier.
9. **A good neighbour in the cluster.** Agents run at lower priority than services, under quotas that are easy to tune,
   and are evicted first under pressure. Capacity grows when nodes (including GPU nodes) are added.
10. **Subscription first.** Each person signs in to the unmodified CLIs with their own subscription; the platform never
    holds or relays someone else's credentials. Work is queued by available quota, paused when a limit is hit and
    resumed after the reset. Interactive work has priority over automation. A small API budget is a fallback for
    operations that must always run.
11. **Little babysitting, little upkeep.** Prefer existing open-source pieces over custom code. The platform must save
    more of the owner's time than it costs to run. (Coder was removed on 2026-12-14 for costing more than it gave.)
12. **Ready for others, not built for them.** Nothing hard-codes a single user, but the first version serves the owner.

## Scenarios that define success

- **Alert.** An alert fires; a pre-analysis is waiting when the owner opens the laptop, and the owner and an agent debug
  and fix it together from there.
- **Idea to execution.** An idea is written down, groomed (upsides, downsides, improvements), turned into specs and
  plans that are groomed too, over as many days as needed, without lost context or expensive resumes. Then either
  executed together hands-on or dispatched.
- **Carry out a plan.** The owner tells an agent in a chat to carry out an approved plan. It orchestrates: a sub-agent per
  task, blockers brought to the owner, every PR reviewed by the other account for compliance, security and sense, then
  merged and its result checked, until the plan is done. The owner can look in or speak to it at any time, but is asked
  only when the plan has to change or something broke.
- **Own change.** The owner opens a PR and gets a review automatically. The merge stays with the owner alone.
- **Renovate.** Its PRs are reviewed, merged by the written policy or left to the owner, and checked after the merge.
- **Glance.** From a phone: what runs, what is blocked, what needs approval.
- **Quiet neighbour.** No other cluster service is starved, and the platform needs little maintenance.

## Target setup

What the platform looks like when the [governance and merge policy](plans/merge-policy/spec.md) is built and interactive work
has moved to Paseo (2026-12-18). Everything in the cluster is a pod on the existing nodes.

```text
 OWNER'S DEVICES (home network; VPN when away)
 ┌──────────────────────────┐   ┌──────────────────┐
 │ Laptop                   │   │ Phone            │
 │ Paseo, browser           │   │ Paseo, ntfy      │
 │ local devcontainer       │   └──┬────────────▲──┘
 │ (the owner's token)      │      │            │ pushes
 └──┬────────────────────┬──┘      │            │
    │ chats              │ Hub's   │ chats      │
    │                    │ web UI  │            │
 ═══╪════════════════════╪═════════╪════════════╪═══ CLUSTER
    ▼                    │         │            │
 ┌──────────────────┐ ◄──┼─────────┘      ┌─────┴─────┐
 │ rosie pod        │    │                │ ntfy      │
 │ Paseo daemon     ├────┼───────────────►│           │
 │ chats, plans     │    │                └─────▲─────┘
 │ + sub-agents     │    ▼                      │
 └──┬───────────────┘ ┌───────────┐   ┌─────────┴────────┐
    │                 │ Paseo Hub │◄──┤ rudi pod         │
    │                 │ triggers  ├──►│ Paseo daemon     │
    │                 └─────▲─────┘   │ reviews only     │
    │                       │         └─────────┬────────┘
 ═══╪═══════════════════════╪═══════════════════╪═══ INTERNET
    │ branches, PRs,        │ signed events     │ reviews,
    │ merges                │ via Cloudflare    │ approvals
    ▼                       │                   ▼
 ┌──────────────────────────┴───────────────────────────┐
 │ GitHub                                               │
 └──────────────────────────────────────────────────────┘
```

| Part | What it does | GitHub account | State on 2026-12-18 |
|---|---|---|---|
| Laptop devcontainer | The owner's own PRs; the fallback when Paseo is down | `mmalyska` | Exists |
| rosie pod | The orchestrator of a plan and its sub-agents; the owner's chats until dev-workspace has Paseo | `agent-rosie` | Exists as the trial pod |
| rudi pod | Reviews PRs; merges Renovate PRs | `rudi-the-brain` | Planned |
| Paseo Hub | Turns GitHub events into reviews by rudi | A GitHub App of its own | Planned |
| ntfy | Pushes to the phone | None | Exists |
| dev-workspace | The owner's interactive sessions: over SSH, and in a Paseo of its own ([plan](plans/interactive-paseo/plan.md)) | `agent-rosie` | Exists; its Paseo is planned (2026-12-21) |
| Hermes and its two workspaces | Renovate until rudi takes over | Both agent accounts | Removed at the end |

- **Interactive work:** the owner connects Paseo on the laptop or phone to the daemon in dev-workspace (planned; until then in the
  rosie pod). Chats go on when the laptop is closed. Agents there act as rosie. Chats and plans do not share a pod (2026-12-21).
- **From the internet,** only GitHub reaches Hub, on one webhook path. Hub's web UI and both daemons stay on the home network.
- **Hub and rudi are connected, Hub and rosie are not.** The rudi pod opens the connection, and Hub starts reviews through
  it. rosie and rudi work together only through PRs.
- **Claude and Codex** are called by the CLIs in both pods, with the owner's subscriptions.

## Scope

In the first version:

- Interactive, long-running, dispatched and reactive work on `mmalyska` repositories with Claude Code and Codex.
- One view and one approval inbox.
- Hermes keeps running the Renovate pipeline; the platform takes it over later (decision 2026-12-15).
- Our own Paseo plugin for auto resume and continuity, tailored to the platform (decision 2026-12-16).

Later, or not at all:

- Email and calendar briefs (nice to have).
- Other users.

Not part of the platform:

- A new agent. The platform runs Claude Code and Codex as they are.
- Cluster changes outside GitOps without the owner's approval.
- The manual fallback: the host computer with a full-access devcontainer always exists, outside the platform.

## Decisions

| Date       | Decision                                                                                                   |
| ---------- | ---------------------------------------------------------------------------------------------------------- |
| 2026-12-15 | One platform in the end. Hermes keeps the Renovate pipeline at first and is replaced later.                |
| 2026-12-15 | Scheduled and background Claude and Codex runs use the subscriptions, throttled when needed.               |
| 2026-12-15 | Reactive work starts with events by the owner and the owner's agents only.                                 |
| 2026-12-15 | Approvals live in one place; each shows its full context.                                                  |
| 2026-12-15 | The idea lives in its own repository (this one), because it spans several repositories and may go public. |
| 2026-12-15 | GitHub is the forge. No self-hosted Gitea or Forgejo: private repositories that need protection get GitHub Pro. |
| 2026-12-15 | The owner confirmed all 12 principles as written, including 1, 5, 6, 7, 8 and 10 drafted by the agent. |
| 2026-12-15 | Codex runs only with the owner's own ChatGPT login: one login state per serialized job stream, on private infrastructure, for work started only by trusted authors, and never on untrusted input. Public repositories such as home-ops are allowed under these conditions. The platform does not use the LiteLLM `chatgpt/` route for agent work. See [q1-q2-q4-usage-codex-platforms.md](research/q1-q2-q4-usage-codex-platforms.md). |
| 2026-12-15 | The pod is the agent's sandbox: agents run with their own sandbox and prompts off, non-root, in pods with user namespaces, guardrails, egress policy, low priority and quotas. Stronger runtimes (gVisor, Kata) come only after measurement. See [q6-q7-sandbox-approvals.md](research/q6-q7-sandbox-approvals.md). |
| 2026-12-15 | Approvals: merges follow the Hermes pattern (separate approver identity, written policy from `main`, rulesets); cluster mutations are structured requests run by a narrow executor or the owner, never by an agent's own credential; the inbox is a view over existing sources rather than a new app. |
| 2026-12-16 | The API fallback is OpenRouter, pay-as-you-go with a small top-up and no auto top-up, used by the unmodified CLIs only in fallback runs; its key never reaches interactive or subscription pods. (The owner has Claude Pro, which has no monthly API credits.) See [q3-q5-q8-fallback-resume-push.md](research/q3-q5-q8-fallback-resume-push.md). |
| 2026-12-16 | Multi-day work resumes from files: a session is resumed only within the prompt-cache hour, otherwise restarted from small state files kept with the work in its repository. Agent memory lives in git (or is off for background runs); Codex memories stay off. |
| 2026-12-16 | Claude and Codex are used interchangeably from one session client; Claude Code Remote Control (Claude only) is not that client. Both CLIs report through hooks to a self-hosted ntfy. Discord is not used for agent events; alerts move from Discord to ntfy later. |
| 2026-12-16 | Paseo stays the session client, after the cluster trial (home-ops PR #6746): both CLIs from the phone over the LAN, approvals, lock and restart covered. Pushes stay with the CLIs' hooks, not Paseo's own. Next: start the daemon with the pod; Paseo resumes running agents after a restart. See [evaluation.md](research/evaluation.md), "Cluster trial". |
| 2026-12-16 | Schedules run in Paseo (cron) and may share a daemon with interactive work, as long as each run starts in its own worktree. See [validation-paseo.md](research/validation-paseo.md). |
| 2026-12-16 | Agents are separated by Paseo pods: one pod per credential set and configuration. |
| 2026-12-16 | Outside the LAN, the phone and the laptop reach Paseo through a VPN; the Paseo route stays LAN only. |
| 2026-12-16 | Pushes and resumes may rely on Paseo (its daemon start, resume after restart and plugins), subject to the Paseo security research in [validation-paseo.md](research/validation-paseo.md). |
| 2026-12-16 | One Paseo daemon is one trust domain: every agent, terminal and plugin on it acts as its owner, so the pod is the boundary (adds to "one pod per credential set and configuration"). Agents keep Paseo's own tools (starting agents, answering their prompts, schedules) under principle 3. See [paseo-security.md](research/paseo-security.md). |
| 2026-12-16 | Drift in Paseo's and the CLIs' settings (plugin switch, agent tools, resume prompt, hooks, helper scripts) is detected at pod start and reported through ntfy as a diff against git or the image; nothing is overwritten. Restoring at start waits until real drift is seen. |
| 2026-12-16 | Paseo plugins are either audited third-party code pinned to a commit, or our own (written from scratch or forked, changed through PRs); installed from git or the image, never from a branch. |
| 2026-12-16 | Paseo Hub, if used, is self-hosted. `hub.execute` only on daemons meant for Hub runs; trigger files live in a repository only the owner merges to; GitHub triggers name their authors; push triggers only on repositories whose writers are all trusted; generic webhooks only from trusted senders in the cluster or LAN (for example Alertmanager) with a Bearer secret. Hub has a generic webhook trigger, so Discord stays out of agent events. |
| 2026-12-16 | Paseo's version is pinned in the image and raised on purpose after reading new advisories. |
| 2026-12-16 | The platform has its own Paseo plugin for auto resume and continuity, tailored to our use: it pauses an agent at a usage limit and, after the reset, continues the session if its last turn is within the cache hour, otherwise starts a fresh agent with the same provider, model and mode from the work's state file in its repository. It is written by us (Usage Auto Resume and Continuity Plus are references to learn from or fork, not installed), kept in git and installed from a directory in the image. See [audit-paseo-plugins.md](research/audit-paseo-plugins.md). |
| 2026-12-17 | For the resume plugin: the renewal of a usage window is checked with Paseo's own usage data (its built-in usage sources already call the undocumented usage endpoints, so this use replaces Q1's advice to avoid them); the agent keeps its state file current while it works and the plugin never writes it; the state file is committed and pushed on the agent's work branch, where the repository's `AGENTS.md` says (no pointer, nothing machine-local); after a fresh start the plugin archives the old agent; v1 handles usage limits only; it covers top-level interactive agents by default, while scheduled runs (archived when they end), background helpers and subagents are off, switchable in a config file and per agent. See [spec.md](plans/resume-plugin/spec.md). |
| 2026-12-17 | Agents may push **their own work branch** to keep its state file safe, without asking each time: never the default branch, never a force push, and no PR, merge or other delivery without the owner's word. A repository's own rules still win until they are changed (home-ops: task T21 of the resume plugin plan). See the `work-state` skill in claude-plugins. |
| 2026-12-18 | A Paseo pod gets its password from Bitwarden as the environment variable `PASEO_PASSWORD`, one password per pod and used nowhere else. The pod's agents can read it; that is accepted, because they already act as the owner of their daemon. |
| 2026-12-18 | With the next version of the resume plugin, the agent platform gets its own container image, built on `dev-workstation`. Until then its parts (Paseo, the plugin, `agent-ntfy`, system-wide hooks) ship in `dev-workstation`, where they do nothing unless a pod uses them. |
| 2026-12-18 | Agents may open PRs without asking for work in a plan the owner approved: its tasks, and the fixes they turn out to need. This replaces "no PR without the owner's word" of 2026-12-17 for such work. Merging and enabling auto-merge stay with the owner until the merge policy is decided ([spec](plans/merge-policy/spec.md), draft). |
| 2026-12-18 | **The owner governs, agents carry out** (principle 4). The owner (`mmalyska`) approves specs and plans; `agent-rosie` does the work and opens the PRs; `rudi-the-brain` validates and merges them, and merges Renovate PRs or leaves them for the owner. The owner keeps, for now and enforced by GitHub: specs, plans and decisions; the agents' rules, workflows and merge settings; in home-ops the nodes, core apps and access control; creating secrets and deleting data. More may go to the agents later. See the [spec](plans/merge-policy/spec.md). |
| 2026-12-18 | Paseo Hub is tested before the agents' merging is built. If it works, it starts `agent-rosie` and `rudi-the-brain` on GitHub events, and Hermes is removed once they have taken over its Renovate work, in one step and without a period side by side. |
| 2026-12-18 | **The model follows the work, not the account** (changes principle 1, which asked for the same model class everywhere). Both agent accounts can use Claude Code and Codex. Each task has a grade, standard or strong, approved with its plan; validation is always strong and runs on the provider that did not write the change. See "Models" in the [spec](plans/merge-policy/spec.md). |
| 2026-12-18 | **An orchestrator carries out a plan** (changes who merges and what Hub starts, in the two governance rows above). It is a Paseo chat as `agent-rosie`, with a sub-agent per task. Hub starts only `rudi-the-brain`, which reviews; after its approval the orchestrator merges and checks the result. rudi merges only Renovate PRs. PRs by the owner get a review, and only the owner merges them. |
| 2026-12-18 | Agents in dev-workspace work as `agent-rosie`. The owner's own GitHub token is used only in the local container on the laptop, so a PR by `mmalyska` is always the owner's own. |
| 2026-12-19 | **Reviews always run on Codex,** on a strong model, whoever wrote the change (replaces "the provider that did not write the change" in the row on models of 2026-12-18). Most work is done by Claude, so most changes are still checked by the other provider, and Hub needs no labels to choose one. |
| 2026-12-19 | **Paseo Hub stays.** It starts `rudi-the-brain` for every review. Its embedded database is enough for now. Before real repositories are connected, the gaps of the trial are closed ([results](research/hub-trial.md)). |
| 2026-12-18 | The owner's interactive sessions move from dev-workspace to Paseo at some point, after the paths stage of the merge policy and with a plan of its own. dev-workspace is then removed. The way in when Paseo is down is the local devcontainer on the owner's laptop, which uses the same image. |
| 2026-12-21 | **Interactive work moves to Paseo inside dev-workspace:** the pod and its volumes stay and get a Paseo container. This replaces the removal of dev-workspace in the row above. Whether SSH stays as a way to work is decided after two weeks of use. See the [plan](plans/interactive-paseo/plan.md). |

## Private repositories

GitHub Free gives unlimited private repositories, but without protected branches, rulesets, required reviews or
CODEOWNERS (GitHub Pro, Team or Enterprise only). Principles 4 and 5 rely on those, so an agent with write access to a
private repository on Free could push to the default branch or merge its own PR. A private repository that agents
write to therefore needs GitHub Pro (decision 2026-12-15). Actions on private repositories use the plan's included
minutes on GitHub-hosted runners; self-hosted runners in the cluster are free at the time of writing (a per-minute fee
was announced for March 2026 and postponed).

## Evidence gathered so far (2026-12-15)

- **Subscription terms, Claude.** The Claude Code legal page allows an end user to sign in to the unmodified Claude Code
  binary with their own subscription. It forbids third-party apps from offering Claude login, routing requests through
  subscription credentials on behalf of users, or collecting session tokens; products built on the Agent SDK should use
  API keys. "Advertised usage limits … assume ordinary, individual usage of Claude Code and the Agent SDK." Limits: a
  five-hour session limit and a weekly limit, shared between the Claude apps and Claude Code; `/status` shows the
  remainder. Sources: https://code.claude.com/docs/en/legal-and-compliance,
  https://support.claude.com/en/articles/11145838-using-claude-code-with-your-pro-or-max-plan
- **Subscription terms, Codex.** Usage is shared between ChatGPT and Codex and shown in Settings → Usage
  (https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-usage-limits). Not found: whether
  unattended `codex exec` on a subscription is allowed.
- **LiteLLM.** The cluster's LiteLLM serves the ChatGPT subscription through its `chatgpt/` provider (refresh token on a
  PVC). It gives other tools the Codex models, not the Codex agent harness.
- **Hermes post-mortem** (home-ops `.archive/.plans/hermes-coordination-rework/plan.md`, 2026-11-14 to 11-28): the cheap
  worker model received ever-larger design cards (1.4K to 12.4K characters; one card took 13 runs and 58 comments, with
  "execution capability limitation, not access failure" as the reason); `kanban_show` returned up to 103K characters, the
  orchestrator's session was compacted ten times in an afternoon and then acted on wrong state; Hermes' self-improvement
  only ever tightened its own rules. Also: non-interactive runs deny every consent class, and `AGENTS.md` is not loaded
  over SSH. After the 2026-11-29 rework, Loki shows 390 completed kanban cards and 0 blocks (to 2026-12-15), apparently
  Renovate cards; a feature run end to end under `run-plan` was not found.
- **Paseo** (https://github.com/getpaseo/paseo, Apache-2.0, about 28k stars, one maintainer): a daemon that drives the
  official CLIs, with mobile, web, desktop and CLI clients, worktrees, cross-agent handoff, a Docker image and a
  self-hostable end-to-end-encrypted relay. Gaps: no scheduler or webhooks, a single password and no user model, no
  Kubernetes guidance; session survival on disconnect and permission prompts on mobile are not documented. A candidate
  for the interactive and visibility layer.
- **Already in the cluster:** `dev-workspace`; `agent-workspaces` (one pod per agent identity, own GitHub token and
  signing key, read-only Kubernetes, deny-all ingress, guardrails); Hermes (Discord, kanban, cron, Renovate merge
  policy); LiteLLM; Honcho; an in-progress Cilium egress plan for the AI workspaces.

## Open questions, for research

Findings are in [q1-q2-q4-usage-codex-platforms.md](research/q1-q2-q4-usage-codex-platforms.md), [q6-q7-sandbox-approvals.md](research/q6-q7-sandbox-approvals.md),
[q3-q5-q8-fallback-resume-push.md](research/q3-q5-q8-fallback-resume-push.md) and, for the check of the idea against Paseo,
[validation-paseo.md](research/validation-paseo.md).

1. ~~Can usage limits be read by a program?~~ Answered 2026-12-15: yes. Codex reports both windows before a run
   (`codex app-server`, `account/rateLimits/read`); Claude Code reports them during a run (`rate_limit_event` in
   `stream-json` output, and the statusline JSON).
2. ~~Is unattended `codex exec` on a ChatGPT subscription allowed?~~ Answered 2026-12-15: documented for trusted
   private automation as the owner's own account, API keys recommended; see the decision above. The LiteLLM
   `chatgpt/` route is not used for agent work.
3. ~~Do the Max plan's monthly API credits cover `claude -p` and the Agent SDK with a Console API key?~~ Answered
   2026-12-16: yes on Max and Ultra, but the owner has Pro; the fallback is OpenRouter (decision above).
4. Evaluate Paseo with Hub, Sillage and OpenHands Agent Canvas hands-on against the scenarios. None covers all five
   modes; all lack Kubernetes priority and quotas, separate push and approve identities, a risk-based merge policy and
   cluster-mutation approvals, which the platform must supply itself (research 2026-12-15). Also check for each:
   whether it runs agents in a pod with their own sandbox off, whether it can use a `RuntimeClass`, priority and
   quotas, and whether it can show approvals from several sources.
5. ~~Session persistence and file-based memory patterns that make multi-day work cheap to resume?~~ Answered
   2026-12-16: a resume is cheap only within the cache hour (Claude on a subscription); after it, restart from files.
6. ~~Sandboxing on Kubernetes and Talos?~~ Answered 2026-12-15 ([q6-q7-sandbox-approvals.md](research/q6-q7-sandbox-approvals.md)):
   the pod is the sandbox. First version: runc with user namespaces, non-root, the `agent-workspaces` guardrails,
   Cilium egress, a low priority class and quotas. gVisor is a measured second step; Kata only for Docker inside.
   Agents stay off nv1.
7. ~~The approval and policy mechanism?~~ Answered 2026-12-15 (same document): merges follow the Hermes pattern
   (separate approver identity, written policy read from `main`, rulesets requiring code-owner approval of the latest
   push). Cluster mutations are structured requests run by a narrow executor or by the owner. The inbox is a view over
   GitHub reviews, mutation requests and session questions; ntfy for push.
8. ~~Notifications and the phone: how blockers and approvals reach the owner?~~ Answered 2026-12-16: one session
   client for both CLIs (Paseo, to be trialled), hooks of both CLIs to a self-hosted ntfy, GitHub for merges.
9. **Learnings at the end of a plan, and one backlog** (raised 2026-12-26, the owner is still deciding). Closing home-ops
   `.plans/alerts-ntfy`, the orchestrator turned what the run showed and no plan covered into backlog items (home-ops #6883:
   `merge-gate` refused archive PRs; Grafana rolls on every sync). The owner wants this to be part of the platform, not a
   habit of one chat. To decide:
   - **Where the backlog lives.** GitHub issues with a label `backlog` (the owner's leaning: one list across repositories,
     closed by `Closes #N`, no file change, so no plan scope needed; but anyone can open an issue in a public repository,
     so only issues by `mmalyska` or `agent-rosie` would count, the owner creates the label, and the knowledge extraction
     moves to before an issue is closed). Or a TODO file in each repository, as home-ops has (`.plans/TODO.md`).
   - **Who writes the items.** The orchestrator itself at its close-out, or only after the owner's yes.
   - **Who else does it.** Only the orchestrator (`agent-rules/orchestrator.md`), or interactive sessions too (the plan-finishing step
     in claude-plugins).
