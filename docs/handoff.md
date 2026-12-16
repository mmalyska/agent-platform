# Handoff: agent platform

Rewritten 2026-12-15 at the end of the second session, for the next session (Claude Code or Codex). Read
[idea.md](idea.md) first: it is the source of truth for goal, principles and decisions. This file says where the work
stands, what waits for the owner, and how to continue. Replace it when the next phase has its own documents.

## Where we are

Phase: **research and evaluation**. The idea is settled (all 12 principles confirmed by the owner on 2026-12-15).

| Document | Content | State |
|---|---|---|
| [idea.md](idea.md) | Goal, principles, scope, decisions, open questions | On `main` |
| [research.md](research.md) | Q1 usage limits readable by programs (both CLIs, tested); Q2 Codex on a ChatGPT login (allowed for trusted private automation started by trusted authors, public repos included); Q4 platform survey | On `main` (PR #3) |
| [research-sandbox-approvals.md](research-sandbox-approvals.md) | Q6 the pod is the sandbox; Q7 merges follow the Hermes ruleset pattern, mutations as structured requests, inbox as a view over existing sources | On `main` (PR #4) |
| [evaluation.md](evaluation.md) | Paper pass of Paseo with Hub, Sillage, Agent Canvas; local runs of Paseo and Sillage; Paseo phone test | On `main` (PRs #5 and #6) |
| [research-q3-q5-q8.md](research-q3-q5-q8.md) | Q3 API fallback (owner on Pro: OpenRouter); Q5 resume costs and file memory; Q8 one client for both CLIs, hooks to ntfy | Branch `docs/research-q3-q5-q8` (2026-12-16); `idea.md` updated with the owner's answers |

All open questions are answered. Session 3 (2026-12-16): the owner chose "research first, then the trial pod". Next:
draft the home-ops PR for the trial pod (Paseo daemon, plus ntfy with hooks from both CLIs); Claude Code Remote Control
is out because it serves Claude only.

## Waiting on the owner

- **Merge the PR of branch `docs/research-q3-q5-q8`** (research for questions 3, 5 and 8, and the `idea.md` changes).
- **Review the trial-pod PR in home-ops** once it is drafted; merging it deploys through Argo CD.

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

1. **A trial in its own pod** (needs a home-ops PR that the owner merges): Paseo daemon with a memory limit, relay
   off, reached over the LAN or a self-hosted relay; then Paseo Hub with one GitHub trigger on a scratch repository.
   Read home-ops `AGENTS.md` first; reuse `charts/workspace` or `agent-workspaces` patterns; state the impact in the PR.
2. **Finish the phone test** in that pod: does the app reconnect and show the current state after the phone is locked;
   do "finished" pushes arrive.
3. **Research questions 3, 5, 8**, then start the specs: the quota-aware runner, the per-trust-level server pods, the
   approval inbox (GitHub reviews, mutation requests, session questions), the merge policy generalised from Hermes.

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
