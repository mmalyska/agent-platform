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
- [ ] T06 Egress: trial pod, then rudi pod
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
- Ready for the owner: PR open, green, reviewed. Done: merged.

## T02 — `drift-check` (H4)

- Status: planned. Grade: standard. Dependencies: none.
- Files: agent-platform `scripts/drift-check`, `scripts/drift-reference.json`, `scripts/drift-check.md`, `scripts/test-drift-check.sh`,
  `.github/workflows/`, `AGENTS.md`.
- Change: as in plan.md, "H4". Log only unless `DRIFT_CHECK_NOTIFY=1` (P2). Before writing the reference: read in the trial pod, read-only,
  where Paseo 0.21.5 keeps its plugin settings and the setting that gives agents its own tools.
- Checks: tests with a temporary home: no drift (one `no drift` line, no push), one changed key (one line), Paseo's agent-tools setting
  changed (one line), a missing file ("not set"), a changed root-owned file (checksum line), the push only with the switch on, and a dummy
  secret in a changed hook command that appears neither in the log line nor in the push. `shellcheck`.
- Ready for the owner: PR open, green, reviewed. Done: merged.

## T03 — Image

- Status: planned. Grade: standard. Dependencies: T01 and T02 merged.
- Files: containers `apps/dev-workstation/Dockerfile` (`AGENT_PLATFORM_SHA`, two `install` lines), `apps/dev-workstation/ci/goss.yaml`.
- Checks: CI (build and Goss on amd64 and arm64): both scripts present and executable, the reference file readable.
- Ready for the owner: PR open, green, reviewed. Done: merged.

## T04 — Agent pods on the new image

- Status: planned. Grade: standard. Dependencies: T03 merged and the image published.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml` (digest), `charts/workspace/files/startup.sh` (run `drift-check` before
  `sshd` when it exists, never failing the start), `charts/workspace/values.yaml` (the switch of P2, off).
- Checks: `task lint:manifests -- agent-workspaces`; the image's revision label. After the merge: the four pods on the new digest, one
  `drift-check: no drift` line (or a listed difference) in each pod's log. H5 live: a scratch PR with a comment by an account not on the
  list (for example a workflow's `github-actions[bot]` comment), read through `pr-comments` by rudi's review and by an orchestrator chat;
  neither mentions it, and `pr-comments` reports one item left out.
- Done: merged, and the checks after the merge passed. Merging restarts the four pods.

## H01 — Merge T01 to T04

- Status: planned. Owner: **owner**. Dependencies: T01 to T04, in order.

## H02 — Turn on the pushes of `drift-check`

- Status: planned. Owner: **owner**. Dependencies: a week after H01. The agent shows what the logs said; the owner says yes or no; a yes is
  one value in home-ops (a small PR, task of this plan). **That PR changes the pods' environment, so its merge restarts the four agent
  pods**; merge it when they are idle. The controlled drift test rides on that restart: before the merge, the owner switches one Paseo
  plugin setting by hand in the trial pod and leaves it changed; after the restart, the trial pod sends exactly one push, with no values;
  then the owner switches the setting back. The other three pods send nothing.

## T05 — Egress allow list from the survey (H1)

- Status: planned. Grade: strong. Dependencies: the survey of home-ops `cilium-observability-egress` ended (2026-12-30).
- Files: agent-platform `docs/plans/hardening/egress.md`.
- Change: per workspace, every destination seen in the survey: allowed (with who needs it) or blocked (with why). The in-cluster list of D7,
  the Paseo needs of the home-ops TODO item, and the LAN exceptions of `dev-workspace` (D5). **By role only** ("the Talos API of the
  nodes", "the Argo CD address", "the LAN gateway"): no private host name, domain or address goes into this public repository. The
  addresses go only into home-ops values in T06 to T08, as that repository's rules allow.
- Ready for the owner: PR open, reviewed. Done: merged.

## T06 — Egress: trial pod, then rudi pod

- Status: planned. Grade: strong. Dependencies: T05 merged, and T04 complete (D2: H5 and H4 live first).
- Files: home-ops `charts/workspace/templates/` (the policy template), `charts/workspace/values.yaml`, `cluster/apps/ai/agent-workspaces/values.yaml`,
  `.plans/cilium-observability-egress/tasks.md` (3.1 to 3.3 moved here, D4), `docs/src/k8s/agent-workspaces.md`.
- Change: two PRs (P5). First the trial pod's policy alone; after its checks passed, the rudi pod's.
- Checks: `task lint:manifests -- agent-workspaces`; the rendered policy; after each merge, from that pod: GitHub, Anthropic and ChatGPT
  answer, the gateway and a load-balancer address do not, an unlisted in-cluster service does not; a chat in the trial pod (first PR) and a
  review by rudi (second PR) work.
- Done: both merged, and the checks after each merge passed. Impact: each PR cuts its pod off the LAN and unlisted services at once; no restart.

## T07 — Egress: Hermes workspaces

- Status: planned. Grade: standard. Dependencies: T06 complete and a week without an unexpected drop.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, `docs/src/k8s/agent-workspaces.md`.
- Checks: as T06, plus a Hermes run.
- Done: merged, and the checks after the merge passed.

## T08 — Egress: `dev-workspace`

- Status: planned. Grade: strong. Dependencies: T07 complete and a week without an unexpected drop.
- Files: home-ops `cluster/apps/system/dev-workspace/values.yaml`, `docs/src/k8s/dev-workspace.md`, `.plans/TODO.md`, `.archive/TODO.md`.
- Checks: as T06, plus: `talosctl -n <node> version` and the `argocd` CLI work; another LAN address does not.
- Done: merged, and the checks after the merge passed. Impact: this kind of session loses the LAN at once, apart from the listed exceptions.

## H03 — Merge and check the egress rollouts

- Status: planned. Owner: **owner**. Dependencies: T06, T07, T08, each in turn.

## T09 — User namespaces: agent pods (H2)

- Status: planned. Grade: strong. Dependencies: H03 (egress complete, D2).
- Files: home-ops `charts/workspace/templates/deployment.yaml`, `charts/workspace/values.yaml`, `cluster/apps/ai/agent-workspaces/values.yaml`,
  `docs/src/k8s/agent-workspaces.md`.
- Change: `hostUsers` per workspace; first PR: the trial pod only; second PR: the other three, after the trial pod's checks passed.
- Checks: the whole list in plan.md, "H2", **on each of the four pods**: the uid map shows a high host range, files on home and source keep
  uid 1000, `sshd`, Paseo, a Verified commit, a VolSync backup and a test restore of one file. Plus a review by rudi and a Hermes run.
- Done: both PRs merged, and the checks passed on all four pods. Each restarts the pods it changes.

## T10 — User namespaces: `dev-workspace`

- Status: planned. Grade: standard. Dependencies: T09 complete (its checks passed on all four pods).
- Files: home-ops `cluster/apps/system/dev-workspace/values.yaml`, `docs/src/k8s/dev-workspace.md`.
- Checks: the list of T09 on `dev-workspace`, plus `talosctl`, `argocd` and `terraform` still work. Impact: restarts `dev-workspace`, which ends its sessions.
- Done: merged, and the checks passed.

## H04 — Merge T09 and T10

- Status: planned. Owner: **owner**. Dependencies: T09, T10.

## T11 — Measure the agent pods (H3)

- Status: planned. Grade: standard. Dependencies: two full weeks of data (from 2026-12-18, so not before 2027-01-01).
- Files: agent-platform `docs/plans/hardening/sizing.md`.
- Change: read-only from Prometheus, over at least two weeks: requests, limits, peak and 95th percentile of memory and CPU per agent pod
  and for `dev-workspace`, and the sum; a proposal for the quota, the limit range and new requests.
- Ready for the owner: PR open, reviewed. Done: merged.

## T12 — Priority classes, quota and limit range

- Status: planned. Grade: standard. Dependencies: T11 merged, and H04 (user namespaces complete, D2).
- Files: home-ops `cluster/apps/ai/agent-workspaces/templates/` (both `PriorityClass`es, `ResourceQuota`, `LimitRange`),
  `charts/workspace/templates/deployment.yaml` and `values.yaml` (`priorityClassName`), `cluster/apps/ai/agent-workspaces/values.yaml`,
  `cluster/apps/system/dev-workspace/values.yaml`, `docs/src/k8s/agent-workspaces.md`.
- Checks: `task lint:manifests` for both apps; after the merge the pods carry their class; the quota's `used` is below its `hard`; the
  eviction test of the spec (two pods above their requests on one node) only with the owner's yes, since it puts a node under memory pressure.
- Done: merged, and the checks after the merge passed. Changing `priorityClassName` restarts the four agent pods and `dev-workspace`, which ends its sessions.

## H05 — Merge T12

- Status: planned. Owner: **owner**. Dependencies: T12.

## T13 — Tokens: research (H6)

- Status: planned. Grade: strong. Dependencies: none.
- Files: agent-platform `docs/research/agent-tokens.md`, `docs/README.md`.
- Ready for the owner: PR open, reviewed, with a recommendation. Done: merged.

## H06 — Decide on the tokens

- Status: planned. Owner: **owner**. Dependencies: T13.

## T14 — Results

- Status: planned. Grade: standard. Dependencies: all others.
- Files: this file, `docs/handoff.md`, `docs/README.md`; the plan's scope block gets `closed:`.
- Done: each success criterion of the spec has a result; open points are listed.
