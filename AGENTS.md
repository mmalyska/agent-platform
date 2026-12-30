# Agent instructions

A platform in the owner's Kubernetes cluster for working with Claude Code and Codex agents. The repository holds the
idea, research, specs and plans, and later the platform's own code (for example `plugins/`).

## Layout

- `docs/idea.md`: goal, principles, scope and decisions. Read it first; it is the source of truth.
- `docs/handoff.md`: where the whole initiative stands and how the next session starts.
- `docs/research/`: finished research, evaluations and audits. Evidence, not instructions; not updated.
- `docs/plans/<slug>/`: one folder per piece of work (`spec.md`, `plan.md`, `tasks.md`, and `handoff.md` while
  the work is in progress).
- `agent-rules/`: the rules of the orchestrator, its sub-agents and the reviewer, installed by the agent image as
  `/opt/agent-rules/`.
- `scripts/`: `agent-ntfy` and its hooks (`hooks/`), `review-watch`, `merge-gate`, `merge-pr`, `merge-watch`, `merge-report`,
  `renovate-merge` (merges the Renovate PRs rudi approved, in rosie's pod; in the image from stage 5's T06), all installed by the agent image, and `paseo-start`.
- `.paseo/triggers/`: the triggers of Paseo Hub, for all repositories. The owner pastes them into Hub.
- [docs/README.md](docs/README.md) indexes the documents.

## Where a branch's state lives

- **A plan's state lives on one branch, `docs/<slug>-state`,** where `<slug>` is the plan's folder in `docs/plans/` (the top
  folder: `merge-policy`, also for its `stage-3/`). It holds the plan's `handoff.md` and the checkboxes and status lines in
  `tasks.md`, nothing else. Update it at each milestone (a task starts, gets a review, ends), commit it and push it.
  **It has no PR of its own.** Interactive sessions and the orchestrator use the same branch.
- Work of a task goes on a branch `<type>/<slug>-<suffix>` with a PR of its own, as before.
- **The state reaches `main` with the plan's next PR:** merge `docs/<slug>-state` into that work branch before the PR is
  opened (or before it is merged, if the state moved meanwhile). The last PR of a plan (its results) carries the final state.
  The plan's scope must include its own folder, or `merge-gate` refuses that PR.
- After such a PR is merged, merge `main` into the state branch (no force push) and go on there. When the plan is done,
  delete the state branch.
- Any other branch keeps its state in `docs/handoff.md`.

## Working rules

- Work in a linked worktree (`git worktree add .worktrees/<type>/<slug> -b <type>/<slug> origin/main`); the
  `git-workflows` hook blocks writes in the primary checkout.
- You may push your own work branch to keep its state safe (never `main`, never force), and open PRs without asking for
  work in a plan the owner approved (its tasks, and the fixes they turn out to need). Other PRs only when the owner asks.
  Never merge, and never enable auto-merge. No AI attribution. Commits are SSH-signed and show as Verified.
- Put plan state into the PR of the work it describes, not into a PR of its own.
- **A PR for a plan names it** in two lines of its description, which a script reads (`scripts/merge-gate.md`):
  `Plan: mmalyska/agent-platform:docs/plans/<slug>/plan.md` and `Task: T03`.
- Checks: `python3 scripts/test-merge-gate.py`, `python3 scripts/test-merge-pr.py`, `python3 scripts/test-merge-watch.py`,
  `python3 scripts/test-renovate-merge.py`, `bash scripts/test-review-watch.sh`, `bash scripts/test-merge-report.sh`,
  `bash scripts/test-agent-ntfy.sh`, `shellcheck`.
- After a PR is merged: remove its worktree and branch, `git pull --ff-only` on `main`.
- Record decisions in `docs/idea.md` (Decisions table) only after the owner agrees. Research proposes, `idea.md`
  decides; a spec records the decisions for its own work.
- The owner's paths (`.github/CODEOWNERS`): `.github/`, `AGENTS.md`, `CLAUDE.md`, `.claude/`, `docs/idea.md`, `agent-rules/`,
  `scripts/`, `.paseo/`, `plugins/` and every `plan.md` and `spec.md` under `docs/plans/`. Only the owner's approval counts there.
- The repository is public: never commit secrets, private hostnames, private repository names or Bitwarden IDs.
- Do not install or start Paseo or other agent servers yourself in dev-workspace (3 GiB memory limit); trials belong in the
  trial pod and are the owner's steps. The only exception is the container with its own memory that home-ops adds to the pod
  (`docs/plans/interactive-paseo/`).
