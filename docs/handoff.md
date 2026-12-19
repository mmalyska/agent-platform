# Handoff: agent platform

Rewritten 2026-12-15 at the end of the second session and updated 2026-12-16 after the cluster trial, the
self-starting daemon, the validation of the idea against Paseo, the Paseo security research and the plugin audit
(session 5) and 2026-12-17 (session 6: the plugin spec, plan, build and trial, and the repository going public), for the next session (Claude Code or Codex). Read
[idea.md](idea.md) first: it is the source of truth for goal, principles and decisions. This file says where the work
stands, what waits for the owner, and how to continue. Replace it when the next phase has its own documents. [README.md](README.md) indexes
the documents: `idea.md` and this file are the main documents, `research/` holds the finished research, `plans/<slug>/`
one folder per piece of work.

## Where we are

Phase: **stage 1 of the merge policy is under way** ([handoff](plans/merge-policy/handoff.md)): the PRs of T01 and T02 are open and wait for the owner (session 8, 2026-12-18). Our own Paseo plugin for auto resume and continuity
(`plugins/platform-resume/`) is complete in v1 ([plans/resume-plugin/](plans/resume-plugin/)) and runs in the trial pod from
the image. The [spec of the governance and merge policy](plans/merge-policy/spec.md) is accepted: the
owner approves specs and plans; an orchestrator as `agent-rosie` carries them out and merges what `rudi-the-brain` approved.
Its first stage is a trial of the orchestrator and of Paseo Hub. The repository is
**public** (MIT). The idea is settled (all 12 principles confirmed by the
owner on 2026-12-15); Paseo is the chosen session client.

| Document | Content | State |
|---|---|---|
| [idea.md](idea.md) | Goal, principles, scope, decisions, open questions | On `main` |
| [q1-q2-q4-usage-codex-platforms.md](research/q1-q2-q4-usage-codex-platforms.md) | Q1 usage limits readable by programs (both CLIs, tested); Q2 Codex on a ChatGPT login (allowed for trusted private automation started by trusted authors, public repos included); Q4 platform survey | On `main` (PR #3) |
| [q6-q7-sandbox-approvals.md](research/q6-q7-sandbox-approvals.md) | Q6 the pod is the sandbox; Q7 merges follow the Hermes ruleset pattern, mutations as structured requests, inbox as a view over existing sources | On `main` (PR #4) |
| [evaluation.md](research/evaluation.md) | Paper pass of Paseo with Hub, Sillage, Agent Canvas; local runs of Paseo and Sillage; Paseo phone test; **cluster trial of Paseo with ntfy pushes (2026-12-16)** | On `main` (PRs #5, #6 and #9) |
| [../scripts/](../scripts/) | `agent-ntfy` (hook script for both CLIs), `paseo-start`, hook configuration | On `main` (PRs #9 and #10) |
| [q3-q5-q8-fallback-resume-push.md](research/q3-q5-q8-fallback-resume-push.md) | Q3 API fallback (owner on Pro: OpenRouter); Q5 resume costs and file memory; Q8 one client for both CLIs, hooks to ntfy | On `main` (PR #8); `idea.md` updated with the owner's answers |
| [validation-paseo.md](research/validation-paseo.md) | The goal, principles and scenarios checked against Paseo; the owner's answers; first look at the Continuity Plus plugin; research and tests to do | On `main` (PR #12); its four decisions are in `idea.md` |
| [paseo-security.md](research/paseo-security.md) | Paseo and Hub security from source and advisories (session 5): one daemon is one trust domain, what an agent can change, plugins run as owner, outbound calls, Hub webhook checks, a generic webhook trigger exists | On `main` (PR #13); its five decisions are in `idea.md` |
| [audit-paseo-plugins.md](research/audit-paseo-plugins.md) | Source audit of Continuity Plus and Usage Auto Resume; how to install our own plugins (directory in the image) | On `main` (PR #14); decision: our own resume and continuity plugin, in `idea.md` |
| [spec.md](plans/resume-plugin/spec.md) | Spec of our own Paseo plugin for auto resume and continuity (session 6): detection, usage check through Paseo, gates, continue or fresh agent, state file on the work branch, archiving, coverage, next version, risks | On `main` (PR #15), accepted 2026-12-17 |
| [plan.md](plans/resume-plugin/plan.md), [tasks.md](plans/resume-plugin/tasks.md), [handoff.md](plans/resume-plugin/handoff.md) | The plan (deep, solo), 22 agent tasks and 5 owner tasks with checkboxes, and the build's state: trial results, findings, evidence | On `main` (PRs #17–#22); **start here to continue the plugin work** |
| [../plugins/platform-resume/](../plugins/platform-resume/README.md) | The plugin: TypeScript, server-only, 88 tests, CI `plugin-check` | On `main` (PRs #18, #19, #22) |

All open questions are answered. Session 3 (2026-12-16): research for Q3, Q5 and Q8 (PR #8), then the trial pod in
home-ops (PR #6746, merged and deployed: Paseo in its own pod on a LAN route, self-hosted ntfy), then the trial with the
owner. Results: [evaluation.md](research/evaluation.md), "Cluster trial". Paseo worked as the client for both CLIs; pushes come
from the CLIs' hooks through ntfy; after a pod restart both agents continued from where they stopped once told to. The owner decided that Paseo stays the session client (`idea.md`, Decisions).

Then the trial pod started Paseo by itself (home-ops #6749, merged and deployed 2026-12-16; plan archived in
`.archive/.plans/agent-trial-paseo-daemon`): `charts/workspace` gained `daemons`, long-running containers beside sshd
with the workspace's image, environment and volumes, restarted by the kubelet. The trial pod's `paseo` container waits
for `~/.local/bin/paseo` and runs `paseo daemon run` (dictation off), pushes "paseo: daemon started" through ntfy at
every start, and signs through the ssh-agent socket without the key file. Memory: 6 GiB per pod, 1.5 GiB for sshd and
SSH sessions, 4.5 GiB for the daemon and its agents (about 1.9 GiB measured with four idle agents). After the sync an
agent was resumed from persistence, and dev-workspace and Hermes did not restart (`daemons: []` renders nothing).

Then the idea was checked against Paseo ([validation-paseo.md](research/validation-paseo.md)). Verdict: Paseo holds as the
session layer (interactive and long-running work, schedules, the view of running agents); open are Paseo security,
resuming after the cache hour (Continuity Plus), reactive work (Hub, untested), usage-limit pause and resume (Usage
Auto Resume), the good-neighbour settings (no priority class, no agent cap) and alerts. The owner answered on
2026-12-16: schedules in Paseo with a worktree per run; one Paseo pod per credential set and config; VPN outside the
LAN; pushes and resumes may rely on Paseo; test Hub for Renovate PR checks per new PR and for checks of the owner's PRs;
for alerts, the owner waits for the Hub research: the decision "Discord is not used for agent events" stays unless
Hub has no generic webhook trigger.

Session 5 (2026-12-16): the Paseo security research from source and advisories (PR #13,
[paseo-security.md](research/paseo-security.md)). One daemon is one trust domain: the password, the local
socket, every agent and every plugin act as its owner. The owner revised the proposals for low upkeep and agent
autonomy, and five decisions went into `idea.md`: agents keep Paseo's tools; settings drift is detected and reported,
not restored; plugins are audited and pinned, or our own; Hub is self-hosted; Paseo is pinned in the image. **Hub has a
generic webhook trigger**, so Discord stays out of agent events (the alert question is settled). Then the plugin
audit (PR #14, [audit-paseo-plugins.md](research/audit-paseo-plugins.md)): neither plugin is malicious, but Usage Auto Resume
uses undocumented usage endpoints and resumes into the old conversation after the cache hour, and Continuity Plus
starts agents and writes transcript excerpts by default. The owner decided that **the platform writes its own Paseo
plugin for auto resume and continuity**, installed from a directory in the image; the two plugins are references only.

Session 6 (2026-12-17) took the plugin from spec to a working trial, in one session:

- **Spec** (PR #15): the owner settled the open points. The renewal is checked with Paseo's own usage data. The agent
  keeps its state file current and pushed on its work branch, where the repository's `AGENTS.md` says. The old agent is
  archived after a fresh start. v1 covers usage limits only. Coverage is interactive agents by default.
- **Plan** (PR #17): D1, Paseo and the plugin go into `dev-workstation`; D2, the repository goes public.
- **Build:** PR A (#18) and PR B (#19), then PR #22 after the trial.
- **Agent instructions:**
  - the `work-state` skill (claude-plugins#48, `ai-workflow-v0.1.6`);
  - a new owner rule: **agents may push their own work branch** (never `main`, never force, no PR without the owner's
    word), applied in dotfiles#39 and home-ops#6770;
  - a state-file line, or a minimal `AGENTS.md`, in every repository except the talos fork (#6771, containers#854,
    dotfiles#40, claude-plugins#49).
- **Trial** (H02, H03): a Claude chat hit its 5-hour limit, the push arrived, and after the reset the plugin sent its
  continue prompt into the same session.
- **Public:** after an audit of the tree and the full history found nothing to fix (T19), the owner made the
  repository public (H05).

## Waiting on the owner

- **The merge policy, stage 1:** merge home-ops #6800 (T02, after checking its plan in HCP Terraform); H01 (rosie's token
  for dev-workspace, with dotfiles #42 of T01), H02 (secrets and GitHub App) and H03 (scratch repository) in
  [tasks.md](plans/merge-policy/tasks.md).
- **Optional:** a read-only HCP Terraform token for the agents' pod, so agents can read plan logs themselves.
- **home-ops #6788** (image of dev-workspace) stays open until H01, since merging it restarts dev-workspace.
- **Rulesets:** nine older repositories still call theirs `hermes-protection`. Rename to `default-branch-protection` and turn on
  signed commits and squash-only on the website. The unused GitHub App `rudi-the-brain` can be deleted.
- **On later limit stops**, send `paseo plugin logs platform-resume` and the pushes. Still not seen live: the
  fresh-agent path (a stop more than 55 minutes old at the reset), a Codex agent, a gate cancelling (for example
  writing to the agent while it waits).
- **Plugin upgrade:** merge the dotfiles PR that accepts `ai-workflow-v0.1.7` (Renovate opens it), then
  `AI_WORKFLOW_UPGRADE=1 chezmoi apply` in each workspace. dev-workspace already has the new `/workspaces/AGENTS.md`.

## Start of the next session

1. Read [plans/merge-policy/handoff.md](plans/merge-policy/handoff.md). T01 and T02 are in review; the next agent tasks wait
   for the owner (the H01 check after H01, T03 and T04 after H02, T05 after H03). Ask the owner which H tasks are done.
2. Work on it on branches `<type>/merge-policy-<suffix>`. Push your own
   branch at milestones. Its PRs need no question (`AGENTS.md`).
3. If a usage limit stops an agent, look at "Open checks" in [plans/resume-plugin/handoff.md](plans/resume-plugin/handoff.md).
4. Read a repository's `AGENTS.md` before touching it. containers, dotfiles and claude-plugins now have one. Do not
   install or run Paseo in dev-workspace (3 GiB limit); trial steps are the owner's, over SSH.

## Current reading of the evaluation

- **Paseo leads**: real CLIs with the owner's logins, several daemons in one view, Hub's GitHub triggers require an
  author allowlist (principle 8), approvals and pushes on the phone work. Needs hardening before a pod: run it as
  `paseo daemon run` (only that reads environment variables), dictation off (`PASEO_DICTATION_ENABLED=false`, else it
  downloads a 461 MB model on every start), relay off or self-hosted, default CORS origin `https://app.paseo.sh`
  reviewed, idle agent processes capped (kept for an hour by default). Push content (agent name, command) goes through
  Expo.
- **Sillage is the fallback**: pauses and resumes on usage limits, per-key lock of agent and permission mode, Helm
  chart; very young, one maintainer, needs `NODE_ENV=production` to start.
- **Agent Canvas is out**: no authentication by design, analytics without an off switch, paid GitHub triggers.
- All three run every agent as a child process of one server: plan one server pod per trust level.
- Both tested servers lose the in-flight turn on restart and continue the conversation on the next message.

## Next steps to offer the owner

Follow "Research and tests to do" in [validation-paseo.md](research/validation-paseo.md), in this order unless the owner
picks another:

1. ~~Paseo security research~~, paper part done in session 5: [paseo-security.md](research/paseo-security.md).
   Its "Not checked" list holds what a trial pod run could still check.
2. ~~Plugin source audit~~, done in session 5: [audit-paseo-plugins.md](research/audit-paseo-plugins.md). Our own plugin
   was specified, built and trialled in session 6 ([plans/resume-plugin/](plans/resume-plugin/)).
3. **Paseo Hub trial**, self-hosted in the cluster (decision 2026-12-16), on a scratch repository: a check on each new
   PR, an agent review of the owner's PRs, the allowlist, a `webhook.received` run from inside the cluster (later
   Alertmanager). Needs Hub with a database, a GitHub App and a public HTTPS route for GitHub only (home-ops PR,
   owner's consent). Plan in [paseo-security.md](research/paseo-security.md), "Effects on the next steps".
4. **Good neighbour** (home-ops): a low priority class for agent pods, memory per daemon, a cap on idle agents.

Still open from before:

5. **Put Paseo and `agent-ntfy` in the image**, now tasks T16 and T17 of the resume plugin plan (with the plugin at
   `/opt/paseo-plugins/platform-resume`, required): the daemon already starts with the pod and pushes when it starts
   (home-ops #6749), but Paseo and the hook script are still installed by hand on the home volume
   (home-ops `docs/src/k8s/agent-workspaces.md`, "Agent platform trial"). An image (or image layer) with both CLIs,
   Paseo and `agent-ntfy` makes a new home volume work without steps; it is the item left of the home-ops TODO
   "Agent platform trial pod: make it run without hands". Add Paseo pinned (decision 2026-12-16), the drift check at
   pod start, and later our plugin from a directory in the image.
6. **Start the next specs**: the auto resume plugin is done (v1); its next version (checkpoint before the cache hour,
   push after it, handover at context fill) is in its spec, "Out of scope". Then the Paseo pods
   per credential set, the approval inbox (GitHub reviews, mutation requests, session questions), the merge policy
   generalised from Hermes.
7. **Alerts without Discord** (later, home-ops): Alertmanager to agents and to ntfy, for example through
   `xenrox/ntfy-alertmanager`.

## Lessons from the sixth session

- **Paseo plugins:**
  - A plugin gets a Paseo client only inside hook calls; a timer must keep the client from the latest hook. Usage Auto
    Resume does the same.
  - Its run-time imports are limited to `@getpaseo/plugin*`, `zod` and `node:*`. Types from other packages are derived
    from `@getpaseo/plugin`.
  - A plugin stays `disabled` until the daemon-wide **Enable plugins** switch (`pluginsEnabled`) is on.
  - A plugin's console output appears in `paseo plugin logs`, but only if the plugin writes it: log every decision,
    not only failures. The first trial had no trace.
  - In Paseo 0.21.5 a limit stop from Claude or Codex arrives as a **failed turn** carrying the notice.
- **Tooling in dev-workspace:**
  - The token cannot read a PR's check rollup (`gh pr checks` fails); use `gh run list` and `gh run view`.
  - dotfiles' macOS CI job can wait a long time for a runner; Linux and Windows finish in minutes.
  - home-ops dropped its instruction tests (#6073): its policy parity is kept by hand. A small script comparing the
    `Bash(...)` patterns in `.agents/policy/permissions.md` and `.claude/settings.json` does the job.
- **Writing code without the runtime:** type probes against the pinned SDK (a deliberate type error that prints a
  type's shape) and an adapter that typechecks against the real types caught mismatches before the trial. Tests and a
  self-review caught three real bugs: a config key mismatch, a fresh-agent loop that reset the cap, and a race that
  lost a stop.
- **The owner's preferences, confirmed:** autonomy with clear limits (push own branch, PRs on their word), low upkeep
  (defaults in code, one config file), and a decision asked for whenever a rule conflicts with an earlier one.

## Lessons from the fifth session

- Read Paseo's source and docs from a shallow clone in the session's scratchpad, not by installing it; its
  `SECURITY.md`, `docs/permissions.md` and `public-docs/` are detailed and accurate where checked against the code.
  The GitHub advisories (`gh api repos/getpaseo/paseo/security-advisories`) list fixed versions.
- The Paseo plugin registry is `getpaseo/plugins` (`plugins/<author>/<slug>.json` holds the approved commit and the
  reviewer's capability notes); its pin can lag the latest commit.
- Read-only subagents with one fixed checklist each worked well for plugin audits; check their key claims in the code
  afterwards (one cross-reference to `research.md` was wrong in my own draft and caught only by checking).
- The owner prefers low upkeep and agent autonomy over restrictions: propose detection and reporting before
  restoring or narrowing, and say what a rule costs to maintain.

## Lessons from the third session

- Paseo plugins (`paseo plugin add <author>/<name>`) are Paseo-specific, not Claude Code plugins, and run as trusted,
  unsandboxed code in the daemon with the Paseo API. Treat each as part of Paseo's trust: read the source and pin the
  commit before installing.
- A daemon belongs in its own container of the workspace pod (`charts/workspace` `daemons`), not in `startup.sh`:
  changing `startup.sh` changes the config checksum of every workspace and restarts dev-workspace and Hermes.
  `paseo-start` is only for pods without that; it checks the health endpoint, so it sees a daemon in another
  container (#10).
- The trial pod (`mmalyska-agent-trial` in `agent-workspaces`) has no `exec` for this workspace and the owner's SSH key
  stays on the owner's PC: every step inside it is the owner's, guided command by command.
- Hooks: Codex does not expand `~` in a hook command and silently skips a changed hook until it is trusted again in
  `/hooks`. Codex's `PermissionRequest` fires in Auto-review too; read `approvals_reviewer` from the transcript.
- Paseo behind a gateway needs `PASEO_HOSTNAMES`; its web UI needs `PASEO_WEB_UI_ENABLED=true`.
- In home-ops, the first Argo CD sync after adding the `cluster-secrets` plugin to an app applied a stale render with
  literal placeholders; this workspace cannot sync `agent-workspaces`, so the owner terminated the operation and the
  next sync was correct.

## Lessons from the second session

- **Never run agent servers or several agents in dev-workspace.** Its limit is 3 GiB; the Paseo trial got it
  OOMKilled on 2026-12-15 21:01 UTC and ended the owner's session. Check `memory.current` against `memory.max` in
  `/sys/fs/cgroup` before anything heavy.
- Third-party test servers ran in a cleaned environment (`env -i` with only `HOME`, `USER`, `PATH`, `LANG`, `TERM`), so
  no workspace token or SSH agent reached them. Commits by their agents then fail signing, which is expected.
- `ss`, `tcpdump` and similar are not installed: outbound traffic could not be observed; logs only.
- `pkill -f <pattern>` can kill the calling shell when the pattern appears in its own command line; find the process
  through `/proc/*/cmdline` instead.
- Claude agents started by the test servers load the owner's `~/.claude` (global instructions, worktree rule, plugins),
  which is principle 1 working as intended.

## Leftovers

- Scratch files of the trials (Paseo and Sillage installs, test repository, logs, API keys of the stopped Sillage
  instance) are under `/tmp/claude-1000/s/976845575889/scratchpad/eval`. `/tmp` survived the container restart but is
  lost when the pod is recreated. Nothing there is needed; delete it when convenient. No server is running.
- The owner's phone still lists the test Paseo host; it can be removed in the app.
- Session 6 clones (Paseo `b3872ba` = 0.21.5, both reference plugins) and scratch files (the parity script
  `parity.py`, test logs) are under `/tmp/claude-1000/s/498290427257/scratchpad/`; lost with the pod, nothing needed.
- Session 5 clones (Paseo, Hub, both plugins) are under `/tmp/claude-1000/s/805543433705/scratchpad/`; they are lost
  with the pod and can be cloned again (commits are in the documents).
- Paseo's relay setting in the scratch config is back to off; the pairing link, QR code and password were deleted.

## Owner answers that shaped the idea (2026-12-15)

- Flexible about the solution if it is not 100% what was imagined; prefers to change direction early.
- Single user now; may open it to others later. Talks to agents from a laptop and a phone; the client does not matter
  (VS Code, terminal, Paseo, Discord, Signal, Hermes). What matters: one view of all chats, running work, progress,
  blockers and approvals.
- Pain today: dev-workspace sessions get cut off, long sessions, one container; prompt-cache expiry after about 60
  minutes makes resuming costly; compaction loses useful context in long work.
- Wants scheduled work (daily checks, later email and calendar briefs), reactive work (new PR, alert pre-analysis) and
  dispatched work (execute a groomed plan).
- Agents may commit, push, open PRs, reply to comments, cross-review. Merging is decided by risk: some (app upgrades)
  may be automatic, the rest waits for the owner. Cluster access read-only by default, mutations with the owner's
  permission. Freedom inside a sandbox, but security is taken seriously.
- Must not starve other services; capacity easy to tune; the cluster may grow (more workers, GPU nodes).
- Subscriptions (Claude and ChatGPT/Codex), not API billing: limited budget. Pause on limits and resume after reset.
  Throttled scheduled runs on the subscription are acceptable. A small API fallback only for critical operations.
- Repositories: everything under `mmalyska`. GitHub is the forge; GitHub Pro if a private repository needs branch
  protection. No Gitea or Forgejo.
- One platform in the end; Hermes keeps the Renovate pipeline at first and is replaced later.
- Manual fallback stays outside the platform: the host computer with a full-access devcontainer.
- Approvals in one place, each with enough context (what, why, diff or command, impact) to decide without digging.
- Little babysitting and little upkeep.

## Facts from the first session (some now in the research documents)

- **Hermes vs dev-workspace.** Hermes is its own agent framework calling models through LiteLLM (`main` =
  `chatgpt/gpt-6.1-sol`, `main-cheap` for Renovate). Feature work in dev-workspace ran the real Claude Code or Codex CLI.
  Details: home-ops `.archive/.plans/hermes-coordination-rework/plan.md` and `hermes-orchestration/`. The Hermes kanban
  cannot be read from dev-workspace (`kubectl exec` into `hermes-agent` is not allowed); Loki has the Hermes logs
  (`{namespace="hermes-agent"}`).
- **Existing pieces in home-ops** that a design could reuse: `charts/workspace` (shared workspace chart),
  `cluster/apps/ai/agent-workspaces` (per-identity pods with own token and signing key, read-only Kubernetes, ingress
  deny-all, admission guardrails, a Bitwarden-ID allowlist), `cluster/apps/system/resource-guardrails`, LiteLLM with
  team keys, Honcho memory, Hermes with Discord. Plan in progress: `.plans/cilium-observability-egress` (egress
  policies for AI workspaces and LiteLLM). Coder was removed on 2026-12-14 (`.archive/.plans/drop-coder/`).
- **Max plan API credits.** Blogs say since 2026-10-07 Max includes monthly API credits that cover `claude -p` and the
  Agent SDK with a Console API key; the Claude help article says those credits cannot be used in Claude Code. Unresolved:
  research question 3.
- **Paseo** gaps worth checking in its docs (https://paseo.sh/docs, `SECURITY.md`): whether sessions survive client
  disconnects and daemon restarts, whether permission prompts reach the phone, push notifications, who runs the hosted
  relay. Alternative noticed: CC Pocket (mobile companion with a self-hosted bridge).
- **GitHub private repositories.** Free has no protected branches, rulesets, required reviews or CODEOWNERS on private
  repositories (Pro and up). Self-hosted Actions runners are free for now; a $0.002/min fee was announced for March 2026
  and postponed, not cancelled.

## Working notes for this repository

They are in [AGENTS.md](../AGENTS.md) (working rules, layout, where a branch's state lives).
