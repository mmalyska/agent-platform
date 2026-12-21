# Tasks: small tools and tidying

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete.

- [ ] T01 README for s3-bucket-cleaner
- [ ] T02 Overview of open tasks
- [ ] T03 Memory of openwakeword
- [ ] T04 One command for all script tests

## T01 — README for s3-bucket-cleaner

- Status: planned. Grade: standard.
- Files: containers `apps/s3-bucket-cleaner/README.md`.
- Change: what the image does, its three settings (`BUCKET`, `S3_PREFIX`, `OLDER_THAN`) with an example, which permissions in S3 it needs, its tags and
  platforms. In the form of the README of `nextcloud`.
- Checks: each statement compared with `entrypoint.sh` and `metadata.json`.

## T02 — Overview of open tasks

- Status: planned. Grade: standard.
- Files: agent-platform `scripts/plan-status`, `scripts/test-plan-status.sh`, `scripts/README.md`.
- Change: `plan-status [folder]` reads each `tasks.md` below a folder (default `docs/plans`), also in subfolders, and prints one line per
  file: its path, the number of finished tasks, the number of all tasks. Tasks are the lines `- [ ]` and `- [x]`. The README lists the scripts of the folder
  in one line each.
- Checks: `shellcheck`; the test covers finished and open tasks, a subfolder, and a `tasks.md` without any task, which counts as one that it cannot read.

## T03 — Memory of openwakeword

- Status: planned. Grade: standard.
- Files: home-ops `cluster/apps/home-automation/openwakeword/values.yaml`.
- Change: the memory request and limit of the container `maniek` follow the plan's rule. Highest use in the 14 days to 2026-12-21, from Prometheus: 50 MiB.
  That gives a request of `64Mi` (today `200Mi`) and a limit of `152Mi` (today `1Gi`).
- Checks: `task lint:manifests -- openwakeword`; the rendered diff shows only the two values.

## T04 — One command for all script tests

- Status: planned. Grade: standard.
- Files: agent-platform `scripts/test-all`.
- Change: `scripts/test-all` runs `shellcheck` over the shell scripts of the folder and then every `scripts/test-*.sh` and `scripts/test-*.py`. It
  goes on after a failure, names each one that failed at the end, and ends with 1 if there was any.
- Checks: `shellcheck`; one run with everything green and one with a test that fails.
