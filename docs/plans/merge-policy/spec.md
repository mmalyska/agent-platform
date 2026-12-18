# Governance and merge policy for agents: spec

**Date:** 2026-12-18 (an earlier draft with risk classes per PR was replaced the same day)
**Status:** Accepted by the owner with the merge of the PR that adds it. Nothing is built; the plan comes next.
**Profile:** deep (a new automation that approves, merges and deploys, across all repositories).

## Problem

The owner wants agents that work on their own: the owner governs by approving specs and plans, and two agent accounts do
the rest, from the change to the merge (owner, 2026-12-18). Today every PR waits for the owner. On 2026-12-18 one
session's work took 14 PRs in three repositories, each merged by hand.

The accounts are not used that way either. Outside Hermes, agents work with the owner's own token. All 122 recent
non-Renovate PRs in the five main repositories were opened and merged as `mmalyska`, a repository admin who may bypass the
ruleset. So only instructions hold those agents back, and the owner cannot approve their PRs, since they count as the
owner's own.

## Relation to idea.md

`idea.md` is the core document: a change of direction is made there first, and this spec follows it. The same PR changed it
in three places (owner's yes on 2026-12-18): principle 4 ("The owner governs, agents carry out"), the goal's mode
"Dispatched", and the scenario "Dispatch and validate".

What already carries the model, and what this spec adds to it:

| Principle or decision | In this spec |
|---|---|
| 1, same harness | Both agents run the real CLIs, which Hermes does not. That is the reason to replace it. Changed with the plan of stage 1: the model follows the work ("Models") |
| 2, memory in files | The approval is a merged plan, not a chat; rudi reads the plan, not rosie's session |
| 5, one identity per role | The base of the model. New: the owner is a third role that GitHub enforces too |
| 6, agents never rewrite their own rules | New: enforced by `CODEOWNERS`, not only by instruction |
| 7, compact coordination | rosie and rudi work together through PRs and the plan's files |
| 8, trusted input only | Unchanged: both act only on PRs and plans of the three accounts, and on Renovate's |
| 9 and 10, good neighbour, subscription first | Validation costs quota. It ranks below interactive work and waits when a limit is near |
| 11, little upkeep | Custom code is limited to the gate script; accounts, approvals and blocking are GitHub's |
| 2026-12-15, cluster mutations are structured requests | Unchanged. "Cluster changes" in this spec are changes merged in git |
| 2026-12-15, Codex: one login state per serialized job stream | rosie's and rudi's pods each need a Codex login of their own |
| 2026-12-16, one pod per credential set | rosie and rudi get a pod each |
| 2026-12-16, Hub self-hosted, `hub.execute` only on daemons meant for it, trigger files only the owner merges | Both pods run only this work, no interactive sessions. The trigger files belong to the owner's paths |

## Roles

| Account | Role | Can | Cannot, enforced by GitHub |
|---|---|---|---|
| `mmalyska` (owner) | Governs | Approve specs, plans and rules; stop everything; merge anything | |
| `agent-rosie` | Does the work | Branches, changes, PRs, answers to reviews, fixes, reverts | Approve as a code owner, push to `main` |
| `rudi-the-brain` | Validates and merges | Review, approve, merge, check the result after the merge; judge Renovate PRs | Approve specs, plans and rules; approve its own PRs |

The two agent accounts already have write access in every repository checked, and rudi is a code owner. Both run the real
`claude` and `codex` CLIs (principle 1). Hermes plays the same roles today with the same accounts, for Renovate only.

**Not for:** other people's PRs, forks, and repositories the owner does not own.

## How work flows

1. The owner or an agent has an idea. An agent writes the spec and the plan and opens a PR as rosie.
2. **The owner approves that PR. That is the approval of the work.** The plan names its repositories and paths, the secrets
   it uses, what restarts or deploys, the checks, and how to go back.
3. rosie does the tasks and opens the PRs, each naming its task.
4. rudi, in a session of its own, checks each PR against the plan on `main`: does it do the task, stay inside the named
   scope, and do the checks pass? Then it approves and merges, or sends it back to rosie with findings.
5. After a merge rudi watches the result: the checks on `main`, the published image, Argo CD, the pods. If it breaks, rosie
   opens the revert and rudi merges it.
6. The owner hears about it when the plan is done, when something broke, or when a decision is needed.

## What stays with the owner

Enforced by `CODEOWNERS`: these paths list only `@mmalyska`, so an approval by rudi does not count for them.

- specs and plans (`spec.md`, `plan.md`) and `docs/idea.md`;
- the agents' rules: `AGENTS.md`, policies, permission settings, the merge policy, plugin rules and hooks;
- `CODEOWNERS`, workflows, repository settings and rulesets;
- in home-ops: the nodes (`provision/`), the core apps, the guardrails and access control.

By nature also: creating secrets, logins, and deleting data. A plan can prepare these but not include them.

This list is the owner's choice for now (2026-12-18). It gets shorter when the results allow: each step is a change of
`CODEOWNERS` and of `idea.md` that the owner merges.

**Everything else an approved plan names is the agents' to merge, including merges that restart or deploy something.** A
change outside the plan's scope goes back to the owner as a change of the plan, not as a question about a PR.

## Work without a plan

| Work | Who decides |
|---|---|
| Renovate PRs | rudi by the written policy, as Hermes does today: merge, or leave it to the owner with a recommendation |
| A fix for something an approved plan broke | Covered by that plan |
| A small repair (a typo, a broken link, a failing check on `main`) | A standing plan, approved once, that names what counts as small |
| Anything else | An agent writes a plan first |

## Models

Both accounts can use both CLIs. **The work sets the grade, and the author of a change sets the provider of its check.**
Added on 2026-12-18 with the plan of stage 1.

| Work | Grade | Why |
|---|---|---|
| Writing specs and plans | Strong | Mistakes here cost the most |
| A normal task | Standard | The plan names files, change and checks |
| A hard task, marked in the plan | Strong | Design choices, security, unclear causes |
| Fixing findings | As the task; strong from the second round | A second failure says the task was too hard for the first model |
| Validating, and deciding to merge | Strong | The last check before `main` |
| The merge itself | No model of its own | The gate script checks the rules, and the session that validated merges. Another session would only read everything again |
| Watching after a merge | Standard; strong when something breaks | Mostly reading of states |

| Grade | Claude Code | Codex (read from its model list on 2026-12-18) |
|---|---|---|
| Standard | `claude-sonnet-5-5` | `gpt-6.2-sol` |
| Strong | `claude-opus-5-5` | `gpt-6.3-astra` |

- **Provider:** rudi uses the one that did not write the change. If that one is at its limit, the merge waits.
- **Default pair:** rosie on Claude, rudi on Codex. The owner's Claude plan is Pro, where a strong model uses up the limit
  quickly.
- **Where it is set:** every task in `tasks.md` has a grade, so the owner approves it with the plan. The model names are in
  Hub's trigger files, an owner's path. A new model is a change there, not in every plan.

## What the numbers say

The model applied to the 80 merged non-Renovate PRs since 2026-11-18 (by paths, a script of 2026-12-18):

| | PRs | Share |
|---|---|---|
| Agents could merge within a plan | 28 | 35 % |
| Specs, plans, decisions, rules, workflows | 44 | 55 % |
| Critical parts and secrets in home-ops, rules in dotfiles and plugins | 8 | 10 % |

The share is low for two reasons that do not last. The month went into building the rules themselves. And plan files were
edited for mere progress: 21 of the 29 agent-platform PRs touched a plan, a decision, a rule or a workflow.
With progress kept in `tasks.md` and `handoff.md`, a plan needs the owner once. Of the 14 PRs of 2026-12-18, the
five that built and rolled out the images would have merged without the owner.

## Success criteria

- [ ] No agent holds a token of the owner's account, in any workspace.
- [ ] GitHub refuses a merge that changes a plan or a rule without the owner's approval. Shown by a test PR.
- [ ] An approved plan runs to its end with no question to the owner, unless its scope changes or something breaks.
- [ ] Every merge can be traced to a plan or to the Renovate policy, with rudi's reasons.
- [ ] A broken merge is found and reverted within 30 minutes, without the owner.
- [ ] One switch stops all merging by agents at once.
- [ ] After 30 days: no outage, data loss or wider permissions caused by an agent's merge.

## Must have (v1)

1. **Accounts.** Work runs as rosie, validation and merging as rudi, each in its own pod with its own token and signing
   key. dev-workspace moves to rosie.
2. **`CODEOWNERS` per repository,** as above, with the owner's paths in the new-repository requirements.
3. **The scope in the plan,** in a form a script can read: repositories, paths, secrets by name, restarts, checks, rollback.
   Each task also has a model grade ("Models").
4. **A gate script before every merge by rudi:** the PR is by rosie; its plan is approved and on `main`; the changed files
   are inside its scope; all checks of the latest commit passed; the ruleset is in place; the switch is on. The script
   decides whether rudi may merge; rudi decides whether it should.
5. **An independent check.** rudi does not see rosie's chat, only the plan, the diff and the results. Where possible it
   runs on the other provider (Codex checks Claude's work and the reverse).
6. **The watch after a merge, and the revert.** A failed check on `main`, a failed image or an unhealthy app stops further
   merges of that plan.
7. **Timing of restarts.** rudi restarts a workspace only when no agent is working in it.
8. **Reports.** ntfy for "plan done", "broke and reverted" and "needs you"; a daily summary of what was merged.

**Out of scope:** a new inbox app; cluster mutations outside git; alerts as a source of work (later, with a standing plan;
Hub's webhook makes it possible).

## Stages

Each stage ends with a result the owner can look at. The next one starts only if it holds.

| Stage | What | Ends when |
|---|---|---|
| 1. Hub trial | A self-hosted Hub in the cluster, a GitHub App, a public HTTPS route for GitHub's webhooks only, and one scratch repository. A PR by rosie starts rudi; a comment by rudi starts rosie again | The round runs without a person, strangers' events start nothing, and it survives a restart of Hub and of the pod |
| 2. Accounts and paths | Pods for rosie and rudi, dev-workspace off the owner's token, `CODEOWNERS` with the owner's paths | A test PR shows that GitHub blocks rudi on the owner's paths |
| 3. Merging switched off | Everything runs as later, only the last step is missing: rudi validates real PRs and reports "would merge" or what is wrong, and the owner merges. Two or three PRs with planted mistakes are among them | rudi stops the planted mistakes, and the owner says yes. No fixed number or time |
| 4. Merging | One setting turns it on, per repository: first those that do not deploy, then the home-ops workspaces and apps without data, then further namespaces on the owner's word | The success criteria hold for 30 days |
| 5. Renovate, without Hermes | Hub starts rudi on each Renovate PR. rudi takes over in one step: Hermes' Renovate jobs are paused the same day, without a period side by side (owner, 2026-12-18) | rudi has handled a week of Renovate PRs; then Hermes is removed from the cluster |

Stage 5 does not wait for the 30 days of stage 4, only for its start. Until Hermes is removed, it is the way back: pause rudi's
trigger and resume the Hermes jobs. Never both at once, since both merge as the same account.

**If Hub fails the trial,** a schedule in Paseo starts both agents every few minutes instead. The agents
react later, and Hermes can still be replaced. Paseo's cron schedules were tried once
([validation-paseo.md](../../research/validation-paseo.md)).

**What Hermes does today,** and who takes it: the daily Renovate chain (checks, verdicts, merges, post-merge checks,
reverts, summary): rudi, with rosie for fixes and reverts. Carrying out plans: rosie. The chat on Discord: Paseo. Its
kanban board: PRs and the plan files. Its long-term memory is not carried over, since memory lives in files (principle 2).

## Decisions

### Accepted by the owner

- 2026-12-18 (with the plan of stage 1): the model follows the work, not the account ("Models").
- 2026-12-18: the changes of `idea.md` above, and the list "What stays with the owner", for now; more control for the agents
  may follow.
- 2026-12-18: Paseo Hub is tested first, because with it in place Hermes can be removed. Its webhook path may be public, as
  for Argo CD.
- 2026-12-18: rudi replaces Hermes for Renovate in one step, without an evaluation period.
- 2026-12-18: in home-ops, merging begins with the workspaces and apps without data; more namespaces are added later.
- 2026-12-18: the owner governs by approving specs and plans. rosie and rudi do the work: changes, PRs, validation,
  merging, and Renovate PRs, which they merge or leave for the owner's decision.
- 2026-12-15: pushing and approving are separate accounts, enforced by GitHub (principle 5). Agents do not change their own
  rules (principle 6).

### Proposed by the author, confirmed with the merge of this spec

- rosie writes and rudi merges, never swapped, so that GitHub can enforce it.
- Restarts and cluster changes belong to a plan when it names them.
- A secret may be *used* by a plan that names it; creating it stays with the owner.
- The stages above, in detail.

## Alternatives considered

- **Risk classes per PR** (the first draft). Rejected: the owner would still decide most PRs one by one, 29 % would have
  merged alone, and it asks the wrong question. Whether a change is wanted is decided in the plan.
- **One agent account that does everything.** Rejected: GitHub does not let an account approve its own PR, and an agent
  misled by something it read could merge it.
- **No fixed limits, the agents judge.** Rejected: an agent could then change the rules that bind it.
- **The owner approves the plan in a chat.** Rejected: it leaves nothing to check against. A merged PR does.

## Risks

- **Hub is young** (first commit in August 2026, no advisories yet) and can start agents that may merge. Mitigation:
  self-hosted, pinned, read before it is raised; `hub.execute` only on the two pods; every trigger names its authors.
- **Hub needs a public address,** the first part of the agent platform that the internet can reach. Mitigation: the
  pattern that Argo CD's webhook already uses in home-ops (`docs/src/k8s/argocd-webhook.md`): only the webhook path is
  routed, GitHub signs each request, a firewall rule admits only GitHub's addresses, and the interface stays on the LAN.
- **Renovate moves without a comparison.** A wrong verdict by rudi is found after the merge instead of before. Mitigation: the
  written policy and its denylist move over unchanged, rudi has merged agents' PRs before, the watch and the revert apply,
  and Hermes stays paused, not deleted, for the first week.
- **A plan is approved without being read closely,** and now it carries more weight. Mitigation: the scope block is short and
  comes first; it names restarts, secrets and the way back.
- **rosie is misled by text it reads, and rudi follows.** Both are models. Mitigation: separate sessions and providers, the
  gate script, paths that rudi cannot approve. Remaining risk: a harmful change inside an approved scope. The watch and the
  revert limit it; data is protected by the owner's paths and backups.
- **rudi's token leaks.** It can approve and merge everything outside the owner's paths. Mitigation: only rudi's pod has it,
  and that pod runs no other work. Detection: a merge without a record of the gate script raises a push.
- **A merge breaks the cluster while the owner sleeps.** Mitigation: the watch and the revert; core apps stay with the owner.
- **Green checks, broken result,** as twice on 2026-12-18 (containers#856, home-ops#6784). Both were found by looking at the
  result after the merge, which is now a duty of rudi and not a favour.
- **The agents run out of subscription quota mid-plan.** The resume plugin continues the work; merges wait.

## Failure behaviour

| What happens | Result |
|---|---|
| The PR changes files outside the plan's scope | No merge; rosie reduces it or proposes a change of the plan |
| rudi finds a defect | Back to rosie; after three rounds it goes to the owner |
| The gate script or the plan cannot be read | Nothing merges; one push |
| `main` or the app is unhealthy after a merge | The plan stops, the revert is merged, the owner gets a push |
| The revert fails too | All merging stops; the owner gets an urgent push |

## Open questions

- [ ] **Can one trigger start two different daemons,** rosie's and rudi's, by the author of the event? Read in the docs, to be
  shown in stage 1. If not, each gets a trigger file of its own.
- [ ] **What does Hub store,** and where: PGlite on a volume or PostgreSQL? PGlite is enough for the trial; the plan decides for
  later.
- [ ] **Does "extra approval for unattributed changes"** (on in every ruleset) ask for more than rudi's approval? To be tried
  on one PR; the owner turns it off if so.

## Verification

A local pass by the author on 2026-12-18, not an independent review. Compared with `idea.md` in full: principles, modes,
scenarios, scope and decisions. Checked against the repositories: the accounts and their roles, `CODEOWNERS` in eight
repositories, the numbers, and the tasks of Hermes. Not tried: anything of Hub (stage 1), and that GitHub blocks a merge
when only rudi approved a path owned by the owner alone (stage 2).
