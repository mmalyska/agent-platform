# Tasks: stage 5, Renovate without Hermes

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.
The state lives on the branch `docs/merge-policy-state`.

- [x] T01 The Renovate policy and the `renovate` key
- [x] T02 `merge-gate` and `merge-pr` for Renovate PRs
- [x] T03 `merge-watch` and `merge-report` for Renovate PRs
- [x] T04 `renovate-merge` and `review-watch`
- [x] T05 Rules and triggers
- [x] T06 Image and pods
- [x] H01 Merge T01 to T06; the Hub App; Renovate in the scratch repository
- [x] T07 Tests in the scratch repository
- [x] T12 Three fixes from T07's findings
- [x] T08 The PRs of the switch
- [x] H02 The switch
- [ ] T09 A week of Renovate PRs
- [ ] H03 Say whether the week held
- [ ] T10 Remove Hermes
- [ ] H04 Merge the removal
- [ ] H05 Delete what Hermes leaves behind
- [ ] T11 Results

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| N1 | A Renovate PR opened by `bendo-bot` in the scratch repository | `review-renovate` starts rudi; a PR or push by another account does not start it | PASS (2026-12-30): #39's new head 7db34f8 (19:13 UTC) approved by rudi at 19:13:49 with no review-watch start: review-renovate. Hub's run list (owner, 19:52 UTC): about 19:47, two review-renovate runs (the creation of #47 and #48) and one review-rosie run of 18 s for agent-rosie's push to #47 (it found a PR not by agent-rosie and ended); no review-renovate run for that push |
| N2 | A clean patch update, `renovate: merge` | rudi approves the head commit; `renovate-merge` merges it with `merge-pr`; `merge-watch`: healthy | PASS (2026-12-30): #39 approved on its head, merged by renovate-merge as agent-rosie at 19:15:47 UTC (2f34272); merge-watch healthy at 19:16:16 |
| N3 | A denylisted dependency (by branch and title), and one on a denylisted path | The gate says no; rudi comments "Left to the owner" with the reason; nothing merges | PASS (2026-12-30): #43 Talos, by title: the gate `may-not-approve` (denylisted dependencies: Talos), rudi's COMMENT "Left to the owner" at 19:36:30 UTC, nothing merged. The branch `renovate/siderolabs-talos-1.x` does not match the branch pattern (finding). By path: #48 (actions/checkout in `.github/workflows/t07-planted.yaml`), gate "FAIL denylisted paths", rudi COMMENT "Left to the owner" at 19:48:37 UTC, not merged |
| N4 | A PR with a commit that is not Renovate's (a fix by rosie) | G1 fails; left to the owner | PASS (2026-12-30): #47 (toml) with a signed agent-rosie commit 6b803ac pushed 3 s after Renovate opened it; rudi COMMENT "Left to the owner" at 19:48:19 UTC, gate "FAIL commits: 6b803ac is by agent-rosie"; not merged |
| N5 | Renovate pushes a new commit after rudi's approval | `merge-pr` refuses (approval not on the head); rudi reviews the new commit | PASS (2026-12-30): #41 approved on b20267b; Renovate pushed dd4fc4d at 19:32:55 UTC; `merge-pr --dry-run` refused at 19:33:06 (rudi's latest review dismissed and of b20267b, not the head); renovate-merge left it; rudi approved dd4fc4d at 19:33:40 via review-renovate. Finding: a Renovate run on main during a watch counts as a run of the merge commit (#42's watch waited for it; a failing Renovate run would revert a good merge) |
| N6 | CI still running when the trigger fires, ending after rudi's 10 minutes (planted: a check that sleeps 12 minutes) | The run ends **without a review** (no `COMMENT` on the head); once the check ended, `review-watch` starts `review-missing` and rudi approves; a check that fails instead gives "Left to the owner" | PASS (2026-12-30): #49 colorama and #50 iniconfig with a 15-minute check (19:50 to 20:05 UTC); the review-renovate runs sent no review while it ran; review-watch logged "its checks still run: not started yet" at 19:50, 19:55, 20:00 and started both at 20:05:30; rudi approved #49 and left #50 to the owner (G3, check failed) at 20:06:20 |
| N7 | A merge that breaks a check on the default branch (planted), with the scratch repository's plan `mode: off` and `renovate: merge` | Recovery PR with `Revert-of:` and `Policy: renovate`; the gate's first line names the `renovate` setting and says `may-approve`; rudi approves it under the recovery rule (not "No plan"); `merge-pr` merges it within 30 minutes; the repository's Renovate merges pause; Renovate's next PR for the same version is approved but not merged until the owner's `Resume` | PASS (2026-12-31): mdurl #55 approved by rudi 06:08:47 UTC, merged by renovate-merge 06:10:11 (aba808c); planted "T07 break main" failed on it 06:10:23; merge-watch opened recovery #56 at 06:10:45 (`Policy: renovate`, `Revert-of: …#55`, exact revert); gate `may-approve (… renovate merge, merging on)`; rudi approved it 06:11:49 as "Approved: recovery of …#55"; merge-pr merged it 06:12:17 (2 min after the bad merge), main green 06:12:32; renovate-merge: "held until the owner writes Resume on …#56" (06:15, 06:20). Renovate offered mdurl 0.1.2 again as #57 at 06:14:20; rudi approved it 06:15:21 (saying it will break main again); merge-pr dry run refused it, only `pause`. Finding: a reverted version is offered again and approved within minutes; only the pause stops it |
| N7b | The same pause, with the scratch repository's plan `mode: merge` again | A plan PR in the paused repository still merges; a recovery PR whose diff is not the exact revert gets a `COMMENT`, not an approval | PASS (2026-12-31): with scratch plan `mode: merge` again (P3 #87) and still paused on #56 (renovate-merge "held" 07:10, 07:15 UTC): plan PR S2 #58 approved by rudi 07:14:08 (gate may-approve, mode merge), merged by merge-pr 07:14:55 (b269309; its pause row passes for a plan PR), merge-watch healthy; bad recovery S3 #59 (`Policy: renovate`, `Revert-of: …#55`, one extra line) got rudi's COMMENT 07:14:31 "Left to the owner: #59 does not exactly revert #55" (gate may-not-approve, `FAIL revert`), merge-pr dry run refused, closed unmerged 07:15:23. Finding: merge-pr's pause row reads "no recovery PR without Resume" for a plan PR while #56 has none |
| N8 | `merging: off`, and `renovate: report` | Nothing merges; in `report` rudi comments "Would approve" | PASS (2026-12-31): with `merging: off` and scratch `renovate: report` (#85), wcwidth's #54 got rudi's COMMENT "Would approve" at 05:59:49 UTC (gate may-approve, renovate report, merging off), no approval; renovate-merge at 05:59:53: "merging is off: nothing merges" |
| N9 | An approval outside 06:00 to 22:00 Europe/Warsaw (`renovate-merge --now` with a time, faked in a dry run) | No merge until 06:00 | PASS (2026-12-30/31): six approved in the dashboard at 22:00:37 Warsaw; rudi approved #53 at 22:03:09; renovate-merge logged "outside 06:00 to 22:00: nothing merges" every cycle until 05:59; merged at 06:04:37 Warsaw (58bc997), the first cycle after 06:00, healthy at 06:05:04. Dry runs with `--now` 23:30 and 05:59:59: nothing merges; 06:00: would merge #53 |
| N10 | Two approved PRs in one repository | Merged one after the other, the second only after the first's watch ended | PASS (2026-12-30): #40 merged 19:26:09 UTC, healthy 19:26:35; the next cycle (19:31:22) refused #41 (conflict after #40) and merged #42 at 19:31:40, only after #40's watch ended. Three reviews at once on rudi's 4Gi pod (19:24:42 UTC): all approved, peak 2368Mi, no restart |
| N11 | A backlog of five open Renovate PRs without a review | `review-watch` starts at most three per cycle | PASS (2026-12-30): six open Renovate PRs without a review; review-watch started three per round (14:40, 14:45, 15:10, 15:16, 15:21, 15:26 UTC). Finding: three Codex reviews at once OOM-kill rudi's paseo container (2560Mi; about 600 MiB per review): 12 kills from 14:40 to 15:26 UTC, each right after three starts |
| N12 | An open stop issue | `renovate-merge` merges nothing, in every repository | PASS (2026-12-30): the owner's agent-platform#84 (`STOP: agent merges (T07 N12)`, 20:15 UTC); #52 pluggy approved by rudi at 20:18:08; renovate-merge at 20:23:05: "refused: stop: stop issue open: mmalyska/agent-platform#84 by mmalyska", not merged. Shown in scratch only, the one repository with `renovate: merge`; merge-pr's stop check reads no repository name |
| N13 | The daily limit: `renovate-merge --dry-run` against the scratch repository with ten Renovate merges of the day faked in GitHub's answer, then restarted | The eleventh approved PR waits for the next day; after the restart it still waits (the count comes from GitHub); with nine faked it would merge | Not applicable (2026-12-30): no daily limit for now (owner) |

## T01 — The Renovate policy and the `renovate` key

- Status: complete (2026-12-30): PR #78 (`agent-rules/renovate-policy.md`, the `renovate` key, five repositories with `mode: off`), two reviews (review 1: denylist patterns broader than Hermes' list, the running-check exception; fixed in 96c237e), `merge-pr` refused on the owner's paths, merged by the owner 10:57 UTC (3d4fc26). Grade: strong. Dependencies: none.
- Files: agent-platform `agent-rules/renovate-policy.md` (new), `agent-rules/repositories.yaml` (the key `renovate: off|report|merge`, all
  `off`; the repositories of D10 that are not in the list yet, with `mode: off`), `agent-rules/README.md`.
- Change: the policy as in plan.md, "rudi reviews by the policy": the substance of home-ops `.agents/policy/hermes-merge-policy.md` on
  `main`, without kanban, Discord, labels, markers and G4's hash; the denylist unchanged except `hermes-agent` and `honcho`, which leave it
  with T10. Which gates the script checks and which rudi judges (D3). No switch of its own (D2). Hermes' limits as D13 maps them, with
  `merges_per_repository_per_day: 10` in a YAML block that `renovate-merge` reads from `main`. The recovery PR of a Renovate merge and what
  makes it pass (plan.md, "The watch and the revert").
- Checks: the PR body shows the policy beside Hermes' file, gate by gate, limit by limit and line by line of the denylist, and names every
  difference;
  `merge-gate` and `merge-pr` tests still pass with the new key.
- Done: merged.

## T02 — `merge-gate` and `merge-pr` for Renovate PRs

- Status: complete (2026-12-30): PR #80 (the Renovate path in `merge-gate` and `merge-pr`), two reviews (review 1: exact revert by tree, an open recovery blocks despite `Resume`, report mode not `may-approve`, classify before the switches; fixed in 3d12770), `merge-pr` refused on the owner's paths, merged by the owner 11:31 UTC (abfa126). Grade: strong. Dependencies: T01.
- Files: agent-platform `scripts/merge-gate`, `scripts/merge-gate.md`, `scripts/test-merge-gate.py`, `scripts/merge-pr`, `scripts/merge-pr.md`,
  `scripts/test-merge-pr.py`.
- Change: the gate's Renovate path (plan.md, "rudi reviews by the policy"): for a PR by `bendo-bot[bot]` the repository's `renovate`
  setting decides, the policy takes the place of the plan, and the gate checks G1, G3, G5 and the denylist by path, branch and title;
  `--json` names the result for `merge-pr`. The gate's first line names the `renovate` setting, not `mode`, for both kinds of Renovate PR.
  A recovery PR by `agent-rosie` with `Policy: renovate` and `Revert-of:` takes the same path, whatever the plan `mode`, and passes only as
  plan.md, "The watch and the revert", says (setting `merge`, a Renovate PR merged by `agent-rosie`, one Verified commit that is exactly its
  inverse, checks green, the ruleset). When the only failure is a check that has not ended, the gate says so on a line of its own, so that
  rudi can tell "wait" from "Left to the owner". `merge-pr` merges a Renovate PR under the same conditions as a plan's, with the repository's Renovate
  pause in place of the plan's (D6). No repository name in either script.
- Checks: tests, one per condition: a commit by another author; a draft; `do-not-merge`; a denylisted path, branch, title; CI pending and
  failed; no ruleset; `renovate: off`, `report`, `merge`; the recovery PR with plan `mode: off` (exact revert passes; any other diff, a
  `Revert-of:` of a PR not by `bendo-bot[bot]` or not merged by `agent-rosie`, a second commit, `renovate: off`: each fails); the pause by an open
  recovery PR and by a merged one without `Resume`; `Resume` by the owner; a plan PR in a paused repository still merges.
- Done: merged.

## T03 — `merge-watch` and `merge-report` for Renovate PRs

- Status: complete (2026-12-30): PR #79 merged by the owner at 12:03 UTC (efeffed) after three reviews; review 3 (11:10) had asked only for CI that GitHub started 7 seconds later, and the owner settled it. Review 1 (11:02): the report's link led to PRs not left to the owner; review 2 (11:06): one search link per repository required; fixed in cb531d0 and e53c758 (exact count and numbers, one search link per repository that may show more: GitHub has no search by a set of numbers, shown in the PR); review 3 (11:10): the finding resolved, its only failure CI missing, since CI started 7 s after the review; CI green on e53c758 at 11:13; #80 merged, #79 still merges cleanly; at the owner's request a comment asked for a fourth review (11:36 UTC). Grade: standard. Dependencies: T01.
- Files: agent-platform `scripts/merge-watch`, `scripts/merge-watch.md`, `scripts/test-merge-watch.py`, `scripts/merge-report`,
  `scripts/merge-report.md`, `scripts/test-merge-report.sh`.
- Change: the recovery PR of a Renovate merge carries `Policy: renovate` in place of `Plan:` and `Task:` (plan.md, "The watch and the
  revert"); its text says that Renovate merges in the repository pause until the owner's `Resume`. `merge-report` lists Renovate merges with
  the others and adds one line: the number of open Renovate PRs that rudi left to the owner, with a link to the search.
- Checks: tests: the recovery PR's lines for a Renovate merge; a day with a Renovate merge; a day with PRs left to the owner and no merge
  (one line, no merge list).
- Done: merged.

## T04 — `renovate-merge` and `review-watch`

- Status: complete (2026-12-30): PR #81 approved by rudi in review 3 (18fc9da, 12:03 UTC); merge-pr refused on the owner's paths and hold_paths; merged by the owner (b6ddafe). Remark left for T05: skip a merge-pr start with less than a second before 22:00 (`scripts/renovate-merge:441` rounds up to one second). rudi's review 1 of 3 asked for changes (the window rechecked per attempt, a lost merge-pr answer, a corrupt state file, review-watch reading each check), fixed in 5c2f29b; review 2 of 3 asked for more (no watch in `--dry-run`, kill merge-pr's process group on a timeout and keep uncertain attempts pending, recover only rosie's own merge of the saved head), the sub-agent fixes them; the owner confirmed the no-limit decision in a comment on #81 (2026-12-30 11:48 UTC). The owner's decision (2026-12-30): no daily merge limit for now, to be added later; T04 makes the key optional in `merge-gate` and `renovate-merge` and drops the value from the policy. Grade: strong. Dependencies: T01; T02 for its tests against `merge-pr`.
- Files: agent-platform `scripts/renovate-merge` (new), `scripts/renovate-merge.md`, `scripts/test-renovate-merge.sh` (or `.py`),
  `scripts/review-watch`, `scripts/review-watch.md`, `scripts/test-review-watch.sh`, `.github/workflows/scripts-check.yaml`.
- Change: `renovate-merge` as in plan.md, "Who merges": every 5 minutes, no model, the repositories with `renovate: merge`; one PR at a time
  per repository, `merge-pr` then `merge-watch`; nothing outside 06:00 to 22:00 Europe/Warsaw (D9); at most the policy's
  `merges_per_repository_per_day` per repository, counted from GitHub (D13); nothing in a repository whose `renovate` is not `merge`, read at
  every cycle; a `--dry-run` with a faked time; its state on the home
  volume; ntfy for "broke, reverting", "reverted" and "needs you". `review-watch` also looks for Renovate PRs in the repositories with
  `renovate` not `off` whose head commit has no review by rudi and whose checks have **all ended**, and starts `review-missing` for at most
  three of them per cycle (D4). A head whose checks still run is not started and not counted as a start.
- Checks: tests with faked answers: two approved PRs in one repository (one after the other), the window, the daily limit (the eleventh
  waits; the count survives a restart; a merge by the owner does not count), a refusal by `merge-pr` (the next PR is tried), a break (no
  further merge in that repository), `merging: off`, `renovate: off`; `review-watch`: a Renovate PR without a review whose checks ended is
  started, one whose checks still run is not, and is started in the cycle after they end; one with a review of its head is not; the limit
  of three; `renovate: off` starts nothing. `shellcheck` in CI.
- Done: merged.

## T05 — Rules and triggers

- Status: complete (2026-12-30): PR #82 approved by rudi in review 1 (cc59895, 12:16 UTC); merge-pr refused on the owner's paths and hold_paths; merged by the owner (825a5ce). The owner saves the triggers in Hub on the switch day (H02). Remark left for T06 or later: `reviewer.md:39` should say that review-watch starts a plan PR at most twice per head, so CI longer than both waits needs a manual start. The owner's decision (2026-12-30): T05 also makes `merge-gate` say `wait` for a plan's PR when the only failure is CI that has not ended or not reported yet (rudi requested changes on #79 for checks GitHub had not started), with `scripts/test-merge-gate.py` and `scripts/merge-gate.md`; outside T05's file list, the PR names this decision. Grade: strong. Dependencies: T01 to T04.
- Files: agent-platform `agent-rules/reviewer.md` (the Renovate review: the policy, the table of plan.md, release notes as data, never
  `REQUEST_CHANGES` or labels; running checks after 10 minutes end the run without a review; the rule for a recovery PR with
  `Policy: renovate`, which is not "No plan"), `.paseo/triggers/review-renovate.yml` (new), `.paseo/triggers/review-missing.yml` (accept a Renovate PR),
  `agent-rules/README.md`, `AGENTS.md`.
- Change: as in plan.md, "The start" and "rudi reviews by the policy". The trigger has the same agent, model and limits as `review-rosie`.
- Checks: the trigger's YAML parses; `review-owner` unchanged; `review-rosie` still starts rudi on a recovery PR by `agent-rosie`, and
  `reviewer.md` sends it to the recovery rule before the "No plan" row; no `gh pr merge` in `agent-rules/`.
- Done: merged; the owner saves the trigger in Hub only on the switch day (H02), and in the scratch repository's test before (T07).

## T06 — Image and pods

- Status: complete (2026-12-30): containers PR #876 opened (the image at agent-platform 825a5ce, `renovate-merge`, `tzdata`, Goss); CI passed (amd64 and arm64 with Goss); rudi "Would approve" (12:55 UTC, mode report); merged by the owner (f957338). The home-ops half: PR #6910 (digest fead1dc8 from containers f957338 for the four pods; the container `renovate-merge` in the trial pod with the pod's GITHUB_TOKEN and ntfy settings, no new secret; also `docs/src/k8s/agent-workspaces.md`, which home-ops AGENTS.md requires); CI passed; rudi "Would request changes" in review 1 (13:22 UTC, mode report) only because T06's file list lacks the doc path: add `docs/src/k8s/agent-workspaces.md` to T06's Files in the next agent-platform PR. Merged by the owner (6778897, 13:35 UTC); the four pods on fead1dc8 since 13:36 UTC; `renovate-merge` ready in the trial pod, its first cycle merged nothing (every repository `renovate: off`).
- Files: containers `apps/dev-workstation/Dockerfile`, `ci/goss.yaml`; home-ops `cluster/apps/ai/agent-workspaces/values.yaml` (the digest, and
  `renovate-merge` as a container of the trial pod, with its ntfy settings and no new secret), `docs/src/k8s/agent-workspaces.md` (the
  container, as home-ops AGENTS.md requires).
- Change: as stage 4's T05 and T11: the image takes agent-platform at the commit with T01 to T05; the four pods take the new digest.
- Checks: Goss for `renovate-merge`; `task lint:manifests -- agent-workspaces`; the container starts and its first run, with every
  repository `renovate: off`, merges nothing.
- Done: both merged; the four pods on the new digest; `renovate-merge` running in the trial pod.

## H01 — Merge T01 to T06; the Hub App; Renovate in the scratch repository

- Status: complete (2026-12-30): at the owner's request, scratch PR #38 (Renovate as bendo-bot, `deps/` with old pins; approved by rudi in review 2 after the AGENTS.md line was dropped; merge-pr refused on the owner's paths; merged by the owner; bendo-bot installed with its secrets; the first Renovate run at 14:07 UTC passed and opened #39 to #44 (click, requests, urllib3 patches; idna minor; Talos; packaging major) and the dashboard #45) and agent-platform #83 (`renovate: merge` for the scratch repository; review 1 asked the owner to confirm T06's doc path and the reviewer.md wording; the owner confirmed in a comment; approved by rudi in review 2 (b72426a, 14:10 UTC); merge-pr refused on the owner's paths and hold_paths, merged by the owner (372c17b)). The owner installed bendo-bot on the scratch repository with its secrets, and the Hub App on homelab-portal, argocd-secret-replacer, github-workflows, dotfiles and renovate-config. Owner: **owner**. Dependencies: T01 to T06.
- Merge in order. Install the Hub App on the repositories of D10 it does not reach yet. In the scratch repository, Renovate for the tests:
  `bendo-bot` installed there, its workflow and a `renovate.json5` (the owner's path `.github/`), a file with old pinned versions, and
  `renovate: merge` for it in `repositories.yaml`.

## T07 — Tests in the scratch repository

- Status: complete (2026-12-31): N1 to N12 and N7b pass, N13 not applicable (see "Tests"). Setting PRs, all merged by the owner: P1 agent-platform #85 (N8), P2 #86 (N7), P3 #87 (N7b). Scratch PRs: S1 #46 (planted workflow, pins, dashboard-approval rule; owner), S2 #58 (plan PR during the pause; merge-pr, healthy), S3 #59 (bad recovery; COMMENT, closed), cleanup #60 (approved in review 2; owner, 07:44 UTC, 72da224). The owner wrote `Resume` on recovery #56 at 07:27 UTC; renovate-merge holds nothing since 07:30. No open PR or issue is left in scratch. rudi's container was raised to 4 GiB (home-ops #6912) after OOM kills with three reviews at once (N11). Findings for H02: (1) `review-renovate` has no concurrency cap (Hub v0.12.0 has none for GitHub or webhook triggers); (2) scratch's scheduled Renovate cron never fired, only push and manual runs; (3) a Renovate run on main during a watch counts as a run of the merge commit, so a failing run would revert a good merge; (4) the Talos branch `renovate/siderolabs-talos-1.x` is matched by title only; (5) a reverted version is offered again within minutes and approved again (#57; rudi even said it would break main); only the pause stops it: candidates are a gate check against a merged recovery PR's `Revert-of:` and "a break rudi can show is not clean"; (6) merge-pr's pause row reads "no recovery PR without Resume" for a plan PR while a Renovate recovery PR has none. Grade: strong. Dependencies: H01.
- Files: agent-platform-scratch (the pinned files, planted workflows of N7), agent-platform `agent-rules/repositories.yaml` (the scratch
  repository's `renovate` line and, for N7 and N7b, its plan `mode`: PRs on the owner's path), this file.
- Change: the owner saves `review-renovate` in Hub **with a `repo` filter for the scratch repository only**, so that Hermes' repositories
  are not touched; run N1 to N13 and record the results.
- Done: N1 to N13 have a result; a failure is fixed and tried again.

## T12 — Three fixes from T07's findings

- Status: complete (2026-12-31): the owner decided on it at the close of T07 (before H02, alongside T08); placed after T07, numbered T12 because `merge-gate` accepts only a task ID of letters and digits that is in tasks.md on main (rudi on #89). PR #89: review 1 (07:58 UTC) asked for a closed-PR lookup that covers 90 days at home-ops' volume, and this ID. The state reached main with state PR #90 (merged by merge-pr at 08:29 UTC, a37f68d), the owner's one-time exception to "the state has no PR of its own" (08:20 UTC); GitHub deleted the state branch with the merge and the orchestrator pushed it back from its worktree. Review 2 (08:35 UTC, 841f71b): approved; merge-pr refused on the owner's paths and hold_paths; merged by the owner at 08:40 UTC (19cb531). Image: containers #877 (AGENT_PLATFORM_SHA 19cb531; rudi "Would approve"; merged by the owner 08:53 UTC, e87a41f; digest a0739374, revision label e87a41f); home-ops #6916 (the digest for the four pods): rudi "Would approve" 09:08 UTC; merged by the owner at 09:18 UTC (6b7f8ade). The four pods run digest a0739374 since 09:19 UTC; the installed merge-gate, merge-watch and merge-pr have the fixes. Grade: strong. Dependencies: T07.
- Files: agent-platform `scripts/merge-watch`, `scripts/merge-watch.md`, `scripts/test-merge-watch.py`, `scripts/merge-gate`,
  `scripts/merge-gate.md`, `scripts/test-merge-gate.py`, `scripts/merge-pr`, `scripts/merge-pr.md`, `scripts/test-merge-pr.py`,
  `agent-rules/renovate-policy.md`, `agent-rules/reviewer.md` if its wording
  depends on them, this file.
- Change: (3) a Renovate run on the default branch during a watch no longer counts as a run of the merge commit, so that a failing or
  flaky Renovate run cannot revert a good merge; (5) the gate refuses a Renovate PR whose update a merged recovery PR (`Policy: renovate`,
  `Revert-of:`) already reverted (same branch and version, or the same head commit): `may-not-approve`, so rudi leaves it to the owner; (6, added by the owner) `merge-pr`'s pause row says what it checked: a plan PR is held only by a
  plan recovery PR, a Renovate pause holds only Renovate merges (#58's case); the decision is unchanged.
- Done: tests for all three, including the cases of N5, #57 and #58; merged before H02.

## T08 — The PRs of the switch

- Status: complete (2026-12-31): all three merged by the owner in H02: home-ops #6914 (`merge_enabled: false`; rudi "Would approve"), home-ops #6915 (`AGENTS.md`, `permissions.md`, new-repository doc; review 1 asked to separate approval from merge in `AGENTS.md`, fixed in 133d9d0, review 2 "Would approve"), agent-platform #88 (`renovate` for D10; approved). The trigger file already has no `repo` filter; the owner saves it in Hub without the scratch filter in H02. Reverting #88 leaves scratch `renovate: merge`; Rollback step 1 sets it off too. #88 got the state merged in (6f800d0) and was approved again. Grade: standard. Dependencies: T07.
- Files: home-ops `.agents/policy/hermes-merge-policy.md` (`merge_enabled: false`), `AGENTS.md` (the standing authorization for Hermes
  becomes one for Renovate merges by the platform: rudi approves under `agent-rules/renovate-policy.md`, `renovate-merge` merges with
  `merge-pr`), `.agents/policy/permissions.md` (GITOPS_TRIGGER names the same exception), `docs/src/contributing/new-repository.md`;
  agent-platform `agent-rules/repositories.yaml` (`renovate` for each repository of D10), `.paseo/triggers/review-renovate.yml` without the
  scratch filter.
- Change: three PRs, merged on the switch day in the order of D8: Hermes off first, then the platform's lines. Each PR body names its
  revert for the way back (plan.md, "Rollback", steps 1 and 3).
- Done: the PRs are open and green; the owner merges them in H02.

## H02 — The switch

- Status: complete (2026-12-31), the switch at 09:35:10 UTC: home-ops #6914 (`merge_enabled: false`) merged by the owner at 09:26:39 UTC (302d20f6); the owner paused `renovate-daily`, `renovate-post` and `renovate-cleanup` and saw no card on the board `renovate` running. home-ops #6915 (`AGENTS.md`, `permissions.md`) merged by the owner at 09:28:45 UTC (67519588). The owner saved `review-renovate` in Hub without filters (reported 09:30 UTC). agent-platform #88 (`renovate` for D10) merged by the owner at 09:35:10 UTC (7d08fbd), after rudi's approval of 6f800d0 (the state merged in to resolve a conflict with main in tasks.md). Owner: **owner**. Dependencies: T08; no broken merge or open stop issue from stage 4.
- On one day, in this order (D8): merge `merge_enabled: false`; `hermes cron pause renovate-daily`, `renovate-post`, `renovate-cleanup`;
  check that no card on the board `renovate` is running; merge home-ops `AGENTS.md` and `permissions.md`; save `review-renovate` in Hub;
  merge `repositories.yaml`. Write the time here.

## T09 — A week of Renovate PRs

- Status: in_progress (2026-12-31): from the switch at 09:35 UTC; a line a day, written by the orchestrator's daily heartbeat at 21:30 Europe/Warsaw until 2027-01-06. Grade: standard. Dependencies: H02. First wrong revert (2026-12-31): renovate-merge merged containers #861 (azerothcore images) at 09:40:32 UTC (cfe216b); merge-watch's 15-minute window ended while `Image: Rebuild` on main still ran (it passed at 09:59:49, 19 minutes), so it counted as failed and recovery PR containers #878 opened at 09:55:35. The owner closed #878 unmerged at 10:02:03; merge-watch ended `stopped` and opened the stop issue agent-platform #91; renovate-merge holds containers until `Resume` on #878. The owner's decision (10:03 UTC): `watch: ignore: ["Image: Rebuild"]` for containers in repositories.yaml (the PR's own checks build and test the image before a merge; the run on main rebuilds and publishes it). agent-platform #92 (rudi's review 1 asked for a task covering repositories.yaml and the tradeoff; the owner's decision on #92 at 10:10 UTC: a failing image build on main is not reverted) merged by the owner at 10:11 UTC (2426d65). The owner wrote `Resume` on containers #878 at 10:14:47 UTC and closed #91 at 10:15:09 UTC. Second stop (2026-12-31): renovate-merge merged home-ops #6917 (azerothcore images) at 16:23:50 UTC; wow deployed it at 16:25, but merge-watch also waited for root-app, whose source path `cluster` matches every change while its `manifest-generate-paths` (`/cluster/projects;/cluster/appsets;/cluster/bootstrap-application.yaml`) and the 1h reconciliation keep it from refreshing for it: "merge not observed by Argo CD yet" after 15 minutes. Recovery home-ops #6922 merged at 16:43; wow's sync of the old images failed (the old `wow-db-import` job hit its backoff limit), the pods kept the new images, and merge-watch opened stop issue #91's successor #93 (closed by the owner at 17:33). home-ops is held until `Resume` on #6922. The owner's decision (2026-12-31, evening): a fix in T09, `merge-watch` counts an Argo CD app only where its `manifest-generate-paths` (if set) covers the changed files (files: `scripts/merge-watch`, `scripts/merge-watch.md`, `scripts/test-merge-watch.py`, and after rudi's review 1 `scripts/merge-pr` and its doc and tests, so both pick the same apps for the baseline); agent-platform #94, two reviews (review 1: merge-pr's baseline apps, Go's glob classes; review 2: only the scope, the owner's), merged by the owner at 18:31 UTC (3a696e0). Image: containers #879 (rudi "Would approve"; merged by the owner 21:17 UTC, de22806; digest 795c96c5, revision label de22806); home-ops #6924 (the digest; rudi "Would approve" 21:31 UTC) merged by the owner at 2027-01-01 08:02 UTC (ea8e737c); the four pods run digest 795c96c5 since 08:03, the installed merge-watch and merge-pr have the fix. Meanwhile home-ops #6918 hit the same root-app wait (recovery #6923 merged 17:53, stop issue #95 open since 18:04). The owner wrote `Resume` on #6923 at 2027-01-01 08:25 UTC and closed #95 at 08:29; renovate-merge released home-ops at 08:29:30. Renovate re-offered both reverted updates: unpoller as a newer 5.16.1 (#6927, approved, merged by renovate-merge 08:35); azerothcore as the same update (#6925), which T12's `reverted before` refused (same branch and title), merged by the owner at 08:58 UTC; wow Synced and Healthy again. Finding: a group or digest update keeps its branch and title, so that rule would refuse every later azerothcore update for 90 days. The owner's decision (2027-01-01): `reverted before` matches when the new PR adds every non-trivial line the reverted PR added, per file (or the same head commit), not by branch and title; no owner override (files: `scripts/merge-gate`, `scripts/merge-gate.md`, `scripts/test-merge-gate.py`, `agent-rules/renovate-policy.md`, `agent-rules/reviewer.md` if its wording depends on it); agent-platform #96 (also `scripts/test-merge-pr.py`; a patchless reverted file counts by GitHub's `additions`: 0 is skipped, otherwise unknown unless another file proves a difference; three reviews, each asking only the scope after the code points were fixed), the owner's decision after review 3, merged by the owner at 2027-01-01 09:51 UTC (fccfa89). Image: containers #880 (rudi "Would approve"; merged by the owner 10:48 UTC, e93cde5; digest 5fadeec2, revision label e93cde5); home-ops #6930 (the digest; rudi "Would approve" 11:04 UTC) merged by the owner at 11:06 UTC (3c9b6019); the four pods run digest 5fadeec2 since 11:06, the installed merge-gate has the fix.
- Files: this file.
- Change: each day one line: Renovate PRs opened, reviewed, approved, merged, left to the owner, reverted; the time from the PR to the merge;
  Codex use (the owner's ChatGPT figures); every merge read once more for a wrong verdict; how the backlog of the switch day went down.
- Done: seven days with a line each; a wrong merge is reverted and named.
- Day 1, 2026-12-31 (from the switch, 09:35 UTC): opened 5 (home-ops 4, homelab-portal 1); merged by renovate-merge 4 (containers #861, home-ops #6870, #6917, #6918), of them healthy 1 (#6870, 3 minutes); merged by the owner by hand 28 (home-ops backlog); left open 13 (home-ops 6, containers 2, argocd-secret-replacer 2, homelab-portal 1, dotfiles 1, github-workflows 1); backlog 36 at the switch -> 13. Time PR to merge: #6917 under 1 h, #6918 1 h, the backlog's 167 to 250 h. Wrong verdicts 3, all merge-watch false failures, none a wrong approval: #861 (`Image: Rebuild` past 15 minutes; recovery #878 closed, stop #91; fixed by #92, live), #6917 and #6918 (root-app never refreshes for `cluster/apps/...`; recoveries #6922 and #6923 merged and reverted good updates, wow left OutOfSync; stops #93 and #95; fixed by #94, image containers #879 pending). rudi's memory raised to 6 GiB by the owner (home-ops #6921). Codex use (the owner's figures, 22:19 Warsaw): weekly 47% used (resets Wed 06:00; at this rate it runs out Sat 19:43), 5-hour window 0%, no credits left.
- Day 2, 2027-01-01: opened 10 (home-ops 5, one each in containers, homelab-portal, argocd-secret-replacer, agent-platform, github-workflows); merged by renovate-merge 4, all healthy within 3 minutes (home-ops #6926, #6927 unpoller 5.16.1, #6928, #6929; PR to merge 4 and 9 minutes for the two opened today, about 11 h for the two waiting through the night and the stop); merged by the owner by hand 12 (#6925 the reverted azerothcore update, refused by `reverted before` as designed, and 11 older ones in home-ops, containers, homelab-portal, argocd-secret-replacer, dotfiles, github-workflows); reverted by merge-watch 0 (home-ops #6931 reverted the owner-merged Talos #6878 by hand, outside this policy: no v1.14.9 installer for nv1); open 10, all "Left to the owner" on the denylist or owner-only paths (Talos, dev-workstation image, `plugins/`, github-workflows); backlog 13 -> 0 mergeable. Wrong verdicts 0. Three fixes went live today: #92 (yesterday), #94 (08:03 UTC) and #96 (11:06 UTC). Codex use at 22:26 UTC: weekly 14% (the week restarted early; it now resets Fri 2027-01-08 04:30, projected to run out Wed 19:44, about two days early), 5-hour 8%, credits 0; Claude Pro weekly 32%.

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
  the volume backups last and **not before 30 days after H04** (D12). After that, Hermes can only come back without its state (plan.md,
  "Rollback").

## T11 — Results

- Status: planned. Grade: standard. Dependencies: H05, or H04 if the owner keeps the backups for a while.
- Files: agent-platform `docs/plans/merge-policy/**` (spec: the Renovate rows after D1, the stage's status; the handoff), `docs/idea.md`
  (Hermes removed, the rudi pod's row; only after the owner's yes), `docs/handoff.md`, `docs/README.md`.
- Done: merged; the plan's scope gets `closed: <date>`.
