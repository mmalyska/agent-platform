# Merge policy for agent PRs: spec

**Date:** 2026-12-18
**Status:** Draft, waiting for the owner's review. Nothing is built.
**Profile:** deep (a new automation that approves and merges as a person would, across several repositories).

## Problem

Every PR an agent opens waits for the owner, whatever it changes. On 2026-12-18 one session's work took 14 PRs in three
repositories, and the owner merged each by hand with the admin bypass. The design already says that low-risk changes may
merge by policy (`idea.md`, principle 4; decision of 2026-12-15: "merges follow the Hermes pattern"), but only Renovate
PRs have such a policy.

The present setup also does not hold agents back. All agent PRs in the five main repositories were opened **and** merged
as `mmalyska` (122 of the last 122), because agents in dev-workspace use the owner's token. That account is a
repository admin and may bypass the ruleset, so only the agents' instructions keep them from merging. The owner cannot
approve such a PR either, since GitHub allows no approval of one's own PR.

## Users

**Primary:** the owner, who wants fewer interruptions without losing control over what reaches the cluster.
**Also:** agents (Claude Code and Codex) working on a plan the owner approved.
**Not for:** Renovate PRs (the Hermes policy stays), PRs by other people, forks, and repositories the owner does not own.

## What the numbers say

The draft classes below, applied to the merged non-Renovate PRs since 2026-11-18 (paths only, a script of 2026-12-18):

| Repository | PRs | A: documents | B: tested code | C: owner |
|---|---|---|---|---|
| agent-platform | 27 | 9 | 3 | 15 |
| containers | 7 | 0 | 4 | 3 |
| home-ops | 18 | 4 | 0 | 14 |
| claude-plugins | 6 | 0 | 0 | 6 |
| dotfiles | 18 | 0 | 2 | 16 |
| **Total** | **76** | **13** | **9** | **54** |

So a careful policy merges **22 of 76 PRs (29 %)** without the owner, and 3 of the 14 of 2026-12-18. Auto-merge alone does
not remove most of the waiting. Making class C cheap (one tap on the phone, merged when the checks pass) matters as much.

Two habits push PRs into class C without need: recording a decision in `idea.md` in the same PR as code, and a Renovate
rule in `.github/` beside the dependency it is for.

## Success criteria

- [ ] No PR by an agent is opened or merged with an account that can bypass the ruleset.
- [ ] Every class A and B PR that passes its gates merges without the owner, within 15 minutes of its last check.
- [ ] No class C PR ever merges without the owner's approval of its latest push.
- [ ] The owner can approve a class C PR from the phone in one step; it then merges by itself when the checks pass.
- [ ] For every automatic merge the owner can see what merged, why it was allowed and how to revert it.
- [ ] After 30 days: at most 1 in 20 automatic merges needed a revert or a fix PR, and none caused an outage, a restart or
  a change of permissions.

## Scope

### Must have (v1)

1. **Agent identity.** Agents push and open PRs as an account without admin or code-owner rights (`agent-rosie` exists).
   It holds in every workspace, dev-workspace included.
2. **Classes by path.** A script decides the class from the changed files alone. A PR takes the strictest class of any of
   its files; a file that no rule names is class C.

   | Class | What | Merged by |
   |---|---|---|
   | A | Documents and plan state (`*.md` outside the owner's list) | Policy, after the gates |
   | B | Code with tests, in a repository where a merge neither deploys nor changes an agent's rules | Policy, after the gates and an independent review |
   | C | Everything else | Owner |

   Always C, in every repository: agent instructions, policies and permissions (`AGENTS.md`, `.agents/`, `.claude/`),
   `.github/` (workflows, Renovate, CODEOWNERS), `docs/idea.md` and other decision records. In home-ops also
   `cluster/`, `charts/` and `provision/`: secrets, permissions and anything that deploys or restarts. In claude-plugins
   and dotfiles, whatever is installed into sessions, because it is the agents' rules (principle 6).
3. **Gates for A and B.** All must hold when the merge happens, not only when the PR was opened:
   - opened by the agent account from a work branch of the same repository; not a draft; no `do-not-merge` label;
   - it belongs to a plan the owner approved, and names it. The plan is read from `main`;
   - every check on the latest commit passed; nothing is pending. A repository without checks never auto-merges;
   - the branch has the required ruleset;
   - the class is computed from the policy on `main`, never from a copy in the PR;
   - under the size limit and the daily limit.
4. **Independent review for B.** A fresh agent session that did not write the change, with no access to the author's
   chat, checks the diff against the plan's task and returns a verdict with file and line evidence. It is read-only. Any
   finding it calls a defect, or no verdict in time, moves the PR to the owner. The verdict is bound to the commit: a new
   push needs a new one.
5. **Separate approver.** Approval comes from an account that is neither the author's nor the reviewer's, and is given
   only after the gates are checked by a script. A model's text alone never merges anything.
6. **Class C made cheap.** The PR arrives as a push with what, why, impact and checks. The owner's approval enables the
   merge, and GitHub merges when the checks pass. A PR whose merge restarts pods says so first, and stays manual.
7. **After a merge** the default branch's checks are watched. If they fail, automatic merges stop in that repository,
   a revert PR is opened, and the owner gets a push. The revert is not merged automatically.
8. **Switch and record.** One setting turns automatic merging off everywhere; it starts in a "would merge" mode that
   only reports. Every decision is logged with its class, gates and verdict.

### Out of scope

- Renovate PRs and any change to the Hermes policy. Joining both policies comes when Hermes is replaced.
- Automatic merges in `cluster/`, whatever the change. Reconsider with 30 days of "would merge" reports.
- Cluster mutations outside git (a sync, a restart): the mutation requests of principle 4 are separate work.
- A new inbox app: the phone gets ntfy and GitHub (decision 2026-12-15).
- Making builds faster, for example publishing the image a PR already tested. Worth doing, but a containers task.

## Decisions

### Accepted by the owner

- 2026-12-15: merges follow the Hermes pattern: separate approver identity, written policy read from `main`, rulesets.
- 2026-12-15: pushing and approving are separate accounts, enforced by GitHub (principle 5).
- 2026-12-18: agents may open PRs without asking for work in a plan the owner approved.
- 2026-12-18: squash merging only and signed commits, in the default settings for new repositories.

### Proposed, not yet confirmed

- The three classes and the owner's list above, with class B limited to agent-platform and containers at first.
- dev-workspace gets the agent account's token and signing key in place of the owner's.
- The reviewer runs on the other provider than the author where possible (Codex reviews Claude's work and the reverse).
- `rudi-the-brain` stays the approver for this policy too, so no third account is needed.
- Limits: 400 changed lines without lock files, 10 automatic merges per repository and day.
- Two weeks in "would merge" mode, class A live first, class B after 10 correct reports.
- Decisions go into `idea.md` in a PR of their own, so that the code beside them does not wait.

## Alternatives considered

- **Agents merge their own PRs once the checks pass.** Rejected: the author would approve its own work, and an agent
  misled by something it read could merge it. On 2026-12-18 a PR with green checks broke the release build (containers#856)
  and one with green checks blocked Argo CD (home-ops#6784).
- **Only GitHub auto-merge, no policy.** Rejected as the whole answer: it needs an approval for every PR, which is today's
  waiting. It is part of the solution for class C.
- **Let Hermes judge these PRs too.** Rejected: its policy excludes implementation PRs, it does not run the real CLIs
  (principle 1) and it is to be replaced.
- **Risk judged by a model instead of by path.** Rejected for deciding who merges: it can be talked into a lower class. The
  review may only raise a class.
- **palantir/policy-bot.** Not now: deterministic rules only, and one more service to run. It stays an option for the gates.
- **Remove the approval from the ruleset for some repositories.** Rejected: any leaked agent token could then merge.

## Risks

- **A PR carries text that steers the reviewer** (from a web page or a dependency). Impact: a bad change passes class B.
  Mitigation: the class comes from paths, the reviewer is read-only and sees PR text as data, and the plan comes from
  `main`. Remaining risk accepted for B, where nothing deploys.
- **The approver's token leaks.** Impact: it can approve anything, class C too, because GitHub does not know the classes.
  Mitigation: only the merging step holds it, never an author's or reviewer's session. Detection: every approval without
  a matching record raises a push. This also holds for Hermes today.
- **Class B reaches the cluster after all.** A merged containers image goes live only through a home-ops PR, which is
  class C. If that ever becomes automatic, containers moves to C.
- **Green checks, broken result,** as twice on 2026-12-18. Mitigation: watching the default branch after the merge, and
  stopping. The Argo CD case was class C and needs a check of its own in home-ops.
- **The owner approves class C without reading,** because it is one tap. Mitigation: impact first, restarts stay manual.
- **More subscription use** through reviews. Mitigation: class B only, a size limit, and no review when the quota is low;
  the PR then waits for the owner.
- **The switch to the agent account breaks work** that needs the owner's rights. Detection: in the "would merge" weeks.

## Failure behaviour

| What happens | Result |
|---|---|
| A gate fails or cannot be read | No merge; the PR goes to the owner with the reason |
| New push after the review | The approval is dismissed (ruleset); class and review start again |
| The reviewer gives no verdict within 30 minutes, or a usage limit stops it | The PR goes to the owner |
| Two PRs are ready at once | One at a time; the second is checked again on the new `main` |
| The policy file is missing or does not parse | Nothing merges anywhere; one push |
| The checks on `main` fail after a merge | Stop in that repository, revert PR, push |

## Open questions

- [ ] **Where do the gate script and the approver's token run?** (a) A GitHub Actions workflow in `github-workflows`: little
  to run, logs on GitHub, but the token becomes a repository secret that a changed workflow could read. (b) A pod in the
  cluster with its own credential: the token stays apart from the repositories, at the cost of one more workload. I lean
  to (b), as a small job without a model.
- [ ] **Where does the reviewer run?** In a Paseo pod started by Hub's GitHub trigger (Hub is untested), or as a job the
  gate script starts. The outcome changes the plan's order: with Hub, its trial comes first.
- [ ] **Does GitHub's "extra approval for unattributed changes"** (on in every ruleset) ask for a second approval on agent
  PRs? If it does, it is turned off where the agent account is the author, or that account's email is linked. To be tried
  on one PR.
- [ ] **Is A plus B worth building at 29 %?** If not, items 1 and 6 alone (agent account, one-tap approval) give much of the
  benefit for little work, and the rest waits. They come first in either case.

## Verification of this draft

A local pass by the author on 2026-12-18, not an independent review. Found and corrected: the first estimate ("roughly
half of the PRs") was wrong, measured 29 %; the first class B included claude-plugins, whose content is agent rules
(principle 6); the risk of the approver's token was missing. The status stays Draft until the owner accepts it.
