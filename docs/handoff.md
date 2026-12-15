# Handoff: agent platform, idea phase

Written 2026-12-15 at the end of the first session, for the next session (Claude Code or Codex) that continues this
work. Read [idea.md](idea.md) first: it is the source of truth. This file holds what is not in it: where the
discussion stands, what the owner still has to confirm, and how to continue. Delete or replace this file when the next
phase has its own documents.

## Where we are

Phase: **research** (since 2026-12-15; the idea phase came first). The owner wants the idea settled before any research, spec or plan ("changes are cheaper in the idea
than in a finished solution"). Research has not started, apart from the risk checks recorded under "Evidence" in
`idea.md`.

Done in the first session:

1. Restated the idea, asked clarifying questions, and the owner answered them (summary below).
2. Checked four risks: subscription terms, untrusted input, measuring usage limits, why Hermes failed.
3. Wrote `idea.md` (goal, 12 principles, scenarios, scope, decisions, evidence, open research questions).
4. Created this private repository (`mmalyska/agent-platform`) and pushed `idea.md` to `main`.

## Waiting on the owner

- ~~Review the principles in `idea.md`.~~ Done in the second session (2026-12-15): the owner confirmed all 12 as
  written.
- ~~Agree to move from the idea phase to research.~~ Agreed 2026-12-15. Research on questions 1, 2 and 4 is in
  [research.md](research.md) (merged). Questions 6 and 7 (sandboxing, approvals) are in
  [research-sandbox-approvals.md](research-sandbox-approvals.md); its changes to `idea.md` were agreed and applied.
- Evaluation (question 4) in [evaluation.md](evaluation.md): paper pass of Paseo with Hub, Sillage and Agent Canvas,
  and local test runs of Paseo and Sillage on dev-workspace (2026-12-15). Canvas was left out of the local runs.
  Phone access to Paseo was tested through the official relay (approvals and push work; push content goes through
  Expo); the test ended with an OOM kill of dev-workspace caused by the test load. Test servers do not run in
  dev-workspace again. Next: the owner chooses what to trial further (Paseo Hub, a run in its own pod, which needs a
  home-ops PR).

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

## Facts found that are not all in idea.md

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

## How to continue

1. Read `idea.md` and this file. In home-ops, read its `AGENTS.md` before touching anything there.
2. Principles are confirmed. Record any further change of direction in `idea.md`, with a row in "Decisions".
3. When the owner agrees, research the open questions in `idea.md`, starting with the three that could change the
   design: reading usage limits from a program (1), the Codex automation terms (2), existing open-source platforms (4).
   Record findings with sources and dates; put conclusions into `idea.md` or a research document beside it.
4. Then specs and plans (possibly several), each tracing back to `idea.md`.

## Working notes for this repository

- Work in a linked worktree (`git worktree add .worktrees/<type>/<slug> -b <type>/<slug> origin/main`); the
  `git-workflows` hook blocks writes in the primary checkout, including `rm` of untracked files there.
- Push and open PRs only when the owner asks. No AI attribution in commits or PRs. Commits are SSH-signed and show as
  Verified on GitHub.
- The workspace `GITHUB_TOKEN` cannot create repositories; the owner creates them.
- The repository is private on GitHub Free, so `main` has no branch protection.
