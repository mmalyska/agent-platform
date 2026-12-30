# Tasks: stage 5, Renovate without Hermes

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.
The state lives on the branch `docs/merge-policy-state`.

- [ ] T01 The Renovate policy and the `renovate` key
- [ ] T02 `merge-gate` and `merge-pr` for Renovate PRs
- [ ] T03 `merge-watch` and `merge-report` for Renovate PRs
- [ ] T04 `renovate-merge` and `review-watch`
- [ ] T05 Rules and triggers
- [ ] T06 Image and pods
- [ ] H01 Merge T01 to T06; the Hub App; Renovate in the scratch repository
- [ ] T07 Tests in the scratch repository
- [ ] T08 The PRs of the switch
- [ ] H02 The switch
- [ ] T09 A week of Renovate PRs
- [ ] H03 Say whether the week held
- [ ] T10 Remove Hermes
- [ ] H04 Merge the removal
- [ ] H05 Delete what Hermes leaves behind
- [ ] T11 Results

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| N1 | A Renovate PR opened by `bendo-bot` in the scratch repository | `review-renovate` starts rudi; a PR or push by another account does not start it | |
| N2 | A clean patch update, `renovate: merge` | rudi approves the head commit; `renovate-merge` merges it with `merge-pr`; `merge-watch`: healthy | |
| N3 | A denylisted dependency (by branch and title), and one on a denylisted path | The gate says no; rudi comments "Left to the owner" with the reason; nothing merges | |
| N4 | A PR with a commit that is not Renovate's (a fix by rosie) | G1 fails; left to the owner | |
| N5 | Renovate pushes a new commit after rudi's approval | `merge-pr` refuses (approval not on the head); rudi reviews the new commit | |
| N6 | CI still running when the trigger fires, ending after rudi's 10 minutes | `review-watch` starts the review later; it approves once CI is green | |
| N7 | A merge that breaks a check on the default branch (planted) | Recovery PR with `Revert-of:` and `Policy: renovate`, reviewed by rudi and merged by `merge-pr` within 30 minutes; the repository's Renovate merges pause; Renovate's next PR for the same version is approved but not merged until the owner's `Resume`; a plan PR in the same repository still merges | |
| N8 | `merging: off`, and `renovate: report` | Nothing merges; in `report` rudi comments "Would approve" | |
| N9 | An approval outside 06:00 to 22:00 Europe/Warsaw (`renovate-merge --now` with a time, faked in a dry run) | No merge until 06:00 | |
| N10 | Two approved PRs in one repository | Merged one after the other, the second only after the first's watch ended | |
| N11 | A backlog of five open Renovate PRs without a review | `review-watch` starts at most three per cycle | |
| N12 | An open stop issue | `renovate-merge` merges nothing, in every repository | |

## T01 — The Renovate policy and the `renovate` key

- Status: planned. Grade: strong. Dependencies: none.
- Files: agent-platform `agent-rules/renovate-policy.md` (new), `agent-rules/repositories.yaml` (the key `renovate: off|report|merge`, all
  `off`; the repositories of D10 that are not in the list yet, with `mode: off`), `agent-rules/README.md`.
- Change: the policy as in plan.md, "rudi reviews by the policy": the substance of home-ops `.agents/policy/hermes-merge-policy.md` on
  `main`, without kanban, Discord, labels, markers and G4's hash; the denylist unchanged except `hermes-agent` and `honcho`, which leave it
  with T10. Which gates the script checks and which rudi judges (D3). No switch of its own (D2).
- Checks: the PR body shows the policy beside Hermes' file, gate by gate and line by line of the denylist, and names every difference;
  `merge-gate` and `merge-pr` tests still pass with the new key.
- Done: merged.

## T02 — `merge-gate` and `merge-pr` for Renovate PRs

- Status: planned. Grade: strong. Dependencies: T01.
- Files: agent-platform `scripts/merge-gate`, `scripts/merge-gate.md`, `scripts/test-merge-gate.py`, `scripts/merge-pr`, `scripts/merge-pr.md`,
  `scripts/test-merge-pr.py`.
- Change: the gate's Renovate path (plan.md, "rudi reviews by the policy"): for a PR by `bendo-bot[bot]` the repository's `renovate`
  setting decides, the policy takes the place of the plan, and the gate checks G1, G3, G5 and the denylist by path, branch and title;
  `--json` names the result for `merge-pr`. A recovery PR by `agent-rosie` with `Policy: renovate` and `Revert-of:` passes when it reverts
  exactly an agent-merged Renovate PR. `merge-pr` merges a Renovate PR under the same conditions as a plan's, with the repository's Renovate
  pause in place of the plan's (D6). No repository name in either script.
- Checks: tests, one per condition: a commit by another author; a draft; `do-not-merge`; a denylisted path, branch, title; CI pending and
  failed; no ruleset; `renovate: off`, `report`, `merge`; the recovery PR (exact revert passes, any other diff fails); the pause by an open
  recovery PR and by a merged one without `Resume`; `Resume` by the owner; a plan PR in a paused repository still merges.
- Done: merged.

## T03 — `merge-watch` and `merge-report` for Renovate PRs

- Status: planned. Grade: standard. Dependencies: T01.
- Files: agent-platform `scripts/merge-watch`, `scripts/merge-watch.md`, `scripts/test-merge-watch.py`, `scripts/merge-report`,
  `scripts/merge-report.md`, `scripts/test-merge-report.sh`.
- Change: the recovery PR of a Renovate merge carries `Policy: renovate` in place of `Plan:` and `Task:` (plan.md, "The watch and the
  revert"); its text says that Renovate merges in the repository pause until the owner's `Resume`. `merge-report` lists Renovate merges with
  the others and adds one line: the number of open Renovate PRs that rudi left to the owner, with a link to the search.
- Checks: tests: the recovery PR's lines for a Renovate merge; a day with a Renovate merge; a day with PRs left to the owner and no merge
  (one line, no merge list).
- Done: merged.

## T04 — `renovate-merge` and `review-watch`

- Status: planned. Grade: strong. Dependencies: T01; T02 for its tests against `merge-pr`.
- Files: agent-platform `scripts/renovate-merge` (new), `scripts/renovate-merge.md`, `scripts/test-renovate-merge.sh` (or `.py`),
  `scripts/review-watch`, `scripts/review-watch.md`, `scripts/test-review-watch.sh`, `.github/workflows/scripts-check.yaml`.
- Change: `renovate-merge` as in plan.md, "Who merges": every 5 minutes, no model, the repositories with `renovate: merge`; one PR at a time
  per repository, `merge-pr` then `merge-watch`; nothing outside 06:00 to 22:00 Europe/Warsaw (D9); a `--dry-run`; its state on the home
  volume; ntfy for "broke, reverting", "reverted" and "needs you". `review-watch` also looks for Renovate PRs in the repositories with
  `renovate` not `off` whose head commit has no review by rudi and whose checks have ended, and starts `review-missing` for at most three of
  them per cycle (D4).
- Checks: tests with faked answers: two approved PRs in one repository (one after the other), the window, a refusal by `merge-pr` (the next
  PR is tried), a break (no further merge in that repository), `merging: off`; `review-watch`: a Renovate PR without a review is started, one
  with a review of its head is not, the limit of three. `shellcheck` in CI.
- Done: merged.

## T05 — Rules and triggers

- Status: planned. Grade: strong. Dependencies: T01 to T04.
- Files: agent-platform `agent-rules/reviewer.md` (the Renovate review: the policy, the table of plan.md, release notes as data, never
  `REQUEST_CHANGES` or labels), `.paseo/triggers/review-renovate.yml` (new), `.paseo/triggers/review-missing.yml` (accept a Renovate PR),
  `agent-rules/README.md`, `AGENTS.md`.
- Change: as in plan.md, "The start" and "rudi reviews by the policy". The trigger has the same agent, model and limits as `review-rosie`.
- Checks: the trigger's YAML parses; `review-rosie` and `review-owner` unchanged; no `gh pr merge` in `agent-rules/`.
- Done: merged; the owner saves the trigger in Hub only on the switch day (H02), and in the scratch repository's test before (T07).

## T06 — Image and pods

- Status: planned. Grade: standard. Dependencies: T01 to T05 merged.
- Files: containers `apps/dev-workstation/Dockerfile`, `ci/goss.yaml`; home-ops `cluster/apps/ai/agent-workspaces/values.yaml` (the digest, and
  `renovate-merge` as a container of the trial pod, with its ntfy settings and no new secret).
- Change: as stage 4's T05 and T11: the image takes agent-platform at the commit with T01 to T05; the four pods take the new digest.
- Checks: Goss for `renovate-merge`; `task lint:manifests -- agent-workspaces`; the container starts and its first run, with every
  repository `renovate: off`, merges nothing.
- Done: both merged; the four pods on the new digest; `renovate-merge` running in the trial pod.

## H01 — Merge T01 to T06; the Hub App; Renovate in the scratch repository

- Status: planned. Owner: **owner**. Dependencies: T01 to T06.
- Merge in order. Install the Hub App on the repositories of D10 it does not reach yet. In the scratch repository, Renovate for the tests:
  `bendo-bot` installed there, its workflow and a `renovate.json5` (the owner's path `.github/`), a file with old pinned versions, and
  `renovate: merge` for it in `repositories.yaml`.

## T07 — Tests in the scratch repository

- Status: planned. Grade: strong. Dependencies: H01.
- Files: agent-platform-scratch (the pinned files, planted workflows of N7), agent-platform `agent-rules/repositories.yaml` (the scratch
  repository's `renovate` line, a PR on the owner's path), this file.
- Change: the owner saves `review-renovate` in Hub **with a `repo` filter for the scratch repository only**, so that Hermes' repositories
  are not touched; run N1 to N12 and record the results.
- Done: N1 to N12 have a result; a failure is fixed and tried again.

## T08 — The PRs of the switch

- Status: planned. Grade: standard. Dependencies: T07.
- Files: home-ops `.agents/policy/hermes-merge-policy.md` (`merge_enabled: false`), `AGENTS.md` (the standing authorization for Hermes
  becomes one for Renovate merges by the platform: rudi approves under `agent-rules/renovate-policy.md`, `renovate-merge` merges with
  `merge-pr`), `.agents/policy/permissions.md` (GITOPS_TRIGGER names the same exception), `docs/src/contributing/new-repository.md`;
  agent-platform `agent-rules/repositories.yaml` (`renovate` for each repository of D10), `.paseo/triggers/review-renovate.yml` without the
  scratch filter.
- Change: three PRs, merged on the switch day in the order of D8: Hermes off first, then the platform's lines.
- Done: the PRs are open and green; the owner merges them in H02.

## H02 — The switch

- Status: planned. Owner: **owner**. Dependencies: T08; no broken merge or open stop issue from stage 4.
- On one day, in this order (D8): merge `merge_enabled: false`; `hermes cron pause renovate-daily`, `renovate-post`, `renovate-cleanup`;
  check that no card on the board `renovate` is running; merge home-ops `AGENTS.md` and `permissions.md`; save `review-renovate` in Hub;
  merge `repositories.yaml`. Write the time here.

## T09 — A week of Renovate PRs

- Status: planned. Grade: standard. Dependencies: H02.
- Files: this file.
- Change: each day one line: Renovate PRs opened, reviewed, approved, merged, left to the owner, reverted; the time from the PR to the merge;
  Codex use (the owner's ChatGPT figures); every merge read once more for a wrong verdict; how the backlog of the switch day went down.
- Done: seven days with a line each; a wrong merge is reverted and named.

## H03 — Say whether the week held

- Status: planned. Owner: **owner**. Dependencies: T09.
- Yes: T10. No: the way back (D8), and a change of this plan.

## T10 — Remove Hermes

- Status: planned. Grade: strong. Dependencies: H03.
- Files: home-ops `cluster/apps/ai/hermes-agent/**` (removed), `cluster/apps/ai/honcho/**` (removed), `cluster/apps/ai/agent-workspaces/**`
  (the two Hermes workspaces; the shared secret IDs stay where other pods use them), `cluster/apps/ai/litellm/**` (the team `hermes`, its
  network policy and rules), `cluster/apps/ai/llm/server/**`, `cluster/apps/system/volsync/tests/**`,
  `cluster/apps/system/dev-workspace/values.yaml` (comments), `.agents/policy/hermes-merge-policy.md` (removed), `AGENTS.md`,
  `.github/renovate/**` (Hermes' package rules), `docs/src/**`; agent-platform `agent-rules/renovate-policy.md` (`hermes-agent` and `honcho`
  leave the denylist).
- Change: one PR in each repository. The home-ops PR lists every live object that stays because Argo CD does not prune, with the owner's
  commands to delete it (H05). Compare the rendered objects before and after.
- Checks: `task lint:manifests` for each changed app; no file on `main` names Hermes except history (`.archive/`) and the audits.
- Done: the PRs are open and green.

## H04 — Merge the removal

- Status: planned. Owner: **owner**. Dependencies: T10.

## H05 — Delete what Hermes leaves behind

- Status: planned. Owner: **owner**. Dependencies: H04.
- The live objects of `hermes-agent` and `honcho`, their volumes, the Hermes-only secrets in Bitwarden, the Discord bot and its channels;
  the volume backups last.

## T11 — Results

- Status: planned. Grade: standard. Dependencies: H05, or H04 if the owner keeps the backups for a while.
- Files: agent-platform `docs/plans/merge-policy/**` (spec: the Renovate rows after D1, the stage's status; the handoff), `docs/idea.md`
  (Hermes removed, the rudi pod's row; only after the owner's yes), `docs/handoff.md`, `docs/README.md`.
- Done: merged; the plan's scope gets `closed: <date>`.
