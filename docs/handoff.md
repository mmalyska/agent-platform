# Handoff: agent platform

Rewritten 2026-12-15 at the end of the second session and updated 2026-12-16 after the cluster trial, the
self-starting daemon, the validation of the idea against Paseo, the Paseo security research and the plugin audit
(session 5) and 2026-12-17 (session 6, the plugin spec), for the next session (Claude Code or Codex). Read
[idea.md](idea.md) first: it is the source of truth for goal, principles and decisions. This file says where the work
stands, what waits for the owner, and how to continue. Replace it when the next phase has its own documents.

## Where we are

Phase: **the first spec is drafted** ([spec-resume-plugin.md](spec-resume-plugin.md), our own auto resume and continuity plugin) and waits for the owner's acceptance; the plan follows it. The idea is settled (all 12 principles confirmed by the
owner on 2026-12-15); Paseo is the chosen session client.

| Document | Content | State |
|---|---|---|
| [idea.md](idea.md) | Goal, principles, scope, decisions, open questions | On `main` |
| [research.md](research.md) | Q1 usage limits readable by programs (both CLIs, tested); Q2 Codex on a ChatGPT login (allowed for trusted private automation started by trusted authors, public repos included); Q4 platform survey | On `main` (PR #3) |
| [research-sandbox-approvals.md](research-sandbox-approvals.md) | Q6 the pod is the sandbox; Q7 merges follow the Hermes ruleset pattern, mutations as structured requests, inbox as a view over existing sources | On `main` (PR #4) |
| [evaluation.md](evaluation.md) | Paper pass of Paseo with Hub, Sillage, Agent Canvas; local runs of Paseo and Sillage; Paseo phone test; **cluster trial of Paseo with ntfy pushes (2026-12-16)** | On `main` (PRs #5, #6 and #9) |
| [../scripts/](../scripts/) | `agent-ntfy` (hook script for both CLIs), `paseo-start`, hook configuration | On `main` (PRs #9 and #10) |
| [research-q3-q5-q8.md](research-q3-q5-q8.md) | Q3 API fallback (owner on Pro: OpenRouter); Q5 resume costs and file memory; Q8 one client for both CLIs, hooks to ntfy | On `main` (PR #8); `idea.md` updated with the owner's answers |
| [validation-paseo.md](validation-paseo.md) | The goal, principles and scenarios checked against Paseo; the owner's answers; first look at the Continuity Plus plugin; research and tests to do | On `main` (PR #12); its four decisions are in `idea.md` |
| [research-paseo-security.md](research-paseo-security.md) | Paseo and Hub security from source and advisories (session 5): one daemon is one trust domain, what an agent can change, plugins run as owner, outbound calls, Hub webhook checks, a generic webhook trigger exists | On `main` (PR #13); its five decisions are in `idea.md` |
| [audit-paseo-plugins.md](audit-paseo-plugins.md) | Source audit of Continuity Plus and Usage Auto Resume; how to install our own plugins (directory in the image) | On `main` (PR #14); decision: our own resume and continuity plugin, in `idea.md` |
| [spec-resume-plugin.md](spec-resume-plugin.md) | Spec of our own Paseo plugin for auto resume and continuity (session 6): detection, usage check through Paseo, gates, continue or fresh agent, state file on the work branch, archiving, coverage, next version, risks | Branch `docs/resume-plugin-spec`, Draft; the owner's four decisions of 2026-12-17 are in `idea.md` |

All open questions are answered. Session 3 (2026-12-16): research for Q3, Q5 and Q8 (PR #8), then the trial pod in
home-ops (PR #6746, merged and deployed: Paseo in its own pod on a LAN route, self-hosted ntfy), then the trial with the
owner. Results: [evaluation.md](evaluation.md), "Cluster trial". Paseo worked as the client for both CLIs; pushes come
from the CLIs' hooks through ntfy; after a pod restart both agents continued from where they stopped once told to. The owner decided that Paseo stays the session client (`idea.md`, Decisions).

Then the trial pod started Paseo by itself (home-ops #6749, merged and deployed 2026-12-16; plan archived in
`.archive/.plans/agent-trial-paseo-daemon`): `charts/workspace` gained `daemons`, long-running containers beside sshd
with the workspace's image, environment and volumes, restarted by the kubelet. The trial pod's `paseo` container waits
for `~/.local/bin/paseo` and runs `paseo daemon run` (dictation off), pushes "paseo: daemon started" through ntfy at
every start, and signs through the ssh-agent socket without the key file. Memory: 6 GiB per pod, 1.5 GiB for sshd and
SSH sessions, 4.5 GiB for the daemon and its agents (about 1.9 GiB measured with four idle agents). After the sync an
agent was resumed from persistence, and dev-workspace and Hermes did not restart (`daemons: []` renders nothing).

Then the idea was checked against Paseo ([validation-paseo.md](validation-paseo.md)). Verdict: Paseo holds as the
session layer (interactive and long-running work, schedules, the view of running agents); open are Paseo security,
resuming after the cache hour (Continuity Plus), reactive work (Hub, untested), usage-limit pause and resume (Usage
Auto Resume), the good-neighbour settings (no priority class, no agent cap) and alerts. The owner answered on
2026-12-16: schedules in Paseo with a worktree per run; one Paseo pod per credential set and config; VPN outside the
LAN; pushes and resumes may rely on Paseo; test Hub for Renovate PR checks per new PR and for checks of the owner's PRs;
for alerts, the owner waits for the Hub research: the decision "Discord is not used for agent events" stays unless
Hub has no generic webhook trigger.

Session 5 (2026-12-16): the Paseo security research from source and advisories (PR #13,
[research-paseo-security.md](research-paseo-security.md)). One daemon is one trust domain: the password, the local
socket, every agent and every plugin act as its owner. The owner revised the proposals for low upkeep and agent
autonomy, and five decisions went into `idea.md`: agents keep Paseo's tools; settings drift is detected and reported,
not restored; plugins are audited and pinned, or our own; Hub is self-hosted; Paseo is pinned in the image. **Hub has a
generic webhook trigger**, so Discord stays out of agent events (the alert question is settled). Then the plugin
audit (PR #14, [audit-paseo-plugins.md](audit-paseo-plugins.md)): neither plugin is malicious, but Usage Auto Resume
uses undocumented usage endpoints and resumes into the old conversation after the cache hour, and Continuity Plus
starts agents and writes transcript excerpts by default. The owner decided that **the platform writes its own Paseo
plugin for auto resume and continuity**, installed from a directory in the image; the two plugins are references only.

## Waiting on the owner

- **Review the spec** [spec-resume-plugin.md](spec-resume-plugin.md) (branch `docs/resume-plugin-spec`): accept it or
  change it, and answer its "Proposed, not yet confirmed" list (plugin ID `platform-resume`, `required: true`, the defaults, pushes straight to ntfy). Then push and open the PR
  when the owner asks.

## Start of the next session

Session 6 (2026-12-17) settled the spec's open points with the owner (all four now in `idea.md`): the renewal is checked
with Paseo's own usage data (Paseo's built-in usage sources already call the undocumented endpoints); the agent keeps
its state file current and the plugin never writes it; the state file is committed and pushed on the work branch where the
repository's `AGENTS.md` says (no pointer); the old agent is archived after a fresh start; v1 handles usage limits
only (cache-hour and context-fill triggers are the next version); coverage is top-level interactive agents by default (scheduled runs are archived by Paseo when they end, even
on a limit, so they are reported, not resumed). Facts behind them: Paseo `b3872ba`, `public-docs/plugins/hooks.md`,
`plugins/claude-usage-source`, `schedule/service.ts`.

Next, once the owner accepts the spec: **the plan** (development-lifecycle spec and blueprint procedures, profile deep),
with the plugin under `plugins/platform-resume/` in this repository, its CI, the skill and global instruction for state
files (dotfiles: commit and push the state file at each milestone), a line in each repository's `AGENTS.md` naming
where a branch's state file lives, and the image and daemon config changes (containers, home-ops). The spec's two technical open
questions (`listUsage` scope, how a limit stop reaches `agent.turn.after`) are first tasks of the plan. Do not install
or run Paseo in dev-workspace (memory limit); trials belong in the trial pod and are the owner's steps.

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

Follow "Research and tests to do" in [validation-paseo.md](validation-paseo.md), in this order unless the owner
picks another:

1. ~~Paseo security research~~, paper part done in session 5: [research-paseo-security.md](research-paseo-security.md).
   Its "Not checked" list holds what a trial pod run could still check.
2. ~~Plugin source audit~~, done in session 5: [audit-paseo-plugins.md](audit-paseo-plugins.md). The spec for our own
   plugin is drafted in session 6 ([spec-resume-plugin.md](spec-resume-plugin.md)); next: its plan, then the build.
3. **Paseo Hub trial**, self-hosted in the cluster (decision 2026-12-16), on a scratch repository: a check on each new
   PR, an agent review of the owner's PRs, the allowlist, a `webhook.received` run from inside the cluster (later
   Alertmanager). Needs Hub with a database, a GitHub App and a public HTTPS route for GitHub only (home-ops PR,
   owner's consent). Plan in [research-paseo-security.md](research-paseo-security.md), "Effects on the next steps".
4. **Good neighbour** (home-ops): a low priority class for agent pods, memory per daemon, a cap on idle agents.

Still open from before:

5. **Put Paseo and `agent-ntfy` in the image**: the daemon already starts with the pod and pushes when it starts
   (home-ops #6749), but Paseo and the hook script are still installed by hand on the home volume
   (home-ops `docs/src/k8s/agent-workspaces.md`, "Agent platform trial"). An image (or image layer) with both CLIs,
   Paseo and `agent-ntfy` makes a new home volume work without steps; it is the item left of the home-ops TODO
   "Agent platform trial pod: make it run without hands". Add Paseo pinned (decision 2026-12-16), the drift check at
   pod start, and later our plugin from a directory in the image.
6. **Start the specs** once the validation items are settled: the auto resume and continuity plugin (first, see above), the Paseo pods
   per credential set, the approval inbox (GitHub reviews, mutation requests, session questions), the merge policy
   generalised from Hermes.
7. **Alerts without Discord** (later, home-ops): Alertmanager to agents and to ntfy, for example through
   `xenrox/ntfy-alertmanager`.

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
- Session 6 clones (Paseo `b3872ba`, both plugins) are under `/tmp/claude-1000/s/498290427257/scratchpad/src/`.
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

- Work in a linked worktree (`git worktree add .worktrees/<type>/<slug> -b <type>/<slug> origin/main`); the
  `git-workflows` hook blocks writes in the primary checkout.
- Push and open PRs only when the owner asks. No AI attribution. Commits are SSH-signed and show as Verified.
- After a PR is merged: remove its worktree and branch, `git pull --ff-only` on `main`.
- Record decisions in `idea.md` (Decisions table) only after the owner agrees; research documents propose, `idea.md`
  decides.
- The repository is private on GitHub Free, so `main` has no branch protection. It may become public: keep secrets,
  private hostnames and Bitwarden IDs out of it.
