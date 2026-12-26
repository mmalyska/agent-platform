# Governance and merge policy, stage 3: real repositories, merging switched off

**Date:** 2026-12-21
**Status:** Proposed. **Merging the PR that adds it approves stage 3 and the decisions D1–D8.**
**Spec:** [spec.md](../spec.md). Stage 2: [plan](../stage-2/plan.md), [results](../stage-2/tasks.md). Tasks: [tasks.md](tasks.md).

## Scope of stage 3

What the approval covers. Anything else goes back to the owner as a change of this plan.

```yaml
stage: 3
repositories:
  mmalyska/agent-platform:
    - agent-rules/**                                  # rules, the list of repositories with their mode
    - scripts/**                                      # merge-gate, review-watch, their tests
    - .paseo/triggers/**                              # new: the three triggers, for all repositories
    - .github/**                                      # CODEOWNERS for .paseo/; CI runs the script tests
    - AGENTS.md
    - docs/**                                         # state, results, the plan of the test; idea.md only after the owner's yes
  mmalyska/containers:
    - apps/dev-workstation/**                         # the image gets merge-gate
    - AGENTS.md                                       # where plans live, which checks
  mmalyska/home-ops:
    - cluster/apps/ai/agent-workspaces/values.yaml    # new image, watched repositories
    - docs/src/k8s/**
    - AGENTS.md
  mmalyska/agent-platform-scratch: ["**"]             # its own triggers go
secrets_new: none
secrets_changed: none
deploys: [a new dev-workstation image, as often as a fix of this stage needs one]   # no count since 2026-12-26 (owner)
restarts: the trial pod, the rudi pod and both Hermes workspaces, with each new image (T05, T09, T10 and later fixes)
access_changed: the trial pod reads the cluster, with the read-only role the Hermes workspaces have (T09)
public: nothing new; rudi's reviews become visible in three public repositories
merges_by_agents: none
checks: the tests G1-G9 in tasks.md
rollback: turn the triggers off in Hub, take the repositories out of the App's installation, then revert the PRs
```

## Objective and non-goals

- **rudi reviews every PR by rosie and by you in three real repositories,** and says "would approve" or what is wrong. You approve and merge.
- **A script decides whether rudi may approve,** before rudi decides whether it should (spec, must-have 4).
- **You see whether the judgement holds:** planted mistakes, and one real plan carried out by an orchestrator.
- **Ends when** rudi has stopped every planted mistake and you say yes to stage 4. No fixed number or time.
- **Non-goals:** any approval or merge by an agent in a real repository (stage 4), the watch after a merge and the revert (stage 4), Renovate
  PRs (stage 5), PostgreSQL for Hub (the embedded database is enough, decided 2026-12-19).

## How a review runs

```text
PR by rosie or by you ─> Hub, one of three triggers ─> rudi's session in /workspaces
                                                         │ 1. merge-gate <repository> <number>   script, no model
                                                         │ 2. the review itself, as today
                                                         ▼
                        scratch:            APPROVE or REQUEST_CHANGES, as today
                        real repositories:  COMMENT, first line "Would approve" or "Would request changes (review n of 3)"
                                                         │
                        owner's approval and merge  <────┘
```

**In a real repository rudi never sends `APPROVE` in this stage.** GitHub would count it, and rosie could then merge. It sends no
`REQUEST_CHANGES` either: that would block your merge until you dismiss it.

### The gate

`merge-gate`, a script in the image next to `review-watch`, owned by root. It uses rudi's `gh`, no model and no new secret. It prints one
line per check and a verdict, which rudi copies into the review.

| Check | Passes when |
|---|---|
| Repository | It is on the list below. Otherwise rudi sends nothing at all |
| Pull request | Open, not a draft, into the default branch, by `agent-rosie`, without the label `do-not-merge` |
| Plan | The description names it in one line: `Plan: <owner>/<repository>:<path of plan.md>`, and the task: `Task: T03`. The file is on the default branch, on a path that is only yours there, and its scope block has no `closed:` line |
| Scope | Every changed file, and the old name of every renamed one, matches the plan's scope for this repository |
| Commits | GitHub shows each as verified, the author is `agent-rosie`, no AI attribution |
| CI | Every check of the latest commit ended with success, skipped or neutral, and the ones the list names are there |
| Ruleset | It is active on the default branch and asks for a code owner, for approval of the last push, and drops old approvals |
| Your paths | Not a failure. If a file is on one, the verdict says "needs the owner's approval as well" |

**The verdict** is `may-approve`, `may-not-approve` with the reasons, or `error`. An error counts as no. After `may-not-approve` rudi still
reviews, because the findings are useful, but the result cannot be "would approve".

**A PR without a plan** is normal in real repositories: you ask for something small in a chat. The verdict is then "no plan: the owner
decides", and rudi's review lists only mistakes.

### The list of repositories

`agent-rules/repositories.yaml`, on your path. The gate reads it from `main` at every run, not from the image, so a merge there takes effect at
once and without a restart:

```yaml
repositories:
  mmalyska/agent-platform-scratch: { mode: approve }
  mmalyska/agent-platform: { mode: report, checks: ["Typecheck and test (platform-resume)"] }
  mmalyska/containers: { mode: report }
  mmalyska/home-ops: { mode: report, checks: ["Lint", "Helm Lint", "No Claude attribution"] }
```

`off` means no review, `report` is this stage, `approve` is stage 4. **This is the setting per repository that stage 4 turns on.**
The switch for emergencies stays what was tried in stage 1: turn the triggers off in Hub, or revoke `hub.execute` in the rudi pod.

### Three triggers for all repositories

The triggers move from the scratch repository to `.paseo/triggers/` here. They lose the filter `repo`, so they fire for each repository
the App `mmalyska-paseo-hub` is installed on. They run in `/workspaces`; the reviewer clones a repository that is missing. A new
repository then needs no new trigger, only two steps of yours: the App's installation and one line in the list.

## Decisions for the owner

Merging this plan accepts the recommended option of each. To change one, comment on the PR.

- **D1. Three repositories first: agent-platform, containers, home-ops.** In the week from 14 December they had 90 of the 108 merged PRs that were not
  Renovate's. The others follow by one line each when there is work in them.
- **D2. rudi runs the gate, and `review-watch` checks it.** rudi holds the token, so nothing technical stops it from approving against the
  gate. `review-watch` therefore looks at every approval by rudi: one in a `report` repository, or one where the gate says no, is a push
  to you. The alternative is a required check on GitHub, which cannot be bypassed. It needs a workflow and a ruleset change
  in every repository, so it is weighed again for stage 4, with the results of this stage.
- **D3. Comments instead of approvals in real repositories,** as above. The price: GitHub's list of PRs does not show rudi's verdict, only
  the comment does.
- **D4. A PR names its plan in a fixed line.** The gate can then read it, also when the plan is in another repository. The rules of the
  sub-agents and the work in dev-workspace change for it.
- **D5. A plan is closed by a line `closed: <date>` in its scope block.** That is a change on your path, in the plan's last PR. Without it an
  old plan would allow changes for ever.
- **D6. Shorter times for missing reviews** (you asked): start after 5 minutes instead of 10, again 10 minutes later instead of 15, push after
  20 instead of 40. They become settings of the pod. A review of a large PR may take longer than that, so the push
  also waits while a review runs, at most an hour. Today only the starts wait.
- **D7. Alerts stay in ntfy, not in Alertmanager, for now.** Alertmanager sends only to Discord. Moving the cluster's alerts to ntfy is the
  recommended real plan for this stage (D8); after it, `review-watch` can report to Alertmanager in a few lines.
- **D8. The real plan for the orchestrator: move the cluster's alerts from Discord to ntfy.** It is wanted since 2026-12-16, lies in
  home-ops outside your paths as far as known today, and can be undone. It gets a plan of its own (T07), which you approve. If you
  have something more useful, name it.

- **D9. Fewer pushes, and the trial pod reads the cluster** (added 2026-12-21, T09; the merge of the PR that adds this line approves it). Two things
  you noticed: a push for every finished review, and that a chat in the trial pod cannot look at the cluster. Reviews that Hub starts no longer
  report their end; your own chats in the same pod still do. The trial pod gets `kubernetesAccess: true`: the read-only role, without Secrets, `exec`
  or any change. The risk is that an agent there copies something from the cluster into a public PR; it is the same as in dev-workspace, which acts as
  the same account and can read more. The price: a second image and a second restart of the four pods.

## Your part

| When | What |
|---|---|
| Now | Merge this plan |
| H01 | Merge four PRs in order: rules and gate, image, `AGENTS.md` lines, pods. The last one restarts four pods |
| H02 | In Hub: replace the three triggers. On GitHub: add the three repositories to the App's installation |
| H03 | Approve the small test plan and the plan of D8. Start one chat. Merge what rudi would approve and you agree with |
| H04 | Decide on stage 4 |

## Order

```text
T01 (gate) ─┐
T02 (watch) ┼─> T04 (image) ─> T05 (pods) ─> H01 ─> H02 ─┬─> T06 (planted mistakes) ─────────────────┐
T03 (rules) ┘                                            ├─> T07 (real plan) ─────────┐              ├─> T08 ─> H04
                                                         └─> T09 (cluster access) ────┴─> H03 ───────┘
```

## Quality gates

| Gate | Method | Result |
|---|---|---|
| Scope blocks can be read by a script | Tried 2026-12-21 with the plans of stages 1 and 2 and 16 merged PRs: 15 inside, and one outside, home-ops #6817, which was agreed separately | PASS |
| A trigger without `repo` covers all connected repositories | Read in Hub 0.12.0: the filter is optional in `configuration/schema.ts`, and `github/match.ts` compares it only when set. Seen live in H02 | PASS (source) |
| The image has what the gate needs | Python 3.15, `yq` 4.54, `gh`, `jq` are in it. No YAML module for Python, so `yq` turns YAML into JSON | PASS |
| `merge-gate` | Unit tests with recorded answers of GitHub: each check once good, once bad; error counts as no | NOT RUN |
| `merge-gate` on real PRs | Run from dev-workspace over the PRs of stage 2, read-only | NOT RUN |
| `review-watch` | `shellcheck`, its test with the new times and the new alert | NOT RUN |
| Image, pods | Goss checks; `task lint:manifests -- agent-workspaces` and the rendered diff | NOT RUN |
| Live | G1–G9 in [tasks.md](tasks.md) | NOT RUN |

## Authorization and runtime impact

- **With the approval,** agents open the PRs of this plan without asking, planted mistakes included, and rudi comments in three
  real repositories.
- **Still yours:** every merge, every approval, triggers, the App's installation, restarts.
- **Restarts:** with each new image (T05, T09, T10 and any later fix of this stage); the number is not limited (owner, 2026-12-26).
  Merge such a PR when none of the four pods is working.
- **Who works:** one session in dev-workspace builds it (T01–T06, T08). The orchestrator in the trial pod carries out the real plan.

## Risks

- **Codex usage grows, and Hermes shares the plan.** The trial's 25 small reviews took at most 3 % of a week. 90 PRs a week with two
  reviews each would be about 20 % by that measure, and real PRs are larger. Measured after the first week (G9). If it is
  too much: take home-ops off the list, or review only PRs with a plan.
- **A planted mistake is merged by accident.** Nothing merges but you. You get the numbers of the PRs before they open, and they are closed the same
  day.
- **rudi learns that a PR is a test.** The test plan and the PRs look like normal work. The list of mistakes is only on the state
  branch until the test is over, and rudi reads the default branch.
- **Several PRs at once are more than the pod can take.** Two reviews at a time used 1.3 of 2.5 GiB in the trial. Watched in G9.
- **Hermes and Hub act as the same account.** They do not meet: the triggers listen to rosie and you, Hermes handles Renovate's PRs.
  When rosie pushes a fix to a Renovate PR, a run starts, sees the author, and ends without a review.
- **You approve because rudi would.** That is what stage 4 does anyway. In this stage, look at the PR first and at rudi's comment afterwards, at least
  for some.

## Rollback

| What goes wrong | Way back |
|---|---|
| Reviews are a nuisance in one repository | `mode: off` in the list |
| rudi does something unexpected | Turn the triggers off in Hub, or `paseo hub permissions revoke hub.execute` |
| The gate is wrong | It only holds back; you can always approve and merge. Fix it, new image |
| The new image is broken | Revert the digest in home-ops |

## Plan validation

A local pass by the author on 2026-12-21, not an independent review. Compared with the spec (must-haves 3, 4, 5 and stage 3), the
results of stages 1 and 2, the rules and scripts on `main`, and Hub's source at 0.12.0.

- **Changed on the way:** the first idea was one trigger per repository, which would have made 33. A required check on GitHub was the
  other candidate for the gate (D2).
- **Found on the way:** `review-watch` sends its push after 40 minutes even while a review runs. Harmless so far; with the shorter times it would not be (D6).
- **Not checked:** a Hub run in `/workspaces`, which is not a git repository itself (H02 shows it); how long reviews of large home-ops PRs
  take; the effort of D8, which its own plan has to find out.
