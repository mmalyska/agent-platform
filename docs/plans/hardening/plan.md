# Hardening of the agent pods: plan

**Date:** 2026-12-26
**Status:** Proposed. **Merging the PR that adds it approves the plan and the decisions P1 to P5.**
**Spec:** [spec.md](spec.md) (accepted 2026-12-26, #63, D1 to D7). Tasks: [tasks.md](tasks.md). State branch: `docs/hardening-state`.

## Scope

What the approval covers. Anything else goes back to the owner as a change of this plan.

```yaml
repositories:
  mmalyska/agent-platform:
    - scripts/**                                       # pr-comments, drift-check, their tests and docs
    - agent-rules/**                                   # read comments only through pr-comments
    - .github/**                                       # CI runs the new tests
    - AGENTS.md                                        # the list of checks
    - docs/**                                          # this plan's state, results, research for H6
  mmalyska/containers:
    - apps/dev-workstation/**                          # the image installs both scripts
  mmalyska/home-ops:
    - charts/workspace/**                              # egress policy, hostUsers, priority class, drift-check at start
    - cluster/apps/ai/agent-workspaces/**              # values, priority classes, quota and limit range, new digest
    - cluster/apps/system/dev-workspace/values.yaml    # egress exceptions, hostUsers, new digest
    - .plans/cilium-observability-egress/**            # record that 3.1 to 3.3 moved here (D4)
    - .plans/TODO.md                                   # the Paseo egress item, once done
    - .archive/TODO.md
    - docs/src/k8s/**                                  # agent-workspaces, dev-workspace, egress docs
secrets_new: none
secrets_changed: none (H6 changes tokens only after a separate yes of the owner)
deploys: [a new dev-workstation image, as often as a task needs one]
restarts: the four agent pods with each new image, the push switch of drift-check, hostUsers and their priority class (T04, H02, T09, T12); dev-workspace with hostUsers and its priority class (T10, T12)
access_changed: agent pods and dev-workspace lose the LAN and unlisted in-cluster services (T06 to T08); pods run in user namespaces (T09, T10)
public: nothing new
merges_by_agents: none
checks: the success criteria of the spec, per task in tasks.md
rollback: revert the PR of the task; for an egress policy also delete the CiliumNetworkPolicy if its app does not prune
```

## Objective and non-goals

**Objective:** the fence that `idea.md` decided on 2026-12-15, built and checked: H1 to H6 of the spec, in the order of
D2. **Non-goals:** gVisor and Kata, a per-domain internet allowlist, Tetragon, strangers' input as a trust tier (spec,
"Not in this spec").

## How it is built

### H5: `pr-comments` (T01)

A script in `scripts/`, installed by the image like `merge-gate`. `pr-comments <owner/name> <number> [--since <time>]`
prints the pull request's conversation comments, review comments and review bodies, oldest first, each with its author,
time and link, **only when the author is in the list**: `mmalyska`, `agent-rosie` and `rudi-the-brain` as `User`,
`bendo-bot` as `Bot`. A matching login with the wrong type is left out (as in `review-watch`). It prints how many items it
left out, never their text. GitHub errors and cut-off pages are errors (exit 2), and the reader stops, as with the gate.
`reviewer.md`, `orchestrator.md` and `sub-agent.md` replace their `gh api .../comments` commands with it and say: read
comments on a pull request only through `pr-comments`.

### H4: `drift-check` (T02)

A script in `scripts/` with a reference file beside it (`drift-reference.json`), both installed by the image. At pod
start it compares the settings an agent could change against the reference and the image:

- Paseo: `~/.paseo/config.json` (the plugins switch, the list of plugins and their sources) and the setting that gives
  agents Paseo's own tools (`idea.md`, 2026-12-16); T02 finds out in the trial pod where Paseo 0.21.5 stores each of them;
- Claude Code: `hooks` in `~/.claude/settings.json` and `~/.claude/settings.local.json`;
- Codex: `~/.codex/hooks.json` and the `hooks` and `sandbox_mode` keys of `~/.codex/config.toml`;
- the files the image installs under `/etc/claude-code/managed-settings.d/`, `/etc/codex/` and `/opt/agent-rules/`, by
  checksum (root-owned, so a difference means the image is not what git says).

A difference is one line per key: file, key, and a short hash of the expected and the found value. **Values are never
printed:** a hook command or a plugin source can contain a token. It is written to the pod's log and, after a week of log
only (P2), sent as one push through `agent-ntfy`. Nothing is changed. A missing file is "not set", not an error. **Every
run writes one line to the pod's log**, `drift-check: no drift (<n> files)` or `drift-check: <n> differences`, so a
healthy start is visible in the log while it sends no push.

### H1: egress (T05 to T08)

`charts/workspace` gets an `egress` block per workspace. Its template renders one `CiliumNetworkPolicy` per workspace,
selected by the workspace's own label (P1), so a rollout can go one pod at a time:

- kube-dns with the `dns` rule (needed for visibility and any `toFQDNs`);
- `kube-apiserver` when `kubernetesAccess` is true;
- the in-cluster list (D7): LiteLLM, Prometheus, Alertmanager, Loki, ntfy, Paseo Hub (rudi), SSH between agent pods,
  and what T05 finds; each entry with a comment saying who needs it;
- the internet: `0.0.0.0/0` except 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 100.64.0.0/10 and 169.254.0.0/16;
- LAN exceptions per workspace, each with a reason: in `dev-workspace` the Talos API on the nodes and the Argo CD
  address (D5).

T05 writes the allow list from the survey (it ends 2026-12-30) into `egress.md` in this folder, **by role, not by
address or host name**: this repository is public. The addresses live only in home-ops values, under that repository's
rules. T06 rolls out to the trial pod, checks it, then to the rudi pod (P5), T07 to the Hermes workspaces, T08 to
`dev-workspace`. Each rollout PR states its impact and is
checked from inside the pod (the curl checks of the spec) and with Hubble's drops after a week.

### H2: user namespaces (T09, T10)

`charts/workspace` gets `hostUsers` per workspace (default unchanged). T09 sets it to `false` on the trial pod first and
checks: the pod starts; files on home and source keep uid 1000; `sshd` logins work; the Paseo daemon starts and resumes;
a signed commit is Verified; a VolSync backup runs and a test restore of one file works; `/proc/self/uid_map` in the pod
maps uid 0 to a high host range, not to 0. Then the other three agent pods, **each with the same checks**. T10 does the
same for `dev-workspace`, after the checks of T09 passed on all four pods.

### H3: priority and quotas (T11, T12)

T11 measures, read-only, from Prometheus: requests, limits and the peak and 95th percentile of memory and CPU of the four
agent pods over **at least two weeks** (from 2026-12-18, so not before 2027-01-01), and of `dev-workspace`. T12 adds the classes and the quota:

- `PriorityClass` `agent-background`, value −100, and `agent-interactive`, value −10, both with
  `preemptionPolicy: Never` (P3). Services keep the default 0, so both are below every service;
- the four agent pods get `agent-background`; `dev-workspace` gets `agent-interactive` (P3);
- `ResourceQuota` and `LimitRange` in `agent-workspaces` from T11's numbers, with headroom for one more pod;
- memory requests set near the measured use, so that an agent that grows is the one above its request (spec, H3).

### H6: tokens (T13)

Research only, written to `docs/research/agent-tokens.md`: whether a fine-grained token or a GitHub App installation can
reach repositories of another personal account where the agent is a collaborator, what each can be limited to, how it
is renewed, and what it costs to run. A change of tokens is a separate yes of the owner and, if given, its own task.

## Decisions for the owner

Merging the plan accepts them as written.

| # | Decision | Why |
|---|---|---|
| P1 | One `CiliumNetworkPolicy` per workspace, selected by the workspace's label, not one per namespace | Rollout one pod at a time; an exception for one pod does not open it for the others |
| P2 | `drift-check` writes to the log only for its first week, then pushes through ntfy (a value in the pod's settings) | A harmless difference would otherwise push at every start (spec, Risks) |
| P3 | Two classes, `agent-background` (−100, the four agent pods) and `agent-interactive` (−10, `dev-workspace`), both `preemptionPolicy: Never` | Agents below services, the owner's pod above unattended agents; nothing preempts a running pod |
| P4 | The new scripts ship in one image with T01 and T02 together (T03), and that image reaches the pods with one digest change (T04) | One restart of the four pods for both |
| P5 | The trial pod is first, alone, for every change that can be made per pod (egress, hostUsers): it has the least state, and the orchestrator runs there only when the owner starts it. A new image (T04) and the priority classes (T12) restart the four pods together | Rudi's reviews and Hermes keep working while the first try runs |

## Your part

| Task | What |
|---|---|
| H01 | Merge T01 to T04, in order. T04 restarts the four agent pods |
| H02 | After a week of T02 in the log: say whether its pushes may be turned on (P2). Its PR restarts the four agent pods; before merging it, change one Paseo plugin setting by hand in the trial pod for the drift test, and switch it back after the push |
| H03 | Merge each egress rollout (T06, T07, T08) when its pods are idle; after a week, `hubble observe --verdict DROPPED` for the namespace, or say that the workspace may run it |
| H04 | Merge T09 and T10 when the pods are idle (restarts) |
| H05 | Merge T12 |
| H06 | Decide on T13's answer |

## Order

```text
T01 (pr-comments) ─┐
T02 (drift-check) ─┴─> T03 (image) ─> T04 (pods) ─> H01 ─┬─> H02
                                                          └─> T06 (trial, then rudi) ─> T07 (Hermes) ─> T08 (dev-workspace) ─> H03
2026-12-30 ─> T05 (allow list) ─────────────────────────────────┘
H03 ─> T09 (hostUsers, agent pods) ─> T10 (hostUsers, dev-workspace) ─> H04
2027-01-01 ─> T11 (measure) ─┐
H04 ──────────────────────────┴─> T12 (classes, quota) ─> H05
T13 (tokens, research) ─> H06            (independent)
all ─> T14 (results)
```

The order is D2's: H5 and H4 live before egress, egress before user namespaces, user namespaces before priority and
quotas. T05, T11 and T13 only read, so they may run earlier: T05 once the survey has ended, T11 once two weeks of data
exist, T13 at once. A task counts as done when its PRs are merged and its live checks passed, not when a PR is open. D3: T01 to T08 must be done before stage 4 of the merge
policy turns on merging in repositories that deploy.

## Quality gates

| Area | Check |
|---|---|
| Scripts | Tests with faked GitHub answers and files (`test-pr-comments.sh`, `test-drift-check.sh`), `shellcheck`, run in CI; a dummy secret in a changed hook appears neither in the log line nor in the push |
| Rules | Every `gh api .../comments` in `agent-rules/` replaced; a grep in the PR shows none left |
| Image, pods | Goss checks for both scripts; `task lint:manifests` for each changed app and the rendered diff |
| Egress | The spec's curl checks from inside each pod, before and after; Hubble drops after a week |
| hostUsers | The checks of T09 on the trial pod before any other pod |
| Live | The spec's success criteria, recorded per task in tasks.md; for H4 a controlled drift after the pushes are on (H02), for H5 a scratch PR read by both agents (T04) |

## Authorization and runtime impact

- **With the approval,** agents open the PRs of this plan without asking.
- **Still yours:** every merge, every restart, the Hubble reads, the switch of P2, the answer to H6.
- **Restarts:** the four agent pods with T04, H02 (the push switch changes their environment), T09 and T12; `dev-workspace` with T10
  and T12. Merge such a PR when the pods are idle.
  **A restart of `dev-workspace` ends this kind of session** (SSH and Paseo chats there).
- **Egress:** each rollout cuts the pods it selects off the LAN and from unlisted services at once. Running sessions keep only allowed
  destinations.

## Risks

| Risk | Mitigation |
|---|---|
| Egress blocks something the survey did not see | One pod group at a time (P1, P5); revert; adding a destination is one line with a comment |
| `hostUsers: false` breaks sshd, Paseo, signing or VolSync | The trial pod first, with its full check list; rollback is one value |
| `pr-comments` leaves out a real comment of the owner | One list, tests for each account and type; it prints how many it left out |
| `drift-check` is noisy | Log only for a week (P2) |
| A quota stops a pod from starting after a restart | Quota from measured numbers plus one pod of headroom; the `LimitRange` gives defaults |
| Egress on `dev-workspace` locks the owner out of a tool | Last (T08), with its exceptions from the survey; the laptop devcontainer is the fallback |

## Rollback

Revert the PR of the task. The agent pods go back to the old image or setting at the next sync; an egress policy whose
app does not prune is deleted by the owner. `dev-workspace` rollbacks restart it.

## Plan validation

- Facts read 2026-12-26: Kubernetes v1.36.8; agent volumes `ceph-block`, `emptyDir`, Secret, ConfigMap; no
  `hostUsers`, `priorityClassName`, quota or egress rule on the agent pods; the egress survey ends 2026-12-30; the
  workspace pods start through `charts/workspace/files/startup.sh`, which ends as `sshd`.
- Not checked: idmap mounts on these volumes in practice (T09 checks); the exact files Paseo 0.21.5 writes its plugin settings
  to (T02 reads them in the trial pod).
