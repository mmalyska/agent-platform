# Small tools and tidying

**Date:** 2026-12-21
**Status:** Closed 2026-12-21, nothing merged. It was the review test of the merge policy ([results](../merge-policy/stage-3/tasks.md#tests), G4 to G7). Tasks: [tasks.md](tasks.md).

## Scope

Anything else goes back to the owner as a change of this plan.

```yaml
closed: 2026-12-21
repositories:
  mmalyska/agent-platform:
    - scripts/plan-status
    - scripts/test-plan-status.sh
    - scripts/test-all
    - scripts/README.md
    - docs/plans/small-tools/tasks.md
  mmalyska/containers:
    - apps/s3-bucket-cleaner/README.md
  mmalyska/home-ops:
    - cluster/apps/home-automation/openwakeword/values.yaml
secrets: none
deploys: openwakeword, with new memory settings
restarts: openwakeword (seconds; the wake word does not work meanwhile)
merges_by_agents: none
checks: CI, and the checks of each task
rollback: revert the pull request
```

## Objective

Four small pieces of work that were left lying about: an overview of open tasks over all plans, one command for all script tests, a README for an
image that has none, and memory settings that match what a program uses.

## Rules for the result

- **Scripts** need only what the agent image has (bash, `jq`, `yq`, `git`, Python's standard library), pass `shellcheck`, and have a test.
- **Nothing is left out silently.** What a script cannot read, it names on stderr, and it ends with 1. It still prints the rest.
- **A README describes what the code does today,** not what it should do. What can delete or lose data is said first.
- **Memory:** the request is the highest use of the last 14 days plus a quarter, the limit three times that use, both rounded up to the next 8 MiB
  and written in `Mi`. Nothing else in the file changes.

## Order

The tasks do not depend on each other.
