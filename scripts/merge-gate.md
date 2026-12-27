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

**What it does not see:** whether the change is right, whether a file belongs to the *task* (only to the plan), and a check that GitHub
has not started yet and that the list does not require.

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

It needs `gh`, logged in as an account that can read the repositories, and `yq`. It only reads. Tests:
`python3 scripts/test-merge-gate.py` (GitHub's answers are faked).
