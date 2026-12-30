# Agent rules

The rules for agents that carry out and review the owner's plans, in any repository. The agent image installs this folder
as `/opt/agent-rules/`, owned by root, so no agent can change them. They change by a PR that the owner merges.

| File | For |
|---|---|
| [orchestrator.md](orchestrator.md) | The chat that carries out a plan, as `agent-rosie`, and merges in mode `merge` |
| [sub-agent.md](sub-agent.md) | One task of the plan, as `agent-rosie` |
| [reviewer.md](reviewer.md) | The review of a pull request, as `rudi-the-brain`: a plan's, the owner's, and a Renovate PR or its recovery PR under the Renovate policy |
| [models.md](models.md) | Grades and models |
| [cluster.md](cluster.md) | What a pod with read access to the cluster can use, and its limits |
| [repositories.yaml](repositories.yaml) | Which repositories rudi reviews, whether it approves or only comments, and where the orchestrator merges (mode `merge`, while `merging: on`); for Renovate PRs, the key `renovate: off\|report\|merge`. Read from the default branch, not from the image |
| [renovate-policy.md](renovate-policy.md) | What rudi may approve, and the platform merge, of Renovate's PRs: the gates, the denylist, the limits, and the recovery PR of a Renovate merge. It takes the place of a plan for those PRs. Read from the default branch, not from the image |

**Merges by agents** (merge policy, stage 4): in a repository in mode `merge`, while `merging: on`, the orchestrator merges an
approved pull request with [merge-pr](../scripts/merge-pr.md) and checks the result with [merge-watch](../scripts/merge-watch.md),
which reverts a broken merge through a pull request. `merging: off` stops every merge by an agent at the next run, in every
repository; an open issue `STOP: agent merges` by `agent-rosie` or `mmalyska` does the same. Otherwise the owner merges.

**Renovate PRs** (merge policy, stage 5) come under [renovate-policy.md](renovate-policy.md) in place of a plan. Each repository's
`renovate` key in repositories.yaml, apart from `mode`, says whether rudi reviews them (`report`, `merge`) and whether they are merged
(`merge`, while `merging: on`); `off`, or no line, means neither. The Hub trigger `review-renovate` starts rudi on each Renovate PR,
and [review-watch](../scripts/review-watch.md) starts a review that is missing once the PR's checks have ended. rudi approves or leaves
the PR to the owner with a `COMMENT`, never with `REQUEST_CHANGES` or a label (reviewer.md, "Renovate PRs"), and
[renovate-merge](../scripts/renovate-merge.md) in rosie's pod merges what rudi approved, one PR at a time per repository. The recovery
PR of a Renovate merge carries `Policy: renovate`, not a plan, and has its own rule in reviewer.md.

A repository adds only what is its own in its `AGENTS.md`: its checks, where its plans and their state live, and its owner's
paths. Where the two disagree, the stricter rule wins.

The owner starts a plan with:

> Carry out `<path of the plan>` as its orchestrator. Your rules are in /opt/agent-rules/orchestrator.md.
