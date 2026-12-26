# Tasks: hardening of the agent pods

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.
The state lives on the branch `docs/hardening-state` and reaches `main` with the plan's PRs.

- [ ] T01 `pr-comments` and the rules (H5)
- [ ] T02 `drift-check` (H4)
- [ ] T03 Image
- [ ] T04 Agent pods on the new image
- [ ] H01 Merge T01 to T04
- [ ] H02 Turn on the pushes of `drift-check`
- [ ] T05 Egress allow list from the survey (H1)
- [ ] T06 Egress: rudi and trial pods
- [ ] T07 Egress: Hermes workspaces
- [ ] T08 Egress: `dev-workspace`
- [ ] H03 Merge and check the egress rollouts
- [ ] T09 User namespaces: agent pods (H2)
- [ ] T10 User namespaces: `dev-workspace`
- [ ] H04 Merge T09 and T10
- [ ] T11 Measure the agent pods (H3)
- [ ] T12 Priority classes, quota and limit range
- [ ] H05 Merge T12
- [ ] T13 Tokens: research (H6)
- [ ] H06 Decide on the tokens
- [ ] T14 Results

## T01 — `pr-comments` and the rules (H5)

- Status: planned. Grade: strong. Dependencies: none.
- Files: agent-platform `scripts/pr-comments`, `scripts/pr-comments.md`, `scripts/test-pr-comments.sh`, `agent-rules/reviewer.md`,
  `agent-rules/orchestrator.md`, `agent-rules/sub-agent.md`, `.github/workflows/` (CI runs the new test), `AGENTS.md` (the list of checks).
- Change: as in plan.md, "H5". Conversation comments, review comments and review bodies; the four accounts by login and type; the count of
  left-out items; `--since` for reply rounds; exit 2 on any GitHub error or cut-off page.
- Checks: tests with faked answers: each allowed account; a stranger; `mmalyska[bot]` as Bot and `bendo-bot` as User (both left out); paging;
  a GitHub error; `--since`. `shellcheck`. A grep shows no `gh api .../comments` left in `agent-rules/`.
- Done: PR open, green, reviewed.

## T02 — `drift-check` (H4)

- Status: planned. Grade: standard. Dependencies: none.
- Files: agent-platform `scripts/drift-check`, `scripts/drift-reference.json`, `scripts/drift-check.md`, `scripts/test-drift-check.sh`,
  `.github/workflows/`, `AGENTS.md`.
- Change: as in plan.md, "H4". Log only unless `DRIFT_CHECK_NOTIFY=1` (P2). Before writing the reference: read in the trial pod, read-only,
  which files Paseo 0.21.5 keeps its plugin settings in.
- Checks: tests with a temporary home: no drift (no output), one changed key (one line), a missing file ("not set"), a changed root-owned
  file (checksum line), the push only with the switch on. `shellcheck`.
- Done: PR open, green, reviewed.

## T03 — Image

- Status: planned. Grade: standard. Dependencies: T01 and T02 merged.
- Files: containers `apps/dev-workstation/Dockerfile` (`AGENT_PLATFORM_SHA`, two `install` lines), `apps/dev-workstation/ci/goss.yaml`.
- Checks: CI (build and Goss on amd64 and arm64): both scripts present and executable, the reference file readable.
- Done: PR open, green, reviewed.

## T04 — Agent pods on the new image

- Status: planned. Grade: standard. Dependencies: T03 merged and the image published.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml` (digest), `charts/workspace/files/startup.sh` (run `drift-check` before
  `sshd` when it exists, never failing the start), `charts/workspace/values.yaml` (the switch of P2, off).
- Checks: `task lint:manifests -- agent-workspaces`; the image's revision label. After the merge: the four pods on the new digest, one
  `drift-check` line in each pod's log.
- Done: PR open, green, reviewed. Merging restarts the four pods.

## H01 — Merge T01 to T04

- Status: planned. Owner: **owner**. Dependencies: T01 to T04, in order.

## H02 — Turn on the pushes of `drift-check`

- Status: planned. Owner: **owner**. Dependencies: a week after H01. The agent shows what the logs said; the owner says yes or no; a yes is
  one value in home-ops (a small PR, task of this plan).

## T05 — Egress allow list from the survey (H1)

- Status: planned. Grade: strong. Dependencies: the survey of home-ops `cilium-observability-egress` ended (2026-12-30).
- Files: agent-platform `docs/plans/hardening/egress.md`.
- Change: per workspace, every destination seen in the survey: allowed (with who needs it) or blocked (with why). The in-cluster list of D7,
  the Paseo needs of the home-ops TODO item, and the LAN exceptions of `dev-workspace` (D5) with their addresses as names, not numbers, where
  the repository's rules ask for it.
- Done: PR open, reviewed.

## T06 — Egress: rudi and trial pods

- Status: planned. Grade: strong. Dependencies: T05 merged.
- Files: home-ops `charts/workspace/templates/` (the policy template), `charts/workspace/values.yaml`, `cluster/apps/ai/agent-workspaces/values.yaml`,
  `.plans/cilium-observability-egress/tasks.md` (3.1 to 3.3 moved here, D4), `docs/src/k8s/agent-workspaces.md`.
- Checks: `task lint:manifests -- agent-workspaces`; the rendered policy; after the merge, from both pods: GitHub, Anthropic and ChatGPT
  answer, the gateway and a load-balancer address do not, an unlisted in-cluster service does not; a review by rudi and a chat in the trial
  pod work.
- Done: PR open, green, reviewed. Impact: both pods lose the LAN and unlisted services at once; no restart.

## T07 — Egress: Hermes workspaces

- Status: planned. Grade: standard. Dependencies: T06 merged and a week without an unexpected drop.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, `docs/src/k8s/agent-workspaces.md`.
- Checks: as T06, plus a Hermes run.
- Done: PR open, green, reviewed.

## T08 — Egress: `dev-workspace`

- Status: planned. Grade: strong. Dependencies: T07 merged and a week without an unexpected drop.
- Files: home-ops `cluster/apps/system/dev-workspace/values.yaml`, `docs/src/k8s/dev-workspace.md`, `.plans/TODO.md`, `.archive/TODO.md`.
- Checks: as T06, plus: `talosctl -n <node> version` and the `argocd` CLI work; another LAN address does not.
- Done: PR open, green, reviewed. Impact: this kind of session loses the LAN at once, apart from the listed exceptions.

## H03 — Merge and check the egress rollouts

- Status: planned. Owner: **owner**. Dependencies: T06, T07, T08, each in turn.

## T09 — User namespaces: agent pods (H2)

- Status: planned. Grade: strong. Dependencies: T04 merged.
- Files: home-ops `charts/workspace/templates/deployment.yaml`, `charts/workspace/values.yaml`, `cluster/apps/ai/agent-workspaces/values.yaml`,
  `docs/src/k8s/agent-workspaces.md`.
- Change: `hostUsers` per workspace; first PR: the trial pod only; second PR: the other three, after the trial pod's checks passed.
- Checks: the list in plan.md, "H2", on the trial pod; then the pods start and rudi reviews.
- Done: both PRs open, green, reviewed. Each restarts the pods it changes.

## T10 — User namespaces: `dev-workspace`

- Status: planned. Grade: standard. Dependencies: T09 complete.
- Files: home-ops `cluster/apps/system/dev-workspace/values.yaml`, `docs/src/k8s/dev-workspace.md`.
- Checks: as T09 on `dev-workspace`. Impact: restarts `dev-workspace`, which ends its sessions.
- Done: PR open, green, reviewed.

## H04 — Merge T09 and T10

- Status: planned. Owner: **owner**. Dependencies: T09, T10.

## T11 — Measure the agent pods (H3)

- Status: planned. Grade: standard. Dependencies: none.
- Files: agent-platform `docs/plans/hardening/sizing.md`.
- Change: read-only from Prometheus, since 2026-12-18: requests, limits, peak and 95th percentile of memory and CPU per agent pod, and the
  sum; a proposal for the quota, the limit range and new requests.
- Done: PR open, reviewed.

## T12 — Priority classes, quota and limit range

- Status: planned. Grade: standard. Dependencies: T11 merged.
- Files: home-ops `cluster/apps/ai/agent-workspaces/templates/` (both `PriorityClass`es, `ResourceQuota`, `LimitRange`),
  `charts/workspace/templates/deployment.yaml` and `values.yaml` (`priorityClassName`), `cluster/apps/ai/agent-workspaces/values.yaml`,
  `cluster/apps/system/dev-workspace/values.yaml`, `docs/src/k8s/agent-workspaces.md`.
- Checks: `task lint:manifests` for both apps; after the merge the pods carry their class; the quota's `used` is below its `hard`; the
  eviction test of the spec (two pods above their requests on one node) only with the owner's yes, since it puts a node under memory pressure.
- Done: PR open, green, reviewed. Changing `priorityClassName` restarts the four agent pods and `dev-workspace`, which ends its sessions.

## H05 — Merge T12

- Status: planned. Owner: **owner**. Dependencies: T12.

## T13 — Tokens: research (H6)

- Status: planned. Grade: strong. Dependencies: none.
- Files: agent-platform `docs/research/agent-tokens.md`, `docs/README.md`.
- Done: PR open, reviewed, with a recommendation.

## H06 — Decide on the tokens

- Status: planned. Owner: **owner**. Dependencies: T13.

## T14 — Results

- Status: planned. Grade: standard. Dependencies: all others.
- Files: this file, `docs/handoff.md`, `docs/README.md`; the plan's scope block gets `closed:`.
- Done: each success criterion of the spec has a result; open points are listed.
