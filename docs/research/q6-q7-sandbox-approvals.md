# Research: sandboxing and approvals (open questions 6 and 7)

Written 2026-12-15, after [q1-q2-q4-usage-codex-platforms.md](q1-q2-q4-usage-codex-platforms.md) (questions 1, 2 and 4), and before the hands-on evaluation of
Paseo with Hub, Sillage and OpenHands Agent Canvas. It answers what the platform needs from the cluster and from GitHub,
so that the evaluation can judge what a candidate gives and what must come from elsewhere.

Evidence levels: **observed** (read from the live cluster or GitHub on 2026-12-15, read-only), **read** (primary
source), **reported** (secondary source or a fetch agent's summary of part of a page, not checked word for word),
**inferred** (my conclusion).

## 6. Sandboxing on Kubernetes and Talos

Principle 3 says the agent is free inside its sandbox and safety comes from outside. This section asks what "outside"
is made of on this cluster.

### What exists today (observed)

- Four nodes on Talos 1.14.7, Kubernetes with containerd 2.3.7, kernel 6.18: three x86 control-plane nodes with 6 CPU
  and about 30 GiB each, and nv1 (arm64 Jetson, 8 CPU, about 15 GiB). At the time of reading the x86 nodes ran at
  about 25 % CPU and 40 to 50 % memory; nv1 was nearly idle, but the egress plan records only about 1.3 GiB of memory
  headroom there.
- Installed Talos extensions: i915, intel-ucode, nut-client. **No gVisor or Kata**, and no `RuntimeClass` objects.
- Only the two system `PriorityClass`es exist, and **no `ResourceQuota` in any namespace**. Every workload runs at the
  same priority. A warn-only admission policy (`resource-guardrails`) asks for requests and memory limits.
- Talos workload isolation (`sandboxd`) is on: pods get their own PID and mount namespaces (home-ops plan
  `cilium-observability-egress`).
- `agent-workspaces` (home-ops) already provides one pod per agent identity, with its own GitHub token and signing key,
  read-only Kubernetes access through a hand-reviewed `ClusterRole`, ingress deny-all, admission policies that limit
  Talos credentials to `os:reader` and Bitwarden reads to an allowlist. Egress is open. dev-workspace has requests
  of 500m CPU and 3 GiB, limits of 2 CPU and 3 GiB.
- The egress plan's phase 3 (decision D5) will deny the LAN and allow the internet plus a listed set of in-cluster
  services for the workspaces, after a 14-day survey of observed flows.

### Isolation layers and options

| Layer | Option | What it gives | Cost and limits |
|---|---|---|---|
| Container runtime | runc (today) | Namespaces, cgroups, seccomp default | Shares the host kernel; a kernel exploit escapes |
| | runc with user namespaces (`hostUsers: false`) | Root in the pod is an unprivileged user on the node | Stable since Kubernetes 1.36 (**read**, kubernetes.io user-namespaces page). Needs idmap mounts on every volume's filesystem (ext4 is fine; NFS is not). No `hostNetwork`/`hostPID`. Cheapest step up |
| | gVisor (`runsc`, Talos extension, tier core) | A user-space kernel between the agent and the host | Extension must be in the Talos installer image (an upgrade, owner action). Needs unprivileged user namespaces on the node, which "disables KSPP best practices" (**read**, extension README). `runsc-kvm` is the fast platform on bare metal. Syscall- and small-file-heavy work is slow (`npm install`, `tsc`, cargo builds: **inferred** from gVisor's performance guide, not measured). Docker inside needs extra setup. inotify only inside the sandbox |
| | Kata Containers (Talos extension, tier extra) | A microVM per pod (Cloud Hypervisor, or QEMU with nested virtualization) | About 130 MiB and 250m of fixed overhead per pod (**read**, extension README example). `kata-qemu` allows Docker inside the VM. Not on arm64 nv1 with nested virtualization. Strongest isolation, highest cost |
| Agent's own sandbox | Claude Code bubblewrap sandbox | Limits the Bash tool's file and network reach | "Bash sandboxing isn't a security boundary … run it in a container or virtual machine" (**read**, code.claude.com sandboxing docs). In an unprivileged container it needs `enableWeakerNestedSandbox`; without bubblewrap it silently runs unsandboxed unless `failIfUnavailable` is set. `--dangerously-skip-permissions` refuses to run as root |
| | Codex sandbox (bubblewrap, user namespaces) | Same idea for Codex | Needs unprivileged user namespaces; warns rather than fails when unavailable (**reported**). `sandbox_mode = "danger-full-access"` turns it off |
| Network | Cilium egress (plan phase 3) | LAN denied, internet allowed, in-cluster list | Already planned; an FQDN allowlist for agents is possible later but would block package installs |
| Scheduling | `PriorityClass`, `ResourceQuota`, `LimitRange` | Agents evicted and preempted first; total agent capacity capped per namespace | Standard Kubernetes; nothing exists yet, so the first class with a negative value puts agents below every service |
| Orchestration | kubernetes-sigs/agent-sandbox | `Sandbox` objects: one stateful pod with a stable hostname and persistent storage, pause and resume, templates, claims and warm pools; isolation delegated to a `RuntimeClass` | Apache-2.0, SIG Apps, API `v1beta1`, release v1.0.14 on 2026-12-10 (**read**, GitHub). A finished sandbox's TTL can delete its PVCs; Cilium identity-label exclusion needed before upgrading. Not a scheduler or queue |

### Assessment (inferred)

- **The pod is the sandbox.** Neither CLI's own sandbox is a security boundary, and both need weaker modes in an
  unprivileged pod. The agents run with their sandboxes and permission prompts off (Claude with permissions skipped,
  Codex with full access), as non-root, and the pod carries the boundary. That is principle 3 as written.
- **First step, no Talos change:** non-root pods with `hostUsers: false`, the existing `agent-workspaces` guardrails,
  Cilium egress (phase 3), and a low `PriorityClass` with `preemptionPolicy: Never` plus a `ResourceQuota` per agent
  namespace. This answers the realistic threats (an agent misled by bad input, a runaway build, reaching the LAN or a
  credential) without a new runtime. To check: idmap support on the Ceph RBD volumes (ext4, so likely) and on any
  other volume type the agents use.
- **Second step, if the owner wants a kernel boundary:** gVisor with `runsc-kvm` on the x86 nodes, after measuring a
  real build (for example a home-ops render and an `npm install`) against runc. Kata only if agents must run Docker
  inside. Both need a Talos installer image change and a rolling upgrade, which is the owner's action.
- **nv1 stays out of agent scheduling** for now: arm64, little memory headroom, and the egress plan already keeps new
  workloads off it. GPU work later is a separate case.
- **Capacity:** with about 75 % of x86 CPU and 50 % of memory free, a quota of, say, 6 CPU and 12 GiB for background
  agents leaves room for services; interactive sessions take priority over background ones through two classes. The
  numbers are for the spec, not decided here.
- **agent-sandbox** is worth evaluating as the pod manager for per-task and long-lived sessions (stable identity,
  storage, pause and resume). It does not replace a queue, a scheduler or the quota-aware runner.

## 7. Approvals and policy

Principle 4 names three things that may need the owner: merges, cluster mutations, and (in an open session) questions
from the agent. Principle 3 removes most tool permission prompts, so the inbox is mainly about the first two.

### Merges: a working pattern already exists (observed)

home-ops (public) has a branch ruleset `hermes-protection` on the default branch:

- pull requests required, 1 approval, **code-owner review required**, **approval of the most recent push required**,
  stale approvals dismissed on push, extra approval for unattributed changes; no force pushes, no deletion;
- bypass: the repository admin role (the owner), always;
- `CODEOWNERS`: `* @rudi-the-brain @mmalyska`; auto-merge is enabled on the repository.

Hermes acts as `rudi-the-brain`, a second user account, and approves and merges Renovate PRs that pass a written
policy (`.agents/policy/hermes-merge-policy.md`): deterministic gates G1 to G5 (author, denylist, CI, same diff, ruleset
present), judged gates G6 to G8 with cited evidence (diff shape, release notes, rendered impact), a switch, limits, and
a denylist of critical paths. The policy is read from `main` only. Loki shows 390 completed kanban cards, apparently
Renovate ones, and no blocks to 2026-12-15 ([idea.md](../idea.md), Evidence). So principles 4 and 5 already run in production for one class of PR: the pushing identities
(Renovate's bot `bendo-bot`, Hermes' worker `agent-rosie`) are separate from the approving identity, and GitHub enforces the split.

Notes from the sources:

- GitHub's plans page lists required reviewers, protected branches and code owners on private repositories as Pro
  features (**read**, docs.github.com plans page). Public repositories have the full set on Free, as home-ops shows.
  The owner's plan could not be read with the workspace token.
- GitHub's docs say bypass lists are only for organization repositories (**read**), yet the ruleset on this personal
  repository has the admin role as a bypass actor (**observed**). Trust the observed state; the docs page likely means
  named users, teams and apps.
- Whether a GitHub App (rather than a user account) counts as a code-owner approval was not confirmed. The second user
  account works, so the platform does not depend on the answer.
- palantir/policy-bot (Apache-2.0, self-hosted GitHub App) computes approval rules from a policy file and reports a
  status check (**read**). It is deterministic only; it cannot judge release notes. A possible later replacement for
  gates G1 to G5, not needed for the first version.

### Cluster mutations

- Agents have read-only Kubernetes access and no Argo CD write; the workspace's Argo CD token can sync most
  applications, but every sync needs the owner's consent (home-ops `AGENTS.md`, permissions table).
- Argo CD sync windows are time-based allow or deny rules, with an override for manual syncs (**read**); they are not
  an approval mechanism. Teleport's access requests (just-in-time roles with approvers) are Enterprise-only (**read**).
  No open-source just-in-time RBAC operator was researched.
- **Inferred:** most mutations already go through GitOps, so they arrive as PRs and fall under the merge policy. What
  remains is a short list: an Argo CD sync or `terminate-op`, a restart, a one-off `kubectl` action. For the first
  version, a mutation request is a structured record (command, target, why, impact, rollback) in the inbox; on
  approval, a small executor with a narrow credential (for example an Argo CD token that can only sync named apps) runs
  exactly that command, or the owner runs it. Agents never hold the credential. A general just-in-time RBAC system is
  not worth its upkeep here (principle 11).

### Questions from an open session

- Claude Code: `PermissionRequest` and `PreToolUse` hooks can be HTTP hooks that post the request to a URL and wait for
  the decision (default timeout 600 s; `onFailure: "block"` denies on failure) (**read**, hooks docs). Remote Control
  connects the Claude app and claude.ai to a session on the owner's machine, forwards permission prompts and questions,
  and sends push alerts; it needs a subscription login (**read**).
- Codex: the app-server sends `item/commandExecution/requestApproval` and `item/fileChange/requestApproval` to its
  client, which answers accept, accept for session, decline or cancel (**reported**).
- With principle 3, background runs get no prompts. These matter for interactive sessions, where the session's own
  client (Remote Control, Paseo, or another) can carry them.

### Reaching the phone

- GitHub's mobile app already shows PRs awaiting the owner's review, with diff and checks. That covers merges.
- ntfy (Apache-2.0/GPL-2.0, self-hostable) sends push notifications with up to three action buttons, one of which can
  POST to a URL (**read**). A notification with "Approve" and "Reject" buttons that call the executor with a one-time
  token covers mutation requests.
- HumanLayer is a whole agent workspace, not a thin approval inbox (**read**); not a fit for this piece.

### Assessment (inferred)

- **Merges:** generalise the Hermes pattern rather than invent one. One approver identity per trust level, separate
  from the pushing identities; a written policy per PR class read from `main`; rulesets enforce code-owner approval of
  the latest push; low-risk classes auto-merge, everything else waits for the owner's review. Private repositories
  need Pro for this (decision 2026-12-15 stands).
- **The inbox does not have to be one new app.** It is a view over three sources: PRs requesting the owner's review
  (GitHub), mutation requests (a small store), and open session questions (the session client). The evaluation should
  check whether a candidate can show these together, and otherwise whether a small page or ntfy can.
- **Cluster mutations:** structured request, owner approval, narrow executor or the owner's hands. No standing write
  access for agents.

## Changes to idea.md (agreed by the owner on 2026-12-15, applied)

1. Question 6 answered: the pod is the sandbox; first version uses runc with user namespaces, non-root, existing
   guardrails, Cilium egress, a low priority class and quotas; gVisor is a measured second step; Kata only for Docker
   inside; agents stay off nv1.
2. Question 7 answered: merges follow the Hermes pattern (separate approver identity, written policy from `main`,
   rulesets); mutation requests are structured records executed by a narrow executor or the owner; the inbox is a view
   over GitHub reviews, mutation requests and session questions; ntfy for push.
3. Add to the evaluation of question 4: whether each candidate runs agents with their own sandbox off inside a pod,
   whether it can use a `RuntimeClass`, priority and quotas, and whether it can show approvals from several sources.

## Not checked

- idmap mounts on the cluster's volume types; gVisor's arm64 build; Docker inside gVisor.
- Code-owner approval by a GitHub App; merge queue on personal accounts; the owner's GitHub plan.
- Open-source just-in-time RBAC operators; Pushover and Gotify; Claude Code Channels.
