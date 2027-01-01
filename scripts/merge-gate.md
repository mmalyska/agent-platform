# merge-gate

[merge-gate](merge-gate) decides whether `rudi-the-brain` **may** approve a pull request. It is a script and uses no model. rudi runs it
before each review and then decides whether it **should** approve. [review-watch](review-watch.md) runs it again after an approval. Stage 3 of
the [merge policy](../docs/plans/merge-policy/stage-3/plan.md).

```sh
merge-gate <owner/name> <number> [--json]
```

| Exit | Verdict | Meaning |
|---|---|---|
| 0 | `may-approve` | Every check passed |
| 1 | `may-not-approve` | At least one did not; the lines say which and why |
| 2 | `error` | It could not tell: GitHub did not answer, a list was cut off, a new commit arrived meanwhile. Counts as no |

It takes three kinds of pull request, by author: a **plan's** (below), a **Renovate PR** by `bendo-bot[bot]`, and the **recovery PR of
a Renovate merge** by `agent-rosie` (see "Renovate PRs"). `--json` names it: `"kind": "plan" | "renovate" | "renovate-recovery"`.

## A plan's pull request

| Check | Passes when |
|---|---|
| repository | It is in [repositories.yaml](../agent-rules/repositories.yaml) and not `off` (`report`, `approve` or `merge`) |
| pull request | Open, not a draft, into the default branch, by `agent-rosie`, without the label `do-not-merge` |
| plan | The description has one line `Plan: <owner>/<repository>:<path of plan.md>` and one line `Task: T03`. The plan is on the default branch of a listed repository, on a path that is only the owner's in `CODEOWNERS`, not closed, and its `tasks.md` has the task |
| scope | Every changed file, and the old name of a renamed one, matches the plan's scope for this repository |
| commits | Verified, by `agent-rosie`, no AI attribution in them or in the description |
| CI | The latest run of every check ended with success, skipped or neutral, and the required ones are there |
| ruleset | The default branch asks for a code owner's approval and for approval of the last push, and drops old approvals |

A file on the owner's path is a note, not a failure: GitHub then asks for the owner's approval as well.

**What keeps a PR from a merge by an agent** (stage 4) is a note too, since rudi may still approve it and the owner merges: a file on
the owner's path, one that matches the repository's `hold_paths`, one outside its `merge_paths` (when set). The gate also reads the
switch, `merging: on|off` at the top of the list (no line is `off`; any other value is an error). `--json` gives them to
[merge-pr](merge-pr.md): `"merging": true|false` and `"merge": {"owner_files": [...], "held": [...], "outside_merge_paths": [...]}`.

**The PR that archives its own plan** (home-ops: `git mv .plans/<slug> .archive/.plans/<slug>`) names the plan where it is on the
default branch, not its archive path. When it moves that `plan.md` to `.archive/` + the same path, the gate also counts as in scope: the
plan's folder, its new place under `.archive/`, and the list of plans next to the folder and in the archive (`list.md`; home-ops
`.plans/list.md` and `.archive/.plans/list.md`). Only for a plan in the PR's own repository. Every other file still needs the scope.

**`wait`** (the owner's decision of 2026-12-30): when the only failure is CI and every problem there is a check that has not ended or
not reported yet (still running or queued, a pending status, a required check that has not reported so far), the gate says so on a line
of its own, `- wait ...`, and `--json` has `"wait": true`. The verdict stays `may-not-approve`, so [merge-pr](merge-pr.md) refuses as for
any other no. rudi waits and runs the gate again, and sends no review while it lasts ([reviewer.md](../agent-rules/reviewer.md), step 1):
on agent-platform #79 a review came 7 seconds after the push, before GitHub had created the runs of the required checks, and asked for
changes. A failed check or any other failure, also next to a running one, is no wait. The plan's path does not read whether GitHub
reports the PR mergeable (only the Renovate path does), so a conflict is not a failure of the gate there.

**What it does not see:** whether the change is right, whether a file belongs to the *task* (only to the plan), and a check that GitHub
has not started yet and that the list does not require.

## Renovate PRs

Stage 5 of the merge policy ([plan](../docs/plans/merge-policy/stage-5/plan.md), "rudi reviews by the policy", D3, D6). The
[Renovate policy](../agent-rules/renovate-policy.md) takes the place of the plan. Its YAML block (the denylist and the daily limit) is
read from the default branch of agent-platform at every run, like repositories.yaml; a copy on a branch is never read. The daily
limit, `merges_per_repository_per_day`, is optional: without the key there is no limit (the owner's decision of 2026-12-30); a key
that is there must be a whole number, 0 or more, or the gate ends with an error. The gate checks it; `renovate-merge` applies it.

**The repository's `renovate` setting decides, not `mode`,** for both kinds. The gate reads the PR first to know its kind, also when
`mode` and `renovate` are both off. `off` (or no line, or not listed) is "renovate off: send no review" and nothing else is asked; `report` and `merge` go on. The first line names the setting (`renovate merge`) in place of the
mode. A plan's PR in the same repository still follows `mode`, and with `mode: off` gets no review.

| Check | A PR by `bendo-bot[bot]` passes when (G1, G2, G3, G5, and the revert rule) |
|---|---|
| repository | `renovate` is `report` or `merge` |
| pull request | Open, not a draft, into the default branch, from a `renovate/` branch, without the label `do-not-merge` |
| commits | Every commit by `bendo-bot[bot]` and Verified |
| denylisted paths | No changed file (nor the old name of a renamed one) matches the policy's `paths` for `"*"` or this repository, unless its `not_paths` takes it off; and none is only `mmalyska`'s in `CODEOWNERS` |
| denylisted dependencies | No `match` of the policy's `dependencies` is found, ignoring case, in the branch name or the title. rudi still checks the diff against every `name` |
| reverted before | No merged recovery PR of this repository (by `agent-rosie`, `Policy: renovate`, see below) whose `Revert-of:` names a PR by `bendo-bot[bot]` with the same head commit, or whose every non-trivial added line this PR adds again, file by file (see below). Else `FAIL reverted before: recovery PR #<r> reverted #<n>, the same update (the same head commit <sha>` or `it adds again all <k> lines #<n> added: <file>: <k>, e.g. <line>; ...): leave it to the owner` |
| CI | As for a plan's PR, and GitHub reports the PR mergeable |
| ruleset | As for a plan's PR |

**Reverted before** (stage 5, T12; seen in test N7: Renovate opened #57, the same branch, title and head as #55, minutes after recovery PR #56 reverted #55, and rudi approved it). The gate looks at the recovery PRs **merged in the last 90 days** (by their merge time, so a recent comment on an older one does not bring it back), found as merge-pr finds its pauses: GitHub's search (`repo:<owner/name> is:pr is:merged author:agent-rosie "Policy: renovate" in:body merged:>=<date>`) covers the window, and since the search may not have indexed a PR merged minutes ago, the PRs closed in the last 7 days are listed as well, the most recently updated first, until a page reaches past them. That reads home-ops, which closes more than 1,000 PRs in 90 days, in a few calls. A search GitHub marks incomplete, one that finds more than the 1,000 results it gives, or a hit without its merge time is an error (no review), never a guess. For each recovery PR it reads the PR its `Revert-of:` names.

**The same update** (T09, the owner's decision of 2027-01-01): the reverted PR had the same head commit, or this PR adds every non-trivial line the reverted PR added, per file: for every file the reverted PR changed, its added lines are a subset of this PR's added lines in that path. Lines are compared with the surrounding whitespace trimmed; a line with no letter or digit (blank, braces, punctuation) does not count. The added lines come from the `patch` of GitHub's PR files API (`pulls/<n>/files`, all pages; a list shorter than the PR's `changed_files` is an error). A deleted file adds nothing. Branch and title do not count: a group or digest update keeps them for every later version (home-ops' `renovate/azerothcore`, "update azerothcore group"), so after recovery #6922 reverted #6917, that rule refused #6925, which re-offered #6917's four digests, and would have refused every later azerothcore update for 90 days. So a rebased re-offer (a new head, the same lines) is refused, and so is a grown group that keeps the reverted lines plus a new package, or a lockfile that has the reverted pin again among other changes; a newer version (other digests, another pin) passes. A PR that changes none of the reverted PR's files is not the same update. GitHub gives no `patch` for a large or binary file. A file of the reverted PR without `patch` whose `additions` is 0 (a binary lockfile, say) has nothing to find again and is skipped. One with additions cannot be compared, whether this PR changes it or not, and neither can a file this PR changes without `patch`. A file that can be compared and whose lines this PR lacks proves a difference, whatever cannot be compared. Without such a proof, a file that cannot be compared ends the gate with an error (no review, the owner decides), never a guess (rudi, review 2 of #96). A reverted PR that added no line with a letter or digit is an error when this PR changes its files. There is no owner override: the owner merges such a PR by hand. Why 90 days: Renovate offers a reverted version again within minutes or at its next runs, for as long as it is the newest; within weeks a newer version comes out and changes the lines, and the owner has written `Resume` long before. A newer version, or another dependency, is not held. The owner merges the reverted version by hand if it is fixed after all.

No `Plan:` line is read: what the description says is data. rudi judges G6 to G8 and the denylist again from the diff.

**The recovery PR of a Renovate merge** is a PR by `agent-rosie` with a line `Policy: renovate` (merge-watch opens it). The plan's
`mode` is not read, so it passes where `mode` is `off`:

| Check | Passes when |
|---|---|
| repository | `renovate` is `report` or `merge` |
| pull request | Open, not a draft, into the default branch, without the label `do-not-merge` |
| recovery | Exactly one line `Policy: renovate` and one `Revert-of: <owner/repo>#<n>`, no `Plan:` or `Task:` line; `<n>` is a PR of this repository, by `bendo-bot[bot]`, merged by `agent-rosie` |
| commits | Exactly one commit, by `agent-rosie`, Verified, no AI attribution |
| revert | The recovery commit's tree is exactly what `git revert` of that PR's merge commit (a squash merge, one parent) leaves on the recovery commit's parent: path by path, file modes included, from GitHub's git trees and blobs. A path the merge changed gets its version from before the merge; if the default branch changed it since, the gate merges the three versions with `git merge-file`, as `git revert` does. The commit changes no other path. When that result cannot be established (a conflict, a file removed or its mode changed meanwhile, a tree GitHub cuts off, a blob that does not match its name, no `git`), it fails or is an error, never a guess |
| CI | As for a plan's PR |
| ruleset | As for a plan's PR |
| setting | `renovate` is `merge`. In `report` this check fails: only `merge` may approve a recovery (D6) |

**"Would approve".** A recovery PR in `renovate: report` that passes every other check gets `may-not-approve` (exit 1), never
`may-approve`, with a line `- would-approve ...` and `"would_approve": true` in `--json`: rudi comments "Would approve" and does not
approve. A Renovate PR by `bendo-bot[bot]` in `report` is `may-approve` like a plan's PR in mode `report`: rudi tells by the setting
that it only comments.

**`wait`.** As for a plan's PR, and for both kinds, when the only failure is CI and every problem there is a check that has not ended (still running or
queued, a pending status, a required check that has not reported yet, a mergeable state GitHub has not computed), the gate says so on
a line of its own, `- wait ...`, and `--json` has `"wait": true` (the `setting` check of a recovery PR in `report` does not keep it
from waiting). rudi then waits and sends no review (a check that still runs is never
a verdict); a failed check, a conflict or any other failure is no wait.

`--json` also has `"renovate": "off" | "report" | "merge"`, `"would_approve"`, and `merge` as for a plan's PR (owner's files, `hold_paths`, `merge_paths`),
for [merge-pr](merge-pr.md).

## The scope block of a plan

The first YAML block of `plan.md` with `repositories:`. `*` stays inside one folder, `**` crosses folders. A line `closed: <date>`
ends the plan: nothing can be approved with it any more. The last pull request of a plan adds it.

```yaml
repositories:
  mmalyska/home-ops:
    - cluster/apps/monitoring/**
    - docs/src/**
# closed: 2027-01-15
```

It needs `gh`, logged in as an account that can read the repositories, and `yq`. It only reads. No repository is named in it: the
list, the policy and CODEOWNERS say everything. Tests:
`python3 scripts/test-merge-gate.py` (GitHub's answers are faked).
