# Paseo plugin for auto resume and continuity: spec

**Date:** 2026-12-17
**Status:** Accepted by the owner on 2026-12-17, with the proposals below. The verification pass is recorded at the
end. Next: the plan.
**Profile:** deep (a new automation that acts as the owner and spans this repository, the image and home-ops).
**Topology:** solo.

Read with [idea.md](../../idea.md) (Decisions, row of 2026-12-16 on this plugin), [audit-paseo-plugins.md](../../research/audit-paseo-plugins.md)
(the two reference plugins), Q5 in [q3-q5-q8-fallback-resume-push.md](../../research/q3-q5-q8-fallback-resume-push.md) (resume costs, state files) and Q1 in
[q1-q2-q4-usage-codex-platforms.md](../../research/q1-q2-q4-usage-codex-platforms.md) (usage limits). Facts about Paseo come from its source and `public-docs/` at commit
`b3872ba` (2026-12-17), read in a shallow clone. Evidence levels: **read** (seen in source or docs), **inferred**.

## Problem

An agent in Paseo that hits a subscription usage limit stops, and nothing continues it after the reset unless the owner
notices and types. Resuming the old conversation after the prompt-cache hour rereads the whole transcript at full price,
so the cheap way on is a fresh agent that starts from the work's state file. Today the owner does both steps by hand. That
is the babysitting principle 4 wants removed, and long work stalls overnight.

**Most resumes will start a fresh agent (inferred).** A limit stop usually comes hours before the five-hour or weekly
reset. The cache hour has then passed, so continuing the old session happens only when the limit hits near the end of a
window. The state file, kept current by the agent while it works, carries the continuity.

## Users

**Primary:** the owner, working with Claude Code and Codex agents in a Paseo daemon (one per credential set and
configuration), mostly from the phone.
**Not for:** other users (the platform is single-user for now), and API-billed runs (the OpenRouter fallback): a
limit there is a budget stop, not a window that renews.

## Success criteria

- [ ] An interactive agent stopped by a usage limit continues without the owner's input within 10 minutes after the
      window has renewed (the renewal as Paseo's usage data reports it).
- [ ] When the stop is less than the cache window old at that time, the same agent continues (one follow-up message).
      Otherwise a fresh agent starts in the same workspace with the same provider, model, mode and thinking option,
      and its first prompt names the state file, the old agent's last request and the git state.
- [ ] The plugin never resumes when any gate in "Gates" holds, and says why in an ntfy push.
- [ ] Each step the plugin takes for an agent (limit seen, resume planned, resumed, fresh agent started, cancelled,
      usage check failing) reaches the owner as one ntfy push with the agent's title and a link-free reason.
- [ ] A scheduled run cut by a limit is not resumed; the owner gets one push naming the schedule.
- [ ] Jobs survive a daemon or pod restart and are never delivered twice.
- [ ] The plugin's unit tests cover detection, gates, the decision between continue and fresh, and restart recovery,
      and pass in CI.
- [ ] A trial in the trial pod (owner's steps) shows one real limit stop handled end to end, and the plugin's log and
      pushes match what happened.

## Scope

### Must have (v1)

1. **Detect limit stops.** On `agent.turn.after`, read the agent's latest turn from the timeline and decide whether a
   subscription usage limit stopped it. The decision uses the failure code, error and notice items, and the closing
   assistant text when it is short. Usage Auto Resume's `server/limit.ts` (MIT) is the starting point: its patterns,
   its rule that context-overflow and billing stops are not limits, and its reset-time parsing.
2. **Record a job.** For each stop that passes the coverage rules, record the agent ID, workspace ID, cwd, provider,
   model, mode, thinking option, the time the stopped turn ended, the reset time stated in the notice (if any) and the
   attempt count. Store jobs in the plugin's data directory, readable only by the daemon user, and survive restarts.
3. **Learn that the window renewed from Paseo's usage data** (owner's decision 2026-12-17). When a job is due (the
   stated reset plus a grace period, or a backoff interval when none was stated), ask the daemon for usage
   (`listUsage`) for the agent's provider. Resume only when the window that stopped the agent is reported below its
   limit. Ask at due times only, never after every turn: each fetch spends the login's own rate limit on Paseo's side
   (read, comment in `providers/claude/agent.ts`).
4. **Gates.** Before acting, re-check the gates (next section). A gate that holds cancels the job.
5. **Choose continue or fresh.** If the stopped turn ended less than the cache window ago, send the continue prompt to
   the same agent. Otherwise start a fresh agent in the same workspace with the same provider, model, mode and thinking
   option, and the fresh-start prompt (item 7). The cache window is a setting; default 55 minutes, under the one-hour
   cache of Claude on a subscription. The same rule applies to Codex, for which no cache data exists (Q5).
6. **The state file lives on the work branch** (owner's decision 2026-12-17, option A). It is committed on the
   agent's own work branch, the one its PR comes from, and pushed with it, as `docs/handoff.md` is today. Each
   repository's `AGENTS.md` says where a branch's state file lives (home-ops `.plans/<slug>/`, this repository
   `docs/handoff.md`). There is no pointer and nothing machine-local: the same branch can be continued from a new pod
   or the owner's laptop. The plugin neither looks for the file nor reads it; it passes the repository, branch and
   worktree, and the fresh agent finds the state file through the repository's instructions. The state file shows in
   the PR diff, as the handoff rule already asks ("handoff in every PR with work left").
7. **Fresh-start prompt.** Built by the plugin without a model from: the repository and branch,
   the old agent's last user request (truncated), the git state of the worktree (branch, short status, last few
   commits, read with `git` run without a shell), the old agent's ID and title, and the instruction to read the repository's
   instructions first and then the branch's state file they name (or to say so when there is none). No transcript excerpts.
8. **The agent keeps its state file current** (owner's decision 2026-12-17). A skill and a short global instruction
   tell agents to update the state file at each milestone, commit it and push the branch, because nothing can be
   written at the stop itself (the quota is gone), and only a pushed file survives the loss of the pod's volume. This part ships with the agent configuration, not with the plugin.
9. **Coverage** (owner's decision 2026-12-17). By default: top-level agents (no parent, not background, no
   `paseo.schedule-id` label) on the Claude and Codex providers with a subscription login. Off by default: scheduled
   runs, background helpers, subagents. Each class is a switch in the plugin's config file. One agent can be switched
   on or off through its Paseo metadata (key prefixed with the plugin ID).
10. **Scheduled runs: report only.** Paseo archives a schedule run's workspace and worktree when the run ends, also when
    it ends on a limit (read, `schedule/service.ts`, the `finally` block, "Archive on finish" on by default). The plugin
    pushes one note naming the schedule; the next cron run is the retry.
11. **Pushes through ntfy** for each step in the success criteria, to the topic the CLIs' hooks use, with the same
    credentials source as `scripts/agent-ntfy`.
12. **Config file** in git and the image: class switches, cache window, grace period, backoff, caps, prompt templates,
    ntfy topic. Read at plugin start. Settings drift detection (decision 2026-12-16) covers it.
13. **Source in this repository** (`plugins/<name>/`), scaffolded with `paseo plugin init --server-only`, with unit
    tests run in CI, and installed from a root-owned directory in the image (decision 2026-12-16).
14. **Archive the superseded agent** (owner's decision 2026-12-17). After a fresh start, once the fresh agent's first
    turn has started, the plugin archives the old agent (`agent.archive()`, a soft delete: it stays listed with
    `paseo ls -a`, and the CLI's transcript stays on disk). Both agents name each other in their metadata. If the fresh
    agent fails to start, the old agent stays open and the owner gets a push. Archiving cascades to the old agent's
    children (read, `public-docs/sdk/agents.md`); the fresh agent re-creates what it needs.

### Gates

A job is cancelled, with a push naming the reason, when at delivery time:

- the owner (or anyone) wrote to the agent after the stop;
- a permission prompt is pending on the agent;
- the agent is archived, or its workspace is gone;
- the provider, model or login changed since the stop;
- the agent runs on an API-billed route (OpenRouter fallback);
- the agent's class or its metadata switch is off;
- the cap is reached: attempts per stop (default 3, counting each new limit stop right after a resume) or resumes per
  agent per day (default 4).

A job waits, and is not cancelled, while the usage data says the window has not renewed or the usage check fails. After
a set number of failed checks (default 3 in a row) the plugin pushes once that usage checks are failing and keeps
retrying with backoff. It never resumes without a positive check.

### Out of scope

- Resuming scheduled runs: their worktree is gone, and the next run retries (owner's decision 2026-12-17).
- A settings screen in the Paseo app: a client part means more code. Later, if the config file proves awkward.
- Failover to another provider or to the API fallback: the decisions keep OpenRouter out of subscription pods and use
  the same provider for continuity.
- Writing the state file from the plugin, or a summary agent: the agent keeps it current (owner's decision).
- Starting new work when the quota is low (principle 10, quota-aware queuing): a separate piece of the platform.
- Retrying overload or server errors (5xx): different failure, different cadence.
- **Next version: continuity beyond usage limits** (owner's decision 2026-12-17: later, not v1). Each reuses the
  state file and fresh-start path: (a) a checkpoint before the cache hour, one cheap message to an agent idle about
  50 minutes with work since its last checkpoint, asking it to update and push its state file (not possible while a
  permission prompt is pending); (b) a push when an agent's cache hour has passed, with one action to start fresh
  instead of paying the full reread (Paseo has no hook on an incoming message, so the plugin cannot redirect the
  owner's own message); (c) a handover at about 80% context use (`lastUsage`), a checkpoint and then a fresh agent
  instead of the CLI's compaction.
- **Next version: an image of its own for the agent platform** (owner's decision 2026-12-18). Paseo, the plugin,
  `agent-ntfy` and the system-wide hooks move out of `dev-workstation` into an agent image built on it, so that plain
  workspaces (dev-workspace, Hermes) neither carry them nor restart for them. See D1 in [plan.md](plan.md).

## Decisions

### Accepted by the owner

- 2026-12-16: our own plugin, auto resume and continuity, continue within the cache hour, else a fresh agent with the
  same provider, model and mode from the work's state file; written by us; installed from a directory in the image
  (`idea.md`).
- 2026-12-17: the renewal is checked with Paseo's usage data. Paseo's built-in usage sources call the undocumented
  endpoints `api.anthropic.com/api/oauth/usage` and `chatgpt.com/backend-api/wham/usage` (read,
  `plugins/claude-usage-source/server/usage.ts:859`, `plugins/codex-usage-source/server/usage.ts:357`), so Paseo
  depends on them already. This replaces Q1's advice to avoid that endpoint, for this use only.
- 2026-12-17: the agent keeps its state file current while it works; the plugin never writes it.
- 2026-12-17: the state file is committed and pushed on the agent's work branch, at the place the repository's
  `AGENTS.md` names (option A). No pointer.
- 2026-12-17: after a fresh start the plugin archives the old agent, once the fresh agent's first turn has started
  (Must have 14).
- 2026-12-17: v1 handles usage limits only; the other continuity triggers are the next version (Out of scope).
- 2026-12-17: coverage as in Must have 9 and 10, switchable in a config file and per agent; a settings screen later if
  wanted.

### Accepted with the spec (2026-12-17; proposed by the author)

- **Plugin ID and name:** `platform-resume`.
- **`required: true`** in the daemon config, so a daemon without the plugin refuses to start rather than silently not
  resuming.
- **Defaults:** cache window 55 min, grace 2 min after the stated reset, backoff 15 min (doubling to 2 h) when no reset
  time is known, caps 3 per stop and 4 per agent per day.
- **Pushes** go from the plugin straight to ntfy over HTTP (the plugin is server code, not a CLI hook). This adds a
  sender besides the CLIs' hooks; the decision "pushes stay with the CLIs' hooks" was about Paseo's own Expo pushes.

## Alternatives considered

- Install Usage Auto Resume: resumes into the old conversation after the cache hour, opt-out coverage, 24 continues
  per agent (audit). Rejected by the owner on 2026-12-16; its detection code is reused.
- Install Continuity Plus: automatic failover to other providers, transcript excerpts on by default (audit). Rejected
  on 2026-12-16; its handoff idea is reused, from the repository's state file instead.
- Reset time from the notice, then just try (Claude), with the documented Codex check: no undocumented endpoint in our
  code. Rejected on 2026-12-17: Paseo calls those endpoints anyway, and a precise check avoids wasted attempts.
- Old agent writes its handoff at the reset: best quality, but it rereads the whole transcript at full price, the cost
  the decision avoids. Rejected 2026-12-17.
- Plugin writes a fallback state stub: more code, the stub would live outside the repository. Rejected 2026-12-17; the
  fresh-start prompt carries the last request and git state instead.
- A pointer file naming the state file: machine-local, so lost with the pod's volume and absent on the laptop; a
  committed pointer adds a file to every PR. Rejected 2026-12-17.
- State in the PR description (B: out of the diff, but needs an early draft PR and ties continuity to GitHub) or on a
  sidecar branch `state/<branch>` (C: an extra branch to delete after each merge). Rejected 2026-12-17 for option A.
- A fixed state path in every worktree (a new convention beside the existing ones) or a state file outside the
  repository (lost with the volume, against the files-in-git decision). Rejected 2026-12-17.
- Resuming scheduled runs: needs "Archive on finish" off and the plugin to archive runs itself. Rejected 2026-12-17.

## Risks

- **Undocumented usage endpoints change or refuse.** Impact: no resumes. Fail-safe by design (no resume without a
  positive check), a push after repeated failures, and the owner resumes by hand. Paseo's own Usage view breaks at the
  same time, so an upstream fix is likely.
- **Egress.** The Paseo pod must reach `api.anthropic.com` (already needed by Claude Code) and `chatgpt.com` (already
  needed by Codex). Detection: the usage-check-failing push. Note it in the Cilium egress plan for AI workspaces.
- **False limit detection** (an agent quotes a limit message). Impact: a needless wait and a resume message. Mitigation:
  short-notice rule, failure codes first, gate "the owner wrote after the stop", per-agent cap.
- **Missed detection** (new wording from a CLI). Impact: no resume; the owner sees the stop as today. Detection: the
  trial and the CLIs' own stop pushes. Patterns are tested against fixtures and updated by PR.
- **A resume spends the new window before the owner's interactive work.** Impact: less quota for the owner. Mitigation:
  daily cap per agent, interactive agents only by default; quota-aware limits come with principle 10.
- **Stale, missing or unpushed state file.** Impact: a fresh agent redoes or misses work; an unpushed file is lost
  with the pod's volume. Mitigation: the skill and instruction (commit and push at each milestone), git state and last
  request in the prompt; the push tells the owner a fresh agent started.
- **The plugin acts as the owner** (one daemon is one trust domain). Impact: a bug can send prompts or start agents.
  Mitigation: small code, reviewed by PR, no network host besides ntfy, no shell, caps, tests; the old agent is
  only archived (a soft delete) and only after its replacement runs.
- **Paseo API changes on upgrade** (hooks, timeline, usage result shape). Impact: the plugin fails to load or misreads.
  Mitigation: Paseo is pinned in the image and raised on purpose; `requirements.paseo` in the manifest; the unit
  tests run against the pinned SDK types; with `required: true`, a load failure stops the daemon visibly.
- **Duplicate delivery** after a crash. Mitigation: claim a job durably before sending (Usage Auto Resume's pattern).

## Open questions

- [ ] Still unclear: whether `listUsage` returns the window of the login a given agent runs on when the pod has one
      login per provider (inferred yes: one credential set per pod). If yes, use it as is. If not, the plan adds the
      session-scoped usage query.
- [ ] Still unclear: whether a stopped Claude or Codex turn reaches `agent.turn.after` as `failed` or as `completed`
      with a notice. Either way detection reads the timeline; the fixtures for the tests need real samples, from the
      trial pod logs or the reference plugin's fixtures.

## Verification pass (local, by the author; not an independent review)

Checked the file against the gate of the spec procedure on 2026-12-17:

- Problem, users and observable success criteria: present.
- Requirements say what must happen; implementation (file layout, function names, timer) is left to the plan. Item 13
  names the source location and install path because they are decisions, not design choices.
- Failure and rejection paths: gates cancel with a push; failed usage checks wait and push; missed and false detection
  and stale state are in Risks; scheduled runs report only.
- Each rejected alternative says why and when.
- Each risk has an impact and a mitigation or detection.
- Accepted decisions are separate from proposals.
- Each open question says what happens for each outcome.
- Repository evidence: the endpoint and scheduler claims were read in Paseo `b3872ba`; the reference plugin claims come
  from [audit-paseo-plugins.md](../../research/audit-paseo-plugins.md). Correction made in this pass: the first draft let a failed
  usage check count as an attempt toward the cap. It now waits without counting, so an endpoint outage cannot use up
  the cap.
