# Governance and merge policy for agents: spec

**Date:** 2026-12-18 (second draft; the first one, with risk classes per PR, was replaced the same day)
**Status:** Draft, waiting for the owner's review. Nothing is built.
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

`idea.md` is the core document: a change of direction is made there first, and this spec follows it. The new model changes
the direction in three places. This spec can be accepted only together with them.

| In `idea.md` | Today | Proposed text |
|---|---|---|
| Principle 4 | "**Approvals by risk, in one place.** [...] low-risk changes that pass a written policy [...] may merge automatically; everything else waits for the owner." | "**The owner governs, agents carry out.** The owner approves specs, plans and the agents' rules. Within an approved plan, agents change, open PRs, validate, merge and check the result without asking. Work without an approved plan follows a written policy (for example app upgrades) or waits for the owner. Outside git the cluster is read-only; a mutation there needs the owner's approval for that action." The point on the one inbox stays. |
| Goal, mode "Dispatched" | "A groomed plan is executed to a PR, then validated together with the owner and an agent" | "An approved plan is executed, validated by a second agent, merged and checked; the owner hears of the result" |
| Scenario "Dispatch and validate" | "[...] comes back as one or more PRs without babysitting, and is validated by the owner with an agent checking compliance, security and sense." | "[...] is carried out by one agent and checked by another for compliance, security and sense, and comes back as a finished result. The owner is asked only when the plan has to change or something broke." |

What already carries the model, and what this spec adds to it:

| Principle or decision | In this spec |
|---|---|
| 1, same harness | Both agents run the real CLIs. That is why Hermes' merge role moves here last instead of growing |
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

## Roles

| Account | Role | Can | Cannot, enforced by GitHub |
|---|---|---|---|
| `mmalyska` (owner) | Governs | Approve specs, plans and rules; stop everything; merge anything | |
| `agent-rosie` | Does the work | Branches, changes, PRs, answers to reviews, fixes, reverts | Approve as a code owner, push to `main` |
| `rudi-the-brain` | Validates and merges | Review, approve, merge, check the result after the merge; judge Renovate PRs | Approve specs, plans and rules; approve its own PRs |

The two agent accounts already have write access in every repository checked, and rudi is a code owner. Both run the real
`claude` and `codex` CLIs (principle 1). Hermes plays the same roles today for Renovate only.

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

**Everything else an approved plan names is the agents' to merge, including merges that restart or deploy something.** A change outside
the plan's scope goes back to the owner as a change of the plan, not as a question about a PR.

## Work without a plan

| Work | Who decides |
|---|---|
| Renovate PRs | rudi by the written policy, as Hermes does today: merge, or leave it to the owner with a recommendation |
| A fix for something an approved plan broke | Covered by that plan |
| A small repair (a typo, a broken link, a failing check on `main`) | A standing plan, approved once, that names what counts as small |
| Anything else | An agent writes a plan first |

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
4. **A gate script before every merge by rudi:** the PR is by rosie; its plan is approved and on `main`; the changed files
   are inside its scope; all checks of the latest commit passed; the ruleset is in place; the switch is on. The script
   decides whether rudi may merge; rudi decides whether it should.
5. **An independent check.** rudi does not see rosie's chat, only the plan, the diff and the results. Where possible it
   runs on the other provider (Codex checks Claude's work and the reverse).
6. **The watch after a merge, and the revert.** A failed check on `main`, a failed image or an unhealthy app stops further
   merges of that plan.
7. **Timing of restarts.** rudi restarts a workspace only when no agent is working in it.
8. **Reports.** ntfy for "plan done", "broke and reverted" and "needs you"; a daily summary of what was merged.

**Out of scope:** a new inbox app; cluster mutations outside git; alerts as a source of work (later, with a standing plan);
replacing Hermes before this runs (its Renovate part moves last).

## Decisions

### Accepted by the owner

- 2026-12-18: the owner governs by approving specs and plans. rosie and rudi do the work: changes, PRs, validation,
  merging, and Renovate PRs, which they merge or leave for the owner's decision.
- 2026-12-15: pushing and approving are separate accounts, enforced by GitHub (principle 5). Agents do not change their own
  rules (principle 6).

### Proposed, not yet confirmed

- The list "What stays with the owner".
- rosie writes and rudi merges, never swapped, so that GitHub can enforce it.
- Restarts and cluster changes belong to a plan when it names them.
- A secret may be *used* by a plan that names it; creating it stays with the owner.
- Order: accounts and `CODEOWNERS`; then rudi in "would merge" mode on one plan; then merging in repositories that do not
  deploy; then home-ops; then Renovate from Hermes.

- The three changes in "Relation to idea.md". They go into `idea.md` with a row in its Decisions table, in the same PR that
  accepts this spec.

## Alternatives considered

- **Risk classes per PR** (the first draft). Rejected: the owner would still decide most PRs one by one, 29 % would have
  merged alone, and it asks the wrong question. Whether a change is wanted is decided in the plan.
- **One agent account that does everything.** Rejected: GitHub does not let an account approve its own PR, and an agent
  misled by something it read could merge it.
- **No fixed limits, the agents judge.** Rejected: an agent could then change the rules that bind it.
- **The owner approves the plan in a chat.** Rejected: it leaves nothing to check against. A merged PR does.

## Risks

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

- [ ] **How much of home-ops may a plan cover?** (a) Everything except the owner's paths, as written here. (b) At first only
  the workspaces and apps without data, and the rest later. With (b) the first weeks are safer and the owner still merges
  for databases, storage and networking.
- [ ] **Who starts rosie and rudi?** Paseo can run both, but they need separate daemons, since one daemon is one trust
  domain. rudi could be started by Hub on each new PR (untested) or by a schedule every few minutes. The schedule is
  simpler and works today.
- [ ] **Does "extra approval for unattributed changes"** (on in every ruleset) ask for more than rudi's approval? To be tried
  on one PR; the owner turns it off if so.

## Verification of this draft

A local pass by the author on 2026-12-18, not an independent review. Compared with `idea.md` in full: principles, modes,
scenarios, scope and decisions. Checked against the repositories: the accounts and
their roles, `CODEOWNERS` in eight repositories, and the numbers. Not tried: that GitHub blocks a merge when only rudi
approved a path owned by the owner alone; the first task of the plan is a test PR for that. The status stays Draft until the
owner accepts it.
