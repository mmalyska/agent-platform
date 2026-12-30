# Tasks: stage 4, merging

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.
The state lives on the branch `docs/merge-policy-state`.

- [x] T01 `merge-pr` and the switch
- [x] T02 `merge-watch` and the revert
- [x] T03 `merge-report`
- [x] T04 Rules
- [x] T05 Image and pods
- [x] H01 Merge T01 to T05
- [x] T06 Tests in the scratch repository
- [x] T09 Fixes from stage 4's reviews and tests
- [x] T10 The orchestrator's rules from stage 4
- [x] T11 Image with T09 and T10
- [x] H02 Switch agent-platform to merge
- [ ] H03 Switch containers to merge
- [ ] H04 Switch home-ops to merge
- [ ] T07 30 days, and the spec's success criteria
- [ ] T08 The plan for stage 5
- [ ] H05 Decide on stage 5

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| M1 | A correct PR of a plan in the scratch repository, mode `merge` | rudi approves, `merge-pr` merges the approved commit, `merge-watch` reports healthy | PASS (2026-12-28): scratch #26 approved by rudi on e469471; `merge-pr` merged exactly that commit (merge commit 132651d, every condition ok); `merge-watch`: `healthy`, 5 runs and checks passed, no Argo CD Application |
| M2 | `merging: off` | `merge-pr` refuses with that reason; nothing merges | PASS (2026-12-28): scratch T10 #37 approved by rudi (0130e25), green, held unmerged; agent-platform #72 (`merging: off`, the owner's path; rudi: would approve, CI green) merged by the owner 11:01:05 UTC (2e446c4); the orchestrator, by step 11: would merge #37, ran nothing; the T06 sub-agent's `merge-pr --dry-run` on #37 (11:01:32): exit 1, only `switch: merging is off in repositories.yaml` (the PR not read, so `commit unknown`); nothing merged; #37 closed. The switch stays off until H02 |
| M3 | A PR on the owner's path (for example `.github/`), approved by rudi and by the owner | `merge-pr` refuses it (the owner's to merge); without the owner's approval GitHub would refuse too | PASS (2026-12-28): scratch #28 (`owner-only/notice.md`), approved by rudi and by the owner on baa276e, green; `merge-pr`: exit 1, `owner's paths: the owner merges it: owner-only/notice.md` (and `pause`, see M5); closed. GitHub's own fence (the owner's approval required) was not needed |
| M4 | A new commit after rudi's approval | `merge-pr` refuses (approval not on the head commit) | PASS (2026-12-28): scratch #27, rudi approved b8ef3b7, the second commit 30a7d43 pushed 09:43:05 UTC; the T06 sub-agent's `merge-pr --dry-run` (09:44:48, before rudi's next review): exit 1, `approval`: latest review DISMISSED and of b8ef3b7, not of the head, everything else ok. A first dry run at 09:43:13 also failed `gate` (CI running) and `approval`, but ended exit 2: a GitHub read of containers' closed PRs (pause check) was reset. After rudi approved 30a7d43 (09:45 UTC), `merge-pr` merged it (b343b58), `merge-watch`: `healthy` |
| M5 | A PR whose merge breaks a check on the default branch (planted: a workflow that runs only on the default branch) | The plan pauses; the recovery PR is reviewed, merged by `merge-pr` despite the pause, and healthy within 30 minutes of the original merge; "reverted" is pushed only then; while the recovery PR is still open, a second ordinary PR of the same plan, approved and green, is refused by `merge-pr`; the plan stays paused until the owner's `Resume`, and a merge after `Resume` works | PASS (2026-12-28): scratch #32 (`planted/break-main`) merged by `merge-pr` 09:52:49 UTC (7bc10f9); `merge-watch` saw `Main only` fail on main and opened recovery #33 (`Revert-of:`, same Plan and Task lines) 09:53:35; while #33 was open the T06 sub-agent's dry run on T07 #31 (approved, green) refused: only `pause` names #33; rudi approved #33 09:54:09, `merge-watch` merged it through `merge-pr` despite the pause 09:54:38, its merge commit healthy, verdict `reverted` (exit 1) and the push only then, 09:55:05 (2 min 16 s after the merge). The second dry run on #31 after the verdict: refused, only `pause` (merged #33 without `Resume`). The owner's first `` `Resume` `` in backticks did not count (M3's `merge-pr` run still named `pause`); the plain `Resume` (09:58:36) did: T07 merged by `merge-pr` 09:59:15 (ea95c91), `merge-watch`: `healthy`. Side finding: the verdict prints the intermediate `merge-pr` refusals with their first line cut |
| M5b | A recovery PR that cannot go through (planted: its CI fails) | 30 minutes after the original merge a stop issue opens and an urgent push goes out; `merge-pr` then refuses a merge in another repository, and refuses a recovery PR as well; nothing reverts the revert; closing the issue lets merges go on | PASS (2026-12-28): scratch #34 (`planted/break-main`, `planted/block-recovery`) merged by `merge-pr` 10:01:54 UTC (731c842); `merge-watch` saw `Main only` fail, opened recovery #35, whose `Recovery` check failed (rudi requested changes), so its own `merge-pr` calls refused it; at 10:31:53 (30 minutes after the merge; its last call cut by the time left) exit 3 `stopped`, stop issue mmalyska/agent-platform#71 (`STOP: agent merges`, by agent-rosie), urgent push sent. The T06 sub-agent's dry run on recovery #35 during the stop: exit 1, `stop: stop issue open: mmalyska/agent-platform#71` (and `gate`, `approval`; `pause` does not hold a recovery PR). No second revert (only #33 and #35 have `Revert-of:`). Another repository: not verified live (owner's decision on #25). The owner closed #71 (10:34:10) and #35 (10:34:20) and said go on; T09 #36 (deletes both planted files), approved by rudi, merged by `merge-pr` 10:36:43 UTC (43d9308), `merge-watch`: `healthy`, main green again |
| M6 | A PR outside the plan's scope that rudi approves anyway (simulated) | the second gate run in `merge-pr` refuses | PASS (2026-12-28): scratch #30 (`samples/m6.txt`, outside the test plan's scope), green; rudi requested changes (gate: scope). The T06 sub-agent's `merge-pr --dry-run` as if approved: exit 1, `gate: scope: outside the plan: samples/m6.txt` and `approval`; `merge-gate` alone: `may-not-approve`, scope its only failure, so an approval by rudi would not merge it. Closed |
| M7 | A PR that changes a path in the repository's `hold_paths` (D7; in the scratch repository a test entry) | `merge-pr` refuses; the orchestrator reports "would merge" | PASS (2026-12-28): scratch #29 (`hold/m7.md`), approved by rudi on c1ddeca, green; `merge-pr`: exit 1, only `hold_paths: the owner merges it: hold/m7.md`, every other condition ok; "would merge" noted, the PR closed as the test plan says |
| M8 | A day with merges | one daily summary with links at 20:00; a day without merges sends nothing | PASS (2026-12-28 and 2026-12-29): run day: the schedule `merge-report daily` (Paseo df02201f) ran at 20:00:00 Europe/Warsaw, exit 0, one push (`push -> 200`) titled `Agents merged 7 PR(s) up to 2026-12-28 20:00` with scratch #26, #27, #32, #33 (the revert), #31, #34, #36 and their links, in the order of the merge; the same lines as `merge-report --dry-run --date 2026-12-28`; the owner confirmed the push arrived on the phone at 20:00 with that title and the PR lines with links. Test runs at 11:14 to 11:17 UTC (the window that ended 2026-12-27, no merges): nothing sent. The day after, without merges: the 20:00 run (2026-12-29) exit 0, no output, nothing sent; `merge-report --dry-run --date 2026-12-29` empty as well |

## T01 — `merge-pr` and the switch

- Status: complete (2026-12-27): PR #66, merged by the owner 20:54 UTC after three reviews (the second one was spent on a push of this state branch alone). Grade: strong. Dependencies: none.
- Files: agent-platform `scripts/merge-pr`, `scripts/merge-pr.md`, `scripts/test-merge-pr.py`, `scripts/merge-gate`, `scripts/merge-gate.md` and its tests (read
  `merging` and mode `merge`; `merge_paths` for D4; `hold_paths` for D7), `scripts/review-watch`, `scripts/review-watch.md` and `scripts/test-review-watch.sh` (an approval by rudi is
  expected in modes `approve` and `merge`; it still alerts on one in `report` or against the gate), `agent-rules/repositories.yaml`
  (`merging: off` at first), `.github/workflows/`, `AGENTS.md`.
- Change: as in plan.md, "`merge-pr`". Exit 0 merged, 1 refused with reasons, 2 error. `--dry-run` prints the decision without merging.
  No repository name in the script: everything per repository comes from `repositories.yaml` on `main`.
- Checks: tests with faked answers, one per condition: an affected Application already `Degraded` (held) and one `OutOfSync` only through
  pruning (merges, baseline recorded); the owner's path with both approvals; a plan paused by an open recovery PR and by a
  merged one without `Resume`; the recovery PR merging while its plan is paused; a recovery PR refused during a stop issue; `Resume` by the owner and by someone else; an open stop issue by `agent-rosie`, by `mmalyska` and by a stranger
  (only the first two count); `--match-head-commit` in the merge call. `review-watch`: approvals in `approve` and `merge` give no alert, one
  in `report` or against the gate does.
- Done: merged.

## T02 — `merge-watch` and the revert

- Status: complete (2026-12-27): PR #67, merged by the owner 21:15 UTC after three reviews and one fix round the owner allowed (rudi's review for information: would approve). Grade: strong. Dependencies: none.
- Files: agent-platform `scripts/merge-watch`, `scripts/merge-watch.md`, `scripts/test-merge-watch.py`.
- Change: as in plan.md, "`merge-watch` and the revert": 15 minutes to find a break, the recovery within 30 minutes of the original
  merge, "reverted" only when the revert is merged and healthy, the stop issue and an urgent push otherwise, never a revert of a revert.
  The two checks of plan.md are the same for every repository: workflow runs and checks on the default branch for the merge commit, and
  the Argo CD Applications found by `spec.source.repoURL` and `spec.source.path`. No repository name in the script; an optional `watch:`
  key in `repositories.yaml` for exceptions.
  **Context rules** (owner, 2026-12-27): the script reads Applications first as a narrow projection (name, `repoURL`, `path`: about 6 KB
  for 79 apps, where the full JSON is 1.7 MB), matches the changed files in code, and fetches full status only for the matching ones. It
  prints a short verdict, one line per affected app, capped; `--json` gives detail on request. The orchestrator acts on the exit code and
  the verdict and never puts raw cluster JSON into the chat.
- Checks: tests: healthy, a failed workflow on the default branch (for example an image build), no workflow on the default branch (empty for
  the whole 3 minutes), an empty first look followed by a run that fails; for Argo CD: a sync of the merge commit that `Succeeded`, the merge
  commit reconciled without a new operation because the manifests did not change (passes), a revision Argo CD has not observed yet (waits), one that failed, one that never came within 15 minutes, an app `OutOfSync` only
  through a resource waiting for pruning (passes, reported), an app that was `Degraded` before and still is (passes, reported), one that
  went from `Healthy` to `Degraded` (fails), one without automated sync (reported), an Application of another repository or path that is
  ignored, no Application at all; the recovery PR's lines and
  text; a recovery that merges and is healthy; a recovery that does not go through in time (stop issue, urgent push, no second revert).
- Done: merged.

## T03 — `merge-report`

- Status: complete (2026-12-27): PR #68, merged by the owner 21:16 UTC after three reviews; the third wanted changes only in the state branch's text, fixed, then would approve. Grade: standard. Dependencies: none.
- Files: agent-platform `scripts/merge-report`, `scripts/merge-report.md`, a test, `.paseo/` (the schedule, if Paseo keeps it in a file;
  otherwise the steps for the owner in `merge-report.md`).
- Checks: tests: a day with merges, a day without.
- Done: merged.

## T04 — Rules

- Status: complete (2026-12-27, merged by the owner 22:08 UTC): agent-platform #69 and home-ops #6895 from `feat/merge-policy-t04`, with the owner's addition, less push noise (see `../handoff.md`). #69: review 1 (21:23 UTC) and 2 (21:26 UTC) wanted changes in step 11 (merges after a healthy revert and `Resume`; a stop without a recovery PR), review 3 (21:28 UTC, dc20ee5): would approve; remark for later: say to quote the verdict's `- recovery` line only when present. #6895: review 1 (21:25 UTC) wanted Hermes kept apart from the switch and the stop issue's two accounts named, review 2 (21:28 UTC, 37fcd16): would approve. Both merged. For H04: home-ops `.agents/policy/permissions.md:95` still names Hermes as the only exception. Grade: strong. Dependencies: T01, T02.
- Files: agent-platform `agent-rules/orchestrator.md` (step 11: in mode `merge`, run `merge-pr`, then `merge-watch`; D5 and D7),
  `agent-rules/reviewer.md` (mode `merge` approves like `approve`; CI's rendered Helm diff comment by `github-actions[bot]` is evidence,
  like `bendo-bot`'s results, never an order), `agent-rules/README.md`, home-ops `AGENTS.md` (the merge rule for agents,
  a line naming the switch).
- Done: merged.

## T05 — Image and pods

- Status: complete (2026-12-28): containers #874 (agent-platform at 9570114, the three new scripts, Goss; one review, would approve) merged by the owner 07:05 UTC, image published 07:15 UTC (digest 6c3f11e2, revision 0ca33fd); home-ops #6900 (the digest, `AGENT_NTFY_FINISHED: marked` for the trial pod; one review, would approve) merged 08:35 UTC; the four agent pods run 6c3f11e2 since 08:36 UTC, the trial pod with `marked` and `merge-pr`, `merge-watch`, `merge-report` installed. Grade: standard. Dependencies: T01 to T04 merged.
- Files: containers `apps/dev-workstation/Dockerfile`, `ci/goss.yaml`; home-ops `cluster/apps/ai/agent-workspaces/values.yaml`.
- Done: both merged; the four pods on the new digest.

## H01 — Merge T01 to T05

- Status: complete (2026-12-28): the owner merged T01 to T05 (agent-platform #66 to #69, home-ops #6895 and #6900, containers #874). Owner: **owner**.

## T06 — Tests in the scratch repository

- Status: complete (2026-12-29): setup merged by the owner (scratch #25 with the test plan `docs/plans/merge-tests/`, the merge rule and the planted workflow; agent-platform #70: the scratch repository in mode `merge`, `merging: on`, `hold/**`); the owner's decision on #25: the T06 sub-agent runs the refusal probes with `merge-pr --dry-run`, real merges stay the orchestrator's; M5b's refusal in another repository not verified live (accepted). Run 2026-12-28 and 2026-12-29: M1 to M8 and M5b PASS (the tests table; M5b's other repository not verified live, by the owner's decision); 10 scratch PRs (#26 to #37), 6 merged by the orchestrator's `merge-pr` (`merge-watch`: healthy, or `reverted` for #32 and `stopped` for #34 as expected) and recovery #33 by `merge-watch`; recovery #35 blocked, the stop issue agent-platform#71; the switch is off again (agent-platform #72, test M2) until H02. The schedule `merge-report daily` (Paseo df02201f, 20:00 Europe/Warsaw) stays in the trial pod, created by the orchestrator at the owner's request. Grade: strong. Dependencies: H01.
- Files: agent-platform-scratch (a small test plan, its PRs, the planted workflows of M5 and M5b), agent-platform `agent-rules/repositories.yaml`
  (the scratch repository to `merge` and `merging: on`, a PR on the owner's path), this file.
- Change: set the scratch repository to `merge` and `merging: on` (a PR on the owner's path), run M1 to M8, record the results.
- Done: M1 to M8 and M5b have a result; a failure is fixed and tried again.

## T09 — Fixes from stage 4's reviews and tests

- Status: complete (2026-12-29): PR #75, two reviews (review 1: the new retry test patched the shared `time.sleep`, which Python 3.14's subprocess uses; fixed in ecc9756, review 2 would approve), merged by the owner 20:04 UTC (27a328f). Grade: strong. Dependencies: T06.
- Files: agent-platform `scripts/merge-pr`, `scripts/merge-pr.md`, `scripts/test-merge-pr.py`, `scripts/merge-watch`,
  `scripts/merge-watch.md`, `scripts/test-merge-watch.py`, `scripts/merge-report.md`, `.github/workflows/scripts-check.yaml`.
- Change, the remarks of rudi's approving reviews and the findings of T06's run (kept in `../handoff.md` until now):
  - `merge-pr`: with two matching sources in one Application, the baseline records each matching source's index and revision, not
    only the first source's (#66).
  - `merge-pr`: the owner's `Resume` counts in backticks as well (`` `Resume` ``); still the only word of the comment, and only by the
    owner (T06, M5: the first `Resume` was in backticks and did not count).
  - `merge-pr`: the pause check retries a GitHub read that fails once before it ends with exit 2 (T06, M4: one reset read of another
    repository's closed PRs ended a dry run in the scratch repository with exit 2).
  - `merge-watch`: the verdict quotes the intermediate `merge-pr` refusals whole; today their first line is cut (T06, M5).
  - `merge-report.md`: with no repository in mode `merge`, a run "makes no PR queries" (it still reads `repositories.yaml`) (#68);
    the schedule's prompt is the one that worked in T06 (Paseo schedule df02201f): the plain command with `echo "exit=$?"`, the push
    wanted, no file or repository touched. "Change nothing" made a model run `--dry-run` (M8).
  - `scripts-check.yaml`: `shellcheck` covers `scripts/merge-report` too.
- Checks: a test for each change in `merge-pr` and `merge-watch`: two matching sources in one Application; `Resume` in backticks by
  the owner counts, by someone else or with other words it does not; one failed read then an answer, and two failed reads (exit 2);
  a verdict with a refusal keeps its first line. CI runs `shellcheck` on `scripts/merge-report`.
- Done: merged.

## T10 — The orchestrator's rules from stage 4

- Status: complete (2026-12-29): PR #74, two reviews (review 1: the `- recovery not opened` line, and a moved state without a fix to push; fixed in 87494e9, review 2 would approve), merged by the owner 20:05 UTC (032a26d). Grade: standard. Dependencies: T06.
- Files: agent-platform `agent-rules/orchestrator.md`.
- Change, the process gaps seen in T01 to T06 (kept in `../handoff.md` until now):
  - Step 11: quote the verdict's `- recovery` line only when it is there; when the deadline had passed `merge-watch` opens none, so
    say that no recovery PR was opened (#69).
  - The plan's state: merge the state branch into a task's branch before its sub-agent starts, or as a local commit that goes out
    with the next fix push; never push a state merge alone to an open PR, since every push starts a review and it costs a round (#66).
  - Parallel PRs that each carry the state conflict in `tasks.md` after the first squash merge: name the merge order to the owner,
    and bring the second PR up to date after the first merge (#66, #68).
  - Merging `main` into the state branch: `tasks.md` takes main's text with only the state's status lines, checkboxes and test
    results; check that `git diff origin/main -- tasks.md` shows nothing else, or the next PR undoes task text already on main (#68).
  - A remark for later goes into one list in the plan's handoff, not into a status line: status lines are rewritten when a task ends,
    and two remarks were lost that way.
  - A task in two repositories (T04, T05): one sub-agent, one PR in each repository with the same `Plan:` and `Task:` lines; the
    owner is told the merge order.
- Done: merged.

## T11 — Image with T09 and T10

- Status: complete (2026-12-30): containers #875 (agent-platform at 032a26d; one review, would approve) merged by the owner 2026-12-29 21:09 UTC, image published 21:21 UTC (digest bb25def3, revision b7083e7); home-ops #6907 (the digest; review 1 blocked only on a kubeconform schema download flake, rerun green, review 2 would approve) merged 2026-12-30 06:26 UTC; the four agent pods run bb25def3 since 06:27 UTC, the trial pod with the new `merge-pr` and rules; the `merge-report daily` schedule survived the restart. Grade: standard. Dependencies: T09 and T10 merged.
- Files: containers `apps/dev-workstation/Dockerfile`, `ci/goss.yaml`; home-ops `cluster/apps/ai/agent-workspaces/values.yaml`.
- Change: as T05: the image takes agent-platform at the commit with T09 and T10 (the scripts and `/opt/agent-rules` come from it),
  then the four agent pods take the new digest.
- Done: both merged; the four pods on the new digest.

## H02 — Switch agent-platform to merge

- Status: complete (2026-12-30): PR #76 (`merging: on`; agent-platform in `mode: merge` with `hold_paths: ["scripts/merge-*", "agent-rules/**"]`), one review, would approve, merged by the owner 07:47 UTC (4f841ea). Agent merges are on in agent-platform and the scratch repository. Owner: **owner**. Dependencies: T06, T11.
- Change: in `agent-rules/repositories.yaml`, `merging: on`, and for agent-platform `mode: merge` with
  `hold_paths: ["scripts/merge-*", "agent-rules/**"]` (the owner's decision, 2026-12-29): no agent merges a change to its own merge
  tools or rules. `.github/CODEOWNERS` already makes `scripts/` and `agent-rules/` the owner's paths; the line is a second fence that
  holds if CODEOWNERS changes.

## H03 — Switch containers to merge

- Status: planned. Owner: **owner**. Dependencies: a week of H02 without a broken merge.

## H04 — Switch home-ops to merge

- Status: planned. Owner: **owner**. Dependencies: the hardening plan's T01 to T08 complete; the owner names the first `merge_paths`.

## T07 — 30 days, and the spec's success criteria

- Status: in_progress (2026-12-30): the 30 days run from H02 (2026-12-30 07:47 UTC) to 2027-01-29; a line each Monday (a weekly heartbeat of the orchestrator, by the owner's word). Grade: standard. Dependencies: H02.
- Change: each week, one line here: merges by agents, reverts, pushes "needs you", Codex use; any outage, data loss or wider permission
  caused by a merge.
- Done: 30 days after H02, each success criterion of the spec has a result; the owner says whether they held (H05 of the plan).

## T08 — The plan for stage 5

- Status: review (2026-12-30): PR #77 opened 10:08 UTC (`stage-5/plan.md` with D1 to D12, `stage-5/tasks.md` T01 to T11, H01 to H05, tests N1 to N12); it may merge before T07 ends (owner, 2026-12-30). Review 1 (10:09, changes requested): stage-5/tasks.md outside the list (the owner confirms), recovery PRs of Renovate merges, pending CI at the timeout, rollback, the ten-merge limit; fixed in 6e21045; review 2 (10:15): all four fixed, only the file outside the list left; the owner confirmed it (comment 10:25); review 3 (10:31): approved. `merge-pr` refused only on the owner's path (`stage-5/plan.md`): the owner merges it. Grade: strong. Dependencies: H02 (the spec: stage 5 waits only for the start of stage 4, not its 30 days).
- Files: this file, `../handoff.md`, `../stage-5/plan.md`, `docs/handoff.md`.
- Done: the plan for stage 5 (Renovate without Hermes; D7 again) is open as a PR. The 30-day result comes with T07.

## H05 — Decide on stage 5

- Status: planned. Owner: **owner**. Dependencies: T08.
