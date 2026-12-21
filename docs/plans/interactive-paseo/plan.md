# Interactive work in Paseo

**Date:** 2026-12-21
**Status:** Proposed. The owner's merge of the PR that adds it approves it, with the decisions D1 to D8 as recommended. Tasks: [tasks.md](tasks.md).

## Scope

Anything else goes back to the owner as a change of this plan.

```yaml
repositories:
  mmalyska/home-ops:
    - cluster/apps/system/dev-workspace/**
    - docs/src/k8s/dev-workspace.md
    - docs/src/k8s/remote-dev-workspace.md
  mmalyska/dotfiles:
    - home/.chezmoitemplates/workspace-agents.md
    - docs/remote-workspace.md
  mmalyska/agent-platform:
    - AGENTS.md
    - docs/**
secrets_new: [the Paseo password of dev-workspace]
secrets_changed: none
deploys: a Paseo container in the dev-workspace pod, and its address on the home network
restarts: dev-workspace, twice (T01, T03); every session in it ends
access_changed: dev-workspace can also be used through Paseo with a password, not only over SSH with a key
merges_by_agents: none
checks: the tests I1 to I11 in tasks.md
rollback: revert the PR of T01; SSH works as before, nothing on the volumes changes
```

## Objective and non-goals

- **A chat in Paseo can do what a chat in dev-workspace can do today:** read the cluster, Argo CD and Talos, find the repositories, and work with the
  owner's instructions, plugins and memory.
- **A session survives** a closed laptop, and continues after a restart of the pod.
- **Ends when** the owner has worked in it for two weeks and has decided about SSH (D2).
- **Non-goals:** new rights for agents; orchestrators and reviews (they stay in their pods); new names, a guide from zero and an image of its own (the
  plan "from trial to permanent" comes later).

## What is missing today

| | dev-workspace | Trial pod |
|---|---|---|
| Paseo, pushes to the phone | no | yes |
| Kubernetes, read only | yes | yes, since 2026-12-21 |
| `exec` in four namespaces | yes | no |
| Argo CD (read; sync with the owner's consent), Talos (read) | yes | no |
| Token for Terraform | yes | no |
| Repositories, dotfiles, plugins, Claude's memory | yes, on its volumes | no |
| Memory | 3 GiB; one out-of-memory kill in the last 14 days | 6 GiB |

Paseo is one container. Everything else is six things to copy, and to keep equal from then on.

## Decisions

- **D1. Paseo comes to dev-workspace, not dev-workspace to the trial pod.** Recommended. This changes a decision of 2026-12-18 (`idea.md`), which removes
  dev-workspace after the move; `idea.md` and `AGENTS.md` change with the PR of this plan. The pod and its volumes stay; what goes, later, is SSH as the way to work. Reasons:
  - Nothing is copied and nothing can be forgotten. The rollback is one revert.
  - It fits "one pod per credential set": the orchestrators in the trial pod work without the owner watching, and do not need a token that can sync Argo CD.
  - In the trial pod, Talos access would need its namespace on Talos' list. Whatever may create Talos service accounts there could then ask for
    any role on that list, `os:admin` included.

  Alternatives: extend the trial pod (one pod fewer, 3 GiB saved, but the reasons above), or a third pod (clean, but everything is copied and
  it needs another 6 GiB).
- **D2. SSH and VS Code stay for now.** After two weeks the owner decides: SSH only for repairs, with less memory, or both for good. Until then nothing is
  taken away. SSH stays in any case as the way to log in and to repair Paseo.
- **D3. The Paseo container takes its tokens from the file that SSH sessions use.** The tokens for Argo CD and Terraform are loaded by the start script of
  the SSH container only, which writes them to a file in memory (`/run/signing/environment`). The Paseo container waits until sshd answers, then reads
  it. Alternative: three more secrets in the cluster's Bitwarden project, a second copy to rotate.
- **D4. An own password, and only the home network and VPN.** Whoever has it can do what an agent there can: use a shell, push as `agent-rosie`, sync
  Argo CD. Today that needs an SSH key and the Trusted VLAN. So the password is long, random and used nowhere else.
- **D5. This Paseo is not connected to Hub.** Nothing starts there but the owner's chats. Work without the owner stays in the other two pods.
- **D6. Memory: 4.5 GiB for Paseo, next to the 3 GiB of SSH.** The same as in the trial pod, whose daemon used at most 2.1 GiB in 14 days. Only `mc1` and `mc3` have
  room for 7.5 GiB now. T03 lowers the part of SSH if D2 allows it.
- **D7. One Paseo project per repository, and one on `/workspaces`.** To start with: `home-ops`, `agent-platform`, `containers`, and `/workspaces` for tasks across
  repositories. A Paseo project is one folder. In a repository's project its instructions, permissions and hooks load by themselves, and Paseo shows its diff
  and makes worktrees. `/workspaces` has none of that, but Claude's memory of the work across repositories belongs to it. Inside a project, one workspace
  per task. Paseo's own worktrees go to `/workspaces/.paseo-worktrees` (`worktrees.root`): the default, `~/.paseo/worktrees`, is on the small home volume.
  Alternative: only `/workspaces`, simpler, but without the above and with all tasks in one list.
- **D8. Four agent profiles, by the grades of `agent-rules/models.md`.** A profile is a saved choice of provider, model, thinking level and mode. Agents can read its
  note "When to use" before they start a helper.

  | Profile | Provider and grade | When to use |
  |---|---|---|
  | Claude strong | Claude Code, strong | Planning, hard tasks, work across repositories |
  | Claude standard | Claude Code, standard | Normal tasks with a clear goal |
  | Codex strong | Codex, strong | A second opinion on a plan or a diff |
  | Codex standard | Codex, standard | Normal tasks, when Claude's limit is used up |

  They have no system prompt: rules stay in the repositories, where they are reviewed and apply to SSH sessions too. `models.md` stays the source of the model names;
  whoever changes it says that the profiles have to follow. The owner creates them by hand, since they live in this host's Paseo settings only. Not
  part of this plan: profiles for orchestrators in the trial pod, whose tasks already name their grade.

## Order

```text
H01 (password) ─> T01 (home-ops) ─> H02 (merge, log in, tests) ─> T02 (instructions) ─> two weeks ─> T03 (SSH, memory) ─> T04 (results)
```

## Risks

- **T01 ends every session in dev-workspace,** the one that builds it included. All work is pushed before, and the handoff says how to go on.
- **Two programs in one home folder.** Claude Code and Codex already run several sessions side by side there. New is only Paseo's own folder `~/.paseo`,
  which does not exist yet.
- **The pod does not fit on a node during maintenance.** It then waits as `Pending`. The laptop's devcontainer is the way out, as today.
- **A chat in Paseo ignores a rule that VS Code's settings enforced.** The rules in `~/.claude`, `~/.codex` and the plugins' hooks are on the same volume; I5
  checks that they work.
