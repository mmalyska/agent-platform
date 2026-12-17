# Agent instructions

A platform in the owner's Kubernetes cluster for working with Claude Code and Codex agents. The repository holds the
idea, research, specs and plans, and later the platform's own code (for example `plugins/`).

## Layout

- `docs/idea.md`: goal, principles, scope and decisions. Read it first; it is the source of truth.
- `docs/handoff.md`: where the whole initiative stands and how the next session starts.
- `docs/research/`: finished research, evaluations and audits. Evidence, not instructions; not updated.
- `docs/plans/<slug>/`: one folder per piece of work (`spec.md`, `plan.md`, `tasks.md`, and `handoff.md` while
  the work is in progress).
- `scripts/`: helper scripts for the trial pods (`agent-ntfy`, `paseo-start`).
- [docs/README.md](docs/README.md) indexes the documents.

## Where a branch's state lives

- A branch `<type>/<slug>` or `<type>/<slug>-<suffix>` that works on a plan keeps its state in
  `docs/plans/<slug>/` (its `handoff.md`, and the checkboxes in `tasks.md`).
- Any other branch keeps its state in `docs/handoff.md`.
- Update the state file at each milestone, commit it and push the branch. A PR that leaves work for later carries it.

## Working rules

- Work in a linked worktree (`git worktree add .worktrees/<type>/<slug> -b <type>/<slug> origin/main`); the
  `git-workflows` hook blocks writes in the primary checkout.
- You may push your own work branch to keep its state safe (never `main`, never force). Open PRs only when the owner
  asks. No AI attribution. Commits are SSH-signed and show as Verified.
- After a PR is merged: remove its worktree and branch, `git pull --ff-only` on `main`.
- Record decisions in `docs/idea.md` (Decisions table) only after the owner agrees. Research proposes, `idea.md`
  decides; a spec records the decisions for its own work.
- The repository is private on GitHub Free, so `main` has no branch protection. It may become public: keep secrets,
  private hostnames and Bitwarden IDs out of it.
- Do not install or run Paseo or other agent servers in dev-workspace (3 GiB memory limit); trials belong in the trial
  pod and are the owner's steps.
