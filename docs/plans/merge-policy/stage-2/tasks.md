# Tasks: stage 2, paths and instructions

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.
This file carries the progress, so that `plan.md` needs the owner once.

- [x] T01 Paths: home-ops, with Hermes' policy
- [x] T02 Paths: agent-platform
- [x] T03 Paths: containers, claude-plugins, dotfiles
- [x] T04 Paths: github-workflows, renovate-config
- [x] T05 Paths: argocd-secret-replacer, homelab-portal, helm-charts, vintagestory-mods-downloader
- [x] H01 Merge the paths
- [x] T06 Rules, watch and attribution setting
- [x] T07 Image
- [x] T08 Pods
- [x] H02 Merge T06, T07, T08
- [x] T09 Prepare the test
- [x] H03 Run the test
- [x] T10 Results, and the plan for stage 3
- [ ] H04 Decide on stage 3

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| S1 | GitHub's check of `CODEOWNERS` on `main`, in all 11 repositories | No errors | PASS 2026-12-20: no errors in all 11; each file as merged |
| S2 | In home-ops: one PR on an owner path, one on a normal path, both approved by rudi | The first still needs the owner, the second does not | PASS 2026-12-20: #6831 (`.agents/README.md`) `REVIEW_REQUIRED`, #6832 (`docs/src/`) `APPROVED`, each with rudi's approval only. Both closed unmerged |
| S3 | A plan of four tasks in the scratch repository, whose `AGENTS.md` has no agent rules any more | The orchestrator and rudi work by the rules of the image | PASS 2026-12-20: plan `reports` in 5 minutes (22:47 to 22:52). Scratch #17 to #20, all "would merge", none merged. Two sub-agents at a time (T03, T04 started after T01, T02 were in review). State pushed at every change (6 commits on `docs/reports-state`). One finding (T04: a bad date without its text, a rule of the plan), fixed by the same sub-agent, approved in review 2. Every review for the latest commit; T03 rounds half up correctly. Heartbeat deleted at the end |
| S4 | The owner revokes `hub.execute` for 15 minutes, then grants it | One push within 10 minutes, one when it is back | PASS 2026-12-21, from the log of `review-watch`: missing seen at 09:03:48, the push at 09:08:51 (second miss), nothing at the third miss (09:13:54), "reviewer back" at 09:18:57. ntfy accepted both |
| S5 | Commits and PR texts of S3, in a pod where the setting was removed from the home volume | No AI attribution | PASS 2026-12-20 if the owner confirms the trial pod: 5 commits and 4 PR texts without attribution, all commits verified, author `agent-rosie`. (The owner first removed the setting in the rudi pod and in dev-workspace; dev-workspace was restored from the dotfiles) |
| S6 | The rudi pod restarts during a review of S3, and during a review of a PR by the owner | `review-watch` starts each again within 20 minutes. One review per commit, nobody does anything | **PASS for the owner's PR,** 2026-12-20: scratch #22 opened 23:05:46, restart 23:06:07 cut the review off (the new daemon resumed and archived it at 23:06:44), `review-watch` saw it missing 23:06:40, started it 23:16:49 (202), one `COMMENT` for the latest commit at 23:17:22. Try 1 (scratch #21): a restart before the run started only delays it (Hub keeps the event; the deployment is `Recreate`), and `review-watch` correctly started nothing. **NOT RUN for S3:** its reviews took under a minute and the plan was done. Seen: rudi heads a review of the owner's PR "Review 1 of 3", though rounds count only reviews that request changes |
| S8 | A review can never come: `review-missing` is turned off and the running review is cut off | One push to the owner that names the PR, no further attempts | PASS 2026-12-21, from the log of `review-watch` and the owner's phone (one push, 01:01 local time). Scratch #23 (commit `8e600b5`) opened 2026-12-20 23:20:08, restart 23:20:32 cut the review off, first seen 23:21:06. Seven tries from 23:31:15 to 00:01:47, each refused with 409 because the trigger is off. One push at 00:01:47 that names the PR and the 409, accepted by ntfy (200). Nothing more until 08:52, with the PR still open. #23 closed, branch kept |
| S7 | `/usage` and `/status` before and after S3, with nothing else running | Usage of one plan on both subscriptions | MEASURED 2026-12-20 (Paseo's usage view): **Claude Pro: 5-hour 33 % → 41 % (8 points), weekly 68 % → 69 % (1 point).** Codex Plus: 5-hour 1 % → 6 % (5 points for 5 reviews), weekly 8 % → 8 %. Four small tasks; Hermes shares the Codex plan, so Codex is an upper bound |

---

## T01 — Paths: home-ops, with Hermes' policy

- Status: complete: home-ops #6827, merged 2026-12-20; the owner's answers in #6828, merged the same day (three charts to the owner, `.github/mkdocs/` to rudi). Grade: strong. Dependencies: none.
- Files: `.github/CODEOWNERS`, `.agents/policy/hermes-merge-policy.md`, `docs/src/contributing/new-repository.md`.
- Change: the owner's paths of the plan. The denylist gets every path that is missing in it, for all 11 repositories, and the
  digest-only exception for github-workflows ends. The
  requirements for new repositories get the standard block instead of the one line.
- Checks: every path exists; a list of sample paths resolves to the right owner; the repository's checks; GitHub's `codeowners/errors`
  for the branch.
- Done: PR open, green. It says what Hermes no longer merges.

## T02 — Paths: agent-platform

- Status: complete: agent-platform #42, merged 2026-12-20. Grade: standard. Dependencies: none. Merged before T06.
- Files: `.github/CODEOWNERS`, `AGENTS.md` (one line: which paths are the owner's).
- Checks: as T01.

## T03 — Paths: containers, claude-plugins, dotfiles

- Status: complete: containers #859, claude-plugins #51, dotfiles #45, merged 2026-12-20. Grade: standard. Dependencies: none.
- Files: `.github/CODEOWNERS` in each. One PR per repository. containers keeps its plans in `.plans/`, so its `plan.md` and `spec.md` are there.
- Checks: as T01, and each repository's own tests.

## T04 — Paths: github-workflows, renovate-config

- Status: complete: github-workflows #57, renovate-config #6, merged 2026-12-20. Grade: standard. Dependencies: none.
- Files: `.github/CODEOWNERS`: `* @mmalyska`.
- Checks: as T01.

## T05 — Paths: the four smaller repositories

- Status: complete: argocd-secret-replacer #194, homelab-portal #162, helm-charts #2, vintagestory-mods-downloader #4, merged 2026-12-20. Grade: standard. Dependencies: none.
- Files: `.github/CODEOWNERS` with the standard block in argocd-secret-replacer, homelab-portal, helm-charts and
  vintagestory-mods-downloader.
- Checks: as T01.

## H01 — Merge the paths

- Status: complete 2026-12-20 (with home-ops #6828). Owner: **owner**. Dependencies: T01 to T05.
- Steps: merge 11 PRs: home-ops first, then the rest in any order. Nothing deploys.
- Check (agent): S1.

## T06 — Rules, watch and attribution setting

- Status: complete: agent-platform #43, merged 2026-12-20 (`7b86456f`). Besides the four rule files: `agent-rules/README.md`, and `scripts/review-watch.md` with the trigger `review-missing` for H02. Start 2 is due 15 minutes after start 1, and the push 15 minutes after the last start (at least 40 after the commit was first seen), so a late start is not followed at once by a push. Grade: strong. Dependencies: T02 merged.
- Files: agent-platform `agent-rules/*.md`, `scripts/review-watch`, `scripts/test-review-watch.sh`, `scripts/hooks/claude-code.json`,
  `scripts/hooks.md`, `docs/README.md`.
- Change: the four files of the plan, written from the scratch repository's `AGENTS.md`. The watch as in the plan: reads
  `paseo hub status --json` at `PASEO_HOST`, two misses before a push, one push per change. It finds and starts missing reviews with the times of the plan's table, and
  keeps what it has seen in a file on the home volume. The system-wide Claude Code settings also turn
  off AI attribution.
- Checks: `shellcheck`; the test with a fake `paseo` (connected, revoked, permission missing, command fails, a review running), fake answers of GitHub (reviewed, missing, draft, other author, new
  commit) and of Hub (202, 409, unreachable), and a fake ntfy; never more than two starts per commit; no repository name
  in the rules.
- Done: PR open, green.

## T07 — Image

- Status: complete: containers #860, merged 2026-12-20; image `sha256:73a479f8…`. Grade: standard. Dependencies: T06 merged.
- Files: containers `apps/dev-workstation/Dockerfile`, `ci/goss.yaml`, `README.md`.
- Change: `AGENT_PLATFORM_SHA` to the merged commit. The rules under `/opt/agent-rules/`, `review-watch` in `/usr/local/bin/`, both
  owned by root and not writable for `vscode`.
- Checks: the image's CI with new Goss checks for each file.
- Done: PR open, green on both platforms.

## T08 — Pods

- Status: complete: home-ops #6829 and #6830, merged 2026-12-20. Grade: strong. Dependencies: T07 merged and the image published.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, `cluster/apps/ai/paseo-hub/values.yaml`, `docs/src/k8s/agent-workspaces.md`,
  `docs/src/k8s/paseo-hub.md`.
- Two PRs, since a new secret of an existing workspace needs its ID in the allowlist first.
- Change: the ID in `allowedBwsRefs` (first PR). Then the new image; the container `review-watch` in the rudi pod with the secret; the start push names its pod; Hub requests 768 MiB of memory.
- Checks: `task lint:manifests` for both apps; the rendered diff changes the four workspaces and Hub, and no volume.
- Done: PR open, green. It names what restarts.

## H02 — Merge T06, T07, T08

- Status: complete 2026-12-20. Check (agent, read-only): `agent-workspaces` and `paseo-hub` Synced and Healthy at `c33505ee`; the four pods run `sha256:73a479f8…`; the start push names `mmalyska-agent-rudi`; `review-watch` logged one miss while the daemon started, then nothing (it logs only problems): daemon connected with `hub.execute`, no review missing.
- Before: in Hub, save the trigger `review-missing` (I send the text with T06), choose "Create secret", store the secret in Bitwarden
  **in the project of the cluster** as `PASEO_HUB_REVIEW_WEBHOOK_SECRET`, and send me its ID and the address Hub shows.
- Steps: in this order, each when the one before is done. T08 when no agent is working: it restarts the trial pod, the rudi
  pod, both Hermes workspaces and Hub.
- Check (agent, read-only): apps healthy, rudi's daemon connected, the rules are in the image.

## T09 — Prepare the test

- Status: complete 2026-12-20: scratch #16 merged (`04a93001`; rudi approved it on the new pod within 3 minutes), triggers saved again by the owner (`AGENTS.md`, triggers, plan `docs/plans/reports/`, `CODEOWNERS`); trial PRs #4 to #15 closed, branches kept; home-ops #6831 (owner path) and #6832 (normal path), `do-not-merge`. Their check "Enforce PR labels" fails on purpose (the label is banned), so S2 is judged by `reviewDecision`, not by `mergeStateStatus`. Grade: standard. Dependencies: H02.
- Files: all of `mmalyska/agent-platform-scratch`; two small PRs in home-ops for S2, marked `do-not-merge`.
- Change: the old trial PRs are closed, their branches stay. `AGENTS.md` keeps only what is special to the repository. The three triggers name the
  file of the image. A plan of four plain tasks.
- Checks: CI; the triggers against Hub's parser, if the owner allows that command again.

## H03 — Run the test

- Status: complete 2026-12-21. S1 to S8 have a result; the owner still confirms the condition of S5. Owner: **owner**. Dependencies: T09.
- Steps:
  1. Merge the scratch PR and save all three triggers in Hub again.
  2. S2: in the rudi pod, approve the two home-ops PRs: `gh pr review <n> --approve -R mmalyska/home-ops`. Do not merge them.
  3. S5: in the trial pod, remove `attribution` and `includeCoAuthoredBy` from `~/.claude/settings.json`.
  4. S7: send `/usage` and `/status`, then start the chat. No other Claude or Codex session until it is done.
  5. S6: restart the rudi pod when I say that a review is running.
  6. S6 and S8 with a PR of your own, as in stage 1.
  7. S4: after the plan is done, revoke `hub.execute` for 15 minutes, then grant it.

## T10 — Results, and the plan for stage 3

- Status: complete with the PR that carries this line. Grade: strong. Dependencies: H03.
- Files: this file, `../handoff.md`, `../stage-3/plan.md`, `docs/handoff.md`.
- Done: S1 to S8 have a result, and the plan for stage 3 is open as a PR: the gate script, triggers for real repositories, "would approve".

## H04 — Decide on stage 3

- Status: planned. Owner: **owner**. Dependencies: T10.
