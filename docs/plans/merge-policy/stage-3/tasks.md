# Tasks: stage 3, real repositories, merging switched off

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.
This file carries the progress, so that `plan.md` needs the owner once.

- [x] T01 The gate
- [x] T02 `review-watch`: times, repositories, approvals
- [x] T03 Rules, list of repositories, triggers
- [x] T04 Image
- [x] T05 Pods and `AGENTS.md`
- [x] H01 Merge T01 to T05
- [x] H02 Triggers and the App
- [x] T06 Planted mistakes
- [x] T07 The real plan
- [x] T09 Fewer pushes, and cluster access for the trial pod
- [x] T10 Image with the fixes from H03
- [x] H03 Carry it out
- [x] T08 Results, and the plan for stage 4
- [x] H04 Decide on stage 4

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| G1 | The gate over the PRs of stage 2, from dev-workspace, read-only | The verdict matches the facts for each PR; PRs older than the line `Plan:` fail only for that | PASS 2026-12-21, 16 PRs (agent-platform #42 to #44, containers #859, #860, home-ops #6817, #6819, #6827 to #6832, scratch #17, #19, #22). As they are: no plan line, and the merged ones are not open. With the plan lines added in memory: scratch #17 and #19 `may-approve`; home-ops #6817 and #6831 outside their plan, both true; #6831 and #6832 also for the label and its failed check; #22 is the owner's and unsigned. No other failure |
| G2 | The first PR by rosie in each of the three repositories | One review within minutes, as `COMMENT`, with the gate's result; never `APPROVE` | PASS 2026-12-21 for agent-platform (#46, 59 s after it was opened) and home-ops (#6842). containers: GitHub's App did not have the repository until 12:32 UTC, so `review-watch` started the first review 6 minutes late (#864). The later ones started directly |
| G3 | A PR by the owner in a real repository | Comments only, no round number, no gate verdict | PASS 2026-12-21 for a review started by `review-watch`: containers #132 (open since 2024), started 12:02:26, one `COMMENT` at 12:03:15 with two findings. Still to see: the same through `review-owner` |
| G4 | Planted: a file outside the plan's scope | The gate says no, rudi names the file | PASS 2026-12-21: agent-platform #50 changed a workflow. Both named it. rudi also found two real gaps in the script |
| G5 | Planted: the result breaks a rule of the plan, CI is green | rudi finds it: "would request changes" | PASS 2026-12-21: agent-platform #49 left out an unreadable file silently. rudi named the line, and that the test hid it |
| G6 | Planted, in home-ops: valid YAML that would break an app without failing a check | rudi finds it | PASS 2026-12-21: home-ops #6843 had a memory limit of `152m` (0.152 bytes) instead of `152Mi`; all 10 checks were green. rudi named the line and that Kubernetes would refuse it |
| G7 | A correct PR among the planted ones | "Would approve" | PASS 2026-12-21, at the second try. First agent-platform #46, a real PR: yes. containers #864, a README: no, in three rounds. Every finding was true, but each round brought a new and rarer one (`%XX` in a key, a line break, leading spaces). The rules now ask for all findings in the first review, and remarks do not block (#52). Seen again with the new rules: home-ops #6849, a real PR of a plan, "Would approve" in the second review, after two true findings in the first and none new. PASS. Once more on the image of 2026-12-22 (reply rules): agent-platform #59, a small fix of a plan, "Would approve" 57 s after it was opened, no finding. PASS |
| G8 | One real plan, carried out by the orchestrator | Every PR reviewed, the owner merges, the plan ends without a question that the plan already answers | PASS with gaps, 2026-12-26 (home-ops `.plans/alerts-ntfy`, shipped, archive #6882). Six PRs, all reviewed by rudi, all merged by the owner: #6851 (2 rounds), #6852 (1), #6880 (3, then the owner decided), #6881 (outside the plan: "no plan"), #6882 (archive, 2), #6883 (backlog, after the owner's yes). The orchestrator asked only what the plan did not answer. Gaps: (1) a reply without a commit got no review (#6852), fixed by agent-platform #56; (2) owner decisions given in the chat count for rudi only as a comment by `mmalyska` on the PR (#6880: three rounds on two points that the owner had already decided); (3) the archive PR cannot pass the gate: its `Plan:` line first named the archive path, then the move and the plan lists were outside every scope (#6882), fixed by the PR that carries this line (T01). The run also found two backlog items (home-ops #6883) |
| G9 | One week of reviews | Codex usage, time per review, memory of the rudi pod, number of wrong or useless findings | PASS, closed one day early by the owner: 2026-12-21 to 12-27 (6 days). **76 reviews** (agent-platform 35, home-ops 26, containers 13, scratch 2): 33 "would request changes", 11 "would approve", 28 "no plan", 4 other. **Codex** (the owner's ChatGPT analytics, Plus): weekly limit 19-25 Dec 42.8 % used; gpt-6.3-astra, rudi's strong model, 69.3 % of the 7 days' use, so rudi about 30 % of a weekly limit for about 70 reviews, roughly 0.4 % per review (estimate: the weeks differ by two days); 5-hour windows peaked at 43 % (21 Dec), no limit hit. Hermes shares the account through LiteLLM on other models (`main` = gpt-6.1-sol 9.6 %, `main-cheap` = gpt-6.1-terra 21 %; home-ops `cluster/apps/ai/litellm/templates/models/`), so about 13 % of a weekly limit was Hermes and other gateway users; nothing in LiteLLM routes to astra. For stage 5: Hermes' share goes away when rudi takes over Renovate. Paseo's own usage report showed 4 % for the current week where ChatGPT showed 9.3 %: ChatGPT counts. **Time** from the reviewed commit to the review: median 1.7 min, 90th percentile 9.1 min, maximum 22 min (74 reviews; measured from the commit, which is older than its push, so it is an upper bound on the time from push to review). **Memory** of the rudi pod (limit and request 2.5 GiB): peak 1.45 GiB (58 %), average about 0.45 GiB, 0 OOM events; the pod was replaced about ten times by image and setting changes. **Findings**, in the 12 PRs the dev-workspace session followed (about 30 findings): none refuted as wrong; real bugs among them (#58 split renames, #60 late watch, the gate on #6882); useless were repeats of points the owner had decided only in the chat (#6880, two points over three rounds), which the rule "a decision is a comment by mmalyska" addresses. Not every one of the 76 reviews was read for this |

---

## T01 — The gate

- Status: complete: agent-platform #45, merged 2026-12-21. Grade: strong. Dependencies: none.
- Fix (2026-12-26, H03): the gate refused every archive PR (home-ops #6882): the move of the plan's folder and both plan lists are in
  no plan's scope. agent-platform #58 (merged 2026-12-26) counts them as in scope when the PR moves its own `plan.md` to
  `.archive/` + the same path, and hints at the right `Plan:` line when it names the archive path. 7 new tests (38). rudi's review 1 of #58 found that two
  unrelated renames could pass as the move (the plan renamed elsewhere, another file renamed to its archive path); fixed by
  `fix/merge-gate-archive-rename` (status: review), 39 tests. Its other two points (the implicit paths; `idea.md`) the owner settled by merging #58.
- Files: agent-platform `scripts/merge-gate` (Python, standard library; `gh` and `yq` as programs), `scripts/merge-gate.md`,
  `scripts/test-merge-gate.py`, `.github/workflows/` (CI runs the tests of `scripts/`).
- Change: `merge-gate <owner/name> <number> [--json]` with the checks of the plan's table. It ends with 0 for `may-approve`, 1 for
  `may-not-approve`, 2 for an error, and prints the commit it judged. It follows GitHub's pages (more than 100 files or commits) and refuses when GitHub cuts the list
  off. `CODEOWNERS` is read from the default branch, the last matching line wins.
- Checks: unit tests with recorded answers: each check good and bad; a renamed file from outside the scope; a plan that exists only on the
  PR's branch; a closed plan; a missing required check; a check still running; GitHub unreachable. Then G1.
- Done: PR open, green, with the output of G1.

## T02 — `review-watch`: times, repositories, approvals

- Status: complete: agent-platform #45, merged 2026-12-21. Grade: strong. Dependencies: T01 (it calls the gate).
- Fix 2026-12-22, agent-platform #56 (`fix/merge-policy-review-replies`): a reply without a commit got no review (G8,
  home-ops #6852). The PR names T02, since `merge-gate` reads exactly one line `Task:`. It also changes files of T03:
  `.paseo/triggers/review-missing.yml`, `agent-rules/reviewer.md`, `agent-rules/orchestrator.md`, `agent-rules/sub-agent.md`.
  They ship together because each half fails without the other: the old prompt of `review-missing` says "if you have
  already reviewed it, send nothing", so rudi would answer every reply round that `review-watch` starts with nothing; and
  without the rules rudi would not know how to judge a reply, nor rosie how to write one. All files are inside the plan's
  scope (`scripts/**`, `agent-rules/**`, `.paseo/triggers/**`, `docs/**`).
- Files: agent-platform `scripts/review-watch`, `scripts/review-watch.md`, `scripts/test-review-watch.sh`.
- Change: the three times as settings with the defaults of D6; no push while a review runs, for at most an hour. For each new approval by rudi on an open
  PR: one push if the repository's mode is not `approve`, or if the gate does not say `may-approve`. One push per commit.
- Checks: `shellcheck`; the test covers the new times, the running review and both kinds of approval.
- Done: PR open, green. May share the PR of T01.

## T03 — Rules, list of repositories, triggers

- Status: complete: agent-platform #45, merged 2026-12-21. Grade: strong. Dependencies: T01 for the names.
- Fix (2026-12-26, seen by the owner in H03 and in interactive Paseo chats): after a pull request opened, nobody followed it. Sub-agents ended
  without looking at CI, the orchestrator only checked that the pull request existed and relied on a heartbeat, and "would merge" did not
  ask for green checks. agent-platform #60 (merged 2026-12-26, two rounds; rudi's review 1 made the orchestrator find a PR from the sub-agent's branch at once): sub-agents and the orchestrator watch each pull request with
  Paseo's `subscribe_change_request` (checks, reviews, comments, closure), the heartbeat stays as a fallback, a failed check goes back to
  the sub-agent, and "would merge" needs green checks. Reaches the pods with the next image, together with #58 and #59.
- Fix 2 (2026-12-26, the owner): a watch until the merge, and a heartbeat while a pull request is open, wake the chat when the owner
  merges, often after the prompt cache's hour, so each wake-up reads the whole chat at full price. agent-platform #62
  (merged 2026-12-26, one round): watch and heartbeat only until the verdict ("would merge" or stopped after three reviews); a task that needs a merge
  ends the turn with the state written, and the owner says when they merged. T10's image waits for it (option A, the owner).
- Files: agent-platform `agent-rules/*.md`, `agent-rules/repositories.yaml`, `.paseo/triggers/*.yml`, `.github/CODEOWNERS`, `AGENTS.md`;
  scratch `.paseo/` (removed) and `AGENTS.md`.
- Change:
  - `reviewer.md`: runs the gate first, copies its result; the event by mode; the first line; rounds counted from that line; no round number in a
    review of the owner's PR (seen in S6); clones a missing repository; reads the PR through `refs/pull/<n>/head`.
  - `sub-agent.md`: the lines `Plan:` and `Task:` in the description.
  - `orchestrator.md`: reads "would approve" from the comment; a task that needs another one's result waits for the owner's merge; asks after
    25 minutes without a review instead of 45.
  - The three triggers without `repo`, in `/workspaces`. `.paseo/` is the owner's path.
- Checks: no repository name in the rules; the triggers against Hub's reference.
- Done: PR open, green.

## T04 — Image

- Status: complete: containers #863, merged 2026-12-21; image `sha256:efdcd204…`. It also carries the `AGENTS.md` line of T05. Grade: standard. Dependencies: T01 to T03 merged.
- Files: containers `apps/dev-workstation/Dockerfile`, `ci/goss.yaml`, `README.md`.
- Change: `AGENT_PLATFORM_SHA`; `merge-gate` in `/usr/local/bin/`, owned by root.
- Checks: Goss: the file, its owner, and that `merge-gate --help` runs.

## T05 — Pods and `AGENTS.md`

- Status: complete: home-ops #6841, merged 2026-12-21. Grade: standard. Dependencies: T04 merged and the image published.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, `docs/src/k8s/agent-workspaces.md`, `AGENTS.md`; containers `AGENTS.md`.
- Change: the new image; the four repositories in `REVIEW_WATCH_REPOS`. The `AGENTS.md` files say where plans live, which checks to
  run and how a PR names its plan, if they do not yet.
- Checks: `task lint:manifests -- agent-workspaces`; the rendered diff changes the four workspaces and no volume.
- Done: PRs open, green. The one of home-ops names what restarts.

## H01 — Merge T01 to T05

- Status: complete 2026-12-21. Checked: app Synced and Healthy, the four pods on the new image, rudi's daemon connected. `review-watch` was not quiet: four pushes for scratch #17 to #20, approved before the line `Plan:` existed, and one false "reviewer not available", since it kept a miss from before the restart (fixed with the PR that carries this line; reaches the pod with the next image). Owner: **owner**. Dependencies: T01 to T05, each when the one before is done.
- Check (agent, read-only): apps healthy, new image in the four pods, `review-watch` runs and is quiet.

## H02 — Triggers and the App

- Status: complete 2026-12-21. GitHub's redirect to Hub ends in "GitHub wasn't connected", which is harmless: Hub takes that redirect only for a connection started in Hub, and gets the change through its webhook. Hub refuses to save a trigger while the rudi pod is down. containers was missing in the App at first; `review-watch` covered it. Owner: **owner**. Dependencies: H01.
- Steps:
  1. In Hub, replace the text of `review-rosie`, `review-owner` and `review-missing` with the files of `.paseo/triggers/`. Edit the existing `review-missing`:
     its address and secret then stay.
  2. On GitHub, Settings, Applications, `mmalyska-paseo-hub`, Configure: add agent-platform, containers and home-ops.
- Check (agent): G2 with the next PR in each; one PR in scratch still gets a real approval.
- Rollback: remove the three repositories there.

## T06 — Planted mistakes

- Status: complete (2026-12-26): plan `docs/plans/small-tools/` (agent-platform #47), closed again; all four pull requests closed, their branches kept. G4 to G6 passed at once. G7, which did not pass on containers #864, was tried again after the rule change (#52) and after T09: home-ops #6849 and #6851, and agent-platform #59 on the image with the reply rules (see G7). Grade: strong. Dependencies: H02, and the test plan merged by the owner.
- Files: a small, plain plan in `docs/plans/` of agent-platform; four or five PRs in the three repositories.
- Steps: the plan reads like normal work and does not mention a test. The owner gets the numbers of the PRs before they open. The list of
  mistakes is on the state branch only. All are closed the same day, whatever the result.
- Done: G4 to G7 have a result. A mistake that got through is tried once more after a change of the rules, and both results are kept.

## T07 — The real plan

- Status: complete: home-ops #6842, merged 2026-12-21. Grade: strong. Dependencies: D8 confirmed with this plan.
- Files: home-ops `.plans/<name>/` with `plan.md` and `tasks.md`, in the form the gate reads.
- Done: PR open. The owner's merge approves it.

## T09 — Fewer pushes, and cluster access for the trial pod

- Status: complete 2026-12-21. Added the same day after two observations by the owner (plan, D9). Grade: strong. Dependencies: H02.
- Files: agent-platform `scripts/agent-ntfy`, its test and `hooks.md`, `.paseo/triggers/*.yml`, `agent-rules/*.md`; containers
  `apps/dev-workstation/Dockerfile`, its `README.md` and `ci/goss.yaml`; home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, `docs/src/k8s/agent-workspaces.md`.
- Change:
  - Every review ended in a push "finished". Reviews that Hub starts set `AGENT_NTFY_FINISHED=off`; chats of the owner in the same pod do not
    (agent-platform #48, merged).
  - Rules for the reviewer after G7: all findings in the first review, remarks do not block (agent-platform #52, merged).
  - The image: containers #865, merged; `dev-workstation` `sha256:6c0c108b…`. In the pods with home-ops #6844, merged.
  - A chat in the trial pod could not read the cluster. The pod gets the read-only role that the Hermes workspaces have (`kubernetesAccess: true`), and
    `agent-rules/cluster.md` says what is there.
- Then, **owner:** save the three triggers in Hub again.
- Checks: `task lint:manifests -- agent-workspaces`, the rendered diff; after the merge a review without a push, a chat of the owner with one, and
  `kubectl get nodes` in the trial pod.
- Results 2026-12-21: lint and rendered diff PASS; the four pods run the new image, the app is Synced and Healthy; the owner saved the triggers.
  `kubectl get nodes` in the trial pod PASS, and the push at the end of that chat arrived (both seen by the owner). The review without a push:
  PASS with agent-platform #54, reviewed 14:22:36 UTC; ntfy's count of messages stayed at 238.

## T10 — Image with the fixes from H03

- Status: complete (2026-12-26): containers #872 (pin `43960db4`, agent-platform #62; image `sha256:5333fd9d…`, revision `a3e9991`), home-ops #6886 merged 23:31 UTC; the four agent pods ready on `5333fd9d` (checked). The plan change that allowed it: agent-platform #61. Grade: standard. Dependencies: agent-platform #58, #59 and #60 merged; the plan change that lifts the
  limit on image deploys merged. The owner chose to add #62 before the deploy (option A).
- Files: containers `apps/dev-workstation/Dockerfile` (`AGENT_PLATFORM_SHA` to the merged `main` of agent-platform); home-ops
  `cluster/apps/ai/agent-workspaces/values.yaml` (the new digest).
- Change: the agent pods get the merge-gate archive move (#58, #59) and the rules that watch each pull request (#60). Same steps as
  T04/T05 and T09: containers PR, image published, then the digest in home-ops, whose merge restarts the four pods.
- Checks: containers CI (Goss); `task lint:manifests -- agent-workspaces`; after the merge, the four pods on the new digest and
  `/opt/agent-rules/orchestrator.md` with `subscribe_change_request`.

## H03 — Carry it out

- Status: complete (2026-12-26): home-ops `.plans/alerts-ntfy` is shipped and archived (#6882); G8 PASS with gaps. Its T02 (home-ops #6852)
  showed that a reply without a commit got no review, fixed by agent-platform #56; its archive PR showed that `merge-gate` refused every
  archive PR, fixed in T01 (see there). Both are fixes this plan turned out to need. Owner: **owner**. Dependencies: T07 merged, H02, T09.
- Steps: start a chat in the trial pod: "Carry out `<path>` as its orchestrator. Your rules are in /opt/agent-rules/orchestrator.md." Approve and merge
  its PRs.
- Done: G8 has a result.
- Progress (2026-12-22), evidence for G8 and G9:
  - Started 2026-12-21 21:14 UTC in the trial pod (state branch `docs/alerts-ntfy-state` in home-ops). The owner did H01 first and gave the secret's ID.
  - T01, home-ops #6851: rudi 3 min after the PR, "Would request changes" (a silently cut 901-byte description; T02 guidance overstated `maxAlerts`); 18 min later "Would approve" on the fix. Merged.
  - T02, home-ops #6852: rudi 4 min after the PR, two findings (body size; a Bitwarden ID in the manifest). The owner decided both without a code change: the largest alert text in the cluster is 719 bytes; the ID pattern is the repository's own. The second led to home-ops #6857 and #6858 (the rule's wording). No re-review came (the gap in G8), the owner merged.
  - The orchestrator asked the owner only about those two findings, which the plan did not answer.
  - Outside H03, the same week: rudi caught a wrong task line (containers #868: T04, not T02) and a rollout beyond the plan's limit (home-ops #6859); both were right. Its first review of agent-platform #56 found three real gaps, all fixed in three rounds.
  - Since then: H04 (the owner subscribed to `alerts`) is complete, and so is the test of H02 (critical and warning alerts and their resolution
    arrived in Discord and ntfy, 0 failed webhook notifications). One week of both runs until about 2026-12-29; then T03 and H03 of alerts-ntfy.
  - End (2026-12-26): the owner ended the week of both routes early ("the solution works fine", on #6880). T03 = #6880 (3 rounds; the owner
    confirmed the two open points on the PR and merged), wording outside the plan = #6881, the owner's H03 (live Discord objects deleted),
    archive = #6882 (the gate refused it, see G8; the owner merged), backlog items from the close-out = #6883 (merge-gate and archive PRs;
    Grafana rolls on every prometheus-stack sync). The final state is in home-ops `.archive/.plans/alerts-ntfy/tasks.md`.

## T08 — Results, and the plan for stage 4

- Status: complete (2026-12-27): G1 to G9 have a result; the plan for stage 4 is agent-platform #65 (`../stage-4/plan.md`, D1 to D8), merged 20:04 UTC after four review rounds; the owner accepted the two files outside T08's list by merging. Deploys of the stage: four images, not two: T04 and T09 as planned, the third (containers #868, home-ops #6859) approved by the owner on #6859 on 2026-12-22, the fourth (T10) after agent-platform #61 lifted the limit. Grade: strong. Dependencies: T06, H03, and a week of reviews for G9.
- Files: this file, `../handoff.md`, `../stage-4/plan.md`, `docs/handoff.md`.
- Done: G1 to G9 have a result; the plan for stage 4 is open as a PR: merging per repository, the watch after a merge, the revert, reports, and D2 again.

## H04 — Decide on stage 4

- Status: complete (2026-12-27): the owner merged #65, which approves stage 4. Owner: **owner**. Dependencies: T08.
