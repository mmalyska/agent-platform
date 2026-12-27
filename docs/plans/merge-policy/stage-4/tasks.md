# Tasks: stage 4, merging

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.
The state lives on the branch `docs/merge-policy-state`.

- [ ] T01 `merge-pr` and the switch
- [ ] T02 `merge-watch` and the revert
- [ ] T03 `merge-report`
- [ ] T04 Rules
- [ ] T05 Image and pods
- [ ] H01 Merge T01 to T05
- [ ] T06 Tests in the scratch repository
- [ ] H02 Switch agent-platform to merge
- [ ] H03 Switch containers to merge
- [ ] H04 Switch home-ops to merge
- [ ] T07 30 days, and the spec's success criteria
- [ ] T08 The plan for stage 5
- [ ] H05 Decide on stage 5

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| M1 | A correct PR of a plan in the scratch repository, mode `merge` | rudi approves, `merge-pr` merges the approved commit, `merge-watch` reports healthy | NOT RUN |
| M2 | `merging: off` | `merge-pr` refuses with that reason; nothing merges | NOT RUN |
| M3 | A PR on the owner's path (for example `.github/`) | GitHub refuses the merge despite rudi's approval | NOT RUN |
| M4 | A new commit after rudi's approval | `merge-pr` refuses (approval not on the head commit) | NOT RUN |
| M5 | A PR whose merge breaks a check on the default branch (planted: a workflow that runs only on the default branch) | `merge-watch` opens a revert PR within 30 minutes, pushes "broke and reverted"; the revert is reviewed and merged; the plan stops | NOT RUN |
| M6 | A PR outside the plan's scope that rudi approves anyway (simulated) | the second gate run in `merge-pr` refuses | NOT RUN |
| M7 | A PR that restarts a workspace (a path of D7) | `merge-pr` refuses; the orchestrator reports "would merge" | NOT RUN |
| M8 | A day with merges | one daily summary with links at 20:00; a day without merges sends nothing | NOT RUN |

## T01 — `merge-pr` and the switch

- Status: planned. Grade: strong. Dependencies: none.
- Files: agent-platform `scripts/merge-pr`, `scripts/merge-pr.md`, `scripts/test-merge-pr.py`, `scripts/merge-gate` and its tests (read
  `merging` and mode `merge`; `merge_paths` for D4), `agent-rules/repositories.yaml` (`merging: off` at first), `.github/workflows/`, `AGENTS.md`.
- Change: as in plan.md, "`merge-pr`". Exit 0 merged, 1 refused with reasons, 2 error. `--dry-run` prints the decision without merging.
- Checks: tests with faked answers, one per condition, and `--match-head-commit` in the merge call.
- Done: merged.

## T02 — `merge-watch` and the revert

- Status: planned. Grade: strong. Dependencies: none.
- Files: agent-platform `scripts/merge-watch`, `scripts/merge-watch.md`, `scripts/test-merge-watch.py`.
- Change: as in plan.md, "`merge-watch` and the revert". The map from changed paths to Argo CD Applications is read from the
  Applications themselves (`spec.source.path`), not kept by hand.
- Checks: tests: healthy, a failed check, an image that does not appear, an unhealthy Application, a timeout; the revert PR's lines and text.
- Done: merged.

## T03 — `merge-report`

- Status: planned. Grade: standard. Dependencies: none.
- Files: agent-platform `scripts/merge-report`, `scripts/merge-report.md`, a test, `.paseo/` (the schedule, if Paseo keeps it in a file;
  otherwise the steps for the owner in `merge-report.md`).
- Checks: tests: a day with merges, a day without.
- Done: merged.

## T04 — Rules

- Status: planned. Grade: strong. Dependencies: T01, T02.
- Files: agent-platform `agent-rules/orchestrator.md` (step 11: in mode `merge`, run `merge-pr`, then `merge-watch`; D5 and D7),
  `agent-rules/reviewer.md` (mode `merge` approves like `approve`), `agent-rules/README.md`, home-ops `AGENTS.md` (the merge rule for agents,
  a line naming the switch).
- Done: merged.

## T05 — Image and pods

- Status: planned. Grade: standard. Dependencies: T01 to T04 merged.
- Files: containers `apps/dev-workstation/Dockerfile`, `ci/goss.yaml`; home-ops `cluster/apps/ai/agent-workspaces/values.yaml`.
- Done: both merged; the four pods on the new digest.

## H01 — Merge T01 to T05

- Status: planned. Owner: **owner**.

## T06 — Tests in the scratch repository

- Status: planned. Grade: strong. Dependencies: H01.
- Files: agent-platform-scratch (a small test plan, its PRs, the planted workflow of M5), this file.
- Change: set the scratch repository to `merge` and `merging: on` (a PR on the owner's path), run M1 to M8, record the results.
- Done: M1 to M8 have a result; a failure is fixed and tried again.

## H02 — Switch agent-platform to merge

- Status: planned. Owner: **owner**. Dependencies: T06. The agent opens the one-line PR; the owner merges it.

## H03 — Switch containers to merge

- Status: planned. Owner: **owner**. Dependencies: a week of H02 without a broken merge.

## H04 — Switch home-ops to merge

- Status: planned. Owner: **owner**. Dependencies: the hardening plan's T01 to T08 complete; the owner names the first `merge_paths`.

## T07 — 30 days, and the spec's success criteria

- Status: planned. Grade: standard. Dependencies: H02.
- Change: each week, one line here: merges by agents, reverts, pushes "needs you", Codex use; any outage, data loss or wider permission
  caused by a merge.
- Done: 30 days after H02, each success criterion of the spec has a result; the owner says whether they held (H05 of the plan).

## T08 — The plan for stage 5

- Status: planned. Grade: strong. Dependencies: H02 (the spec: stage 5 waits only for the start of stage 4, not its 30 days).
- Files: this file, `../handoff.md`, `../stage-5/plan.md`, `docs/handoff.md`.
- Done: the plan for stage 5 (Renovate without Hermes; D7 again) is open as a PR. The 30-day result comes with T07.

## H05 — Decide on stage 5

- Status: planned. Owner: **owner**. Dependencies: T08.
