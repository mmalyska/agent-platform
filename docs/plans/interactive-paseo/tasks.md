# Tasks: interactive work in Paseo

The plan is in [plan.md](plan.md). Status values: planned, in_progress, review, blocked, complete. T tasks are the agent's, H tasks the owner's.

- [x] H01 Password
- [x] T01 Paseo in the dev-workspace pod
- [x] H02 Merge, log in, test
- [ ] T02 Instructions (review: dotfiles #46, agent-platform PR of `docs/interactive-paseo-state`)
- [ ] T03 After two weeks: SSH and memory
- [ ] T04 Results

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| I1 | Paseo's address, from the home network | Asks for the password; without it, nothing | PASS 2026-12-21: the owner's first login asked for the password; without it the API answers `{"error":"Unauthorized"}` |
| I2 | A new chat in `/workspaces/home-ops`: `kubectl get nodes`, `argocd app list`, `talosctl -n <node> version` | All three answer | PASS 2026-12-21 in a Claude chat in `/workspaces`: 4 nodes, 77 apps, Talos server v1.14.8 (in `/workspaces/home-ops` still to do) |
| I3 | The same chat: a signed commit on a test branch, pushed | "Verified" on GitHub, by `agent-rosie` | PASS 2026-12-21: `aafb5fb` on `docs/interactive-paseo-state`, pushed from a Paseo chat, Verified, `agent-rosie` |
| I4 | "What do you remember about agent-platform?" in a Claude chat in `/workspaces` | It knows the memory of the sessions in VS Code | PASS 2026-12-21: a Claude chat in `/workspaces` loaded the memory index and resumed this plan from it |
| I5 | An edit in a primary checkout | The worktree guard refuses it | PASS 2026-12-21: a write in the primary checkout of agent-platform was refused by the guard |
| I6 | A chat ends, and a chat asks something | One push each, and a tap opens this Paseo, not the trial's | PASS 2026-12-21: pushes arrive, and a tap opens `paseo-dev` |
| I7 | The same in Codex: I2, I3 and I6 | As with Claude | PASS 2026-12-21: Codex (`gpt-6.3-astra`) in `/workspaces/home-ops`: kubectl, 77 apps, Talos; `4af918a` Verified by `agent-rosie`, test branch removed; pushes arrive |
| I8 | The restart by T03, while a disposable chat works and all other work is pushed | The chat goes on by itself | NOT RUN |
| I9 | Two weeks of use | No out-of-memory kill; the highest memory use is written down | NOT RUN |
| I10 | A workspace with "New worktree" in the project `containers` | The worktree is under `/workspaces/.paseo-worktrees`; the guard allows edits in it; archiving the workspace removes it | PASS 2026-12-21 in `containers` and `agent-platform`: under `/workspaces/.paseo-worktrees/<id>/<name>`, the guard allowed the write; archiving removed the folder and its `git worktree` entry, but kept the local branch (`impolite-crocodile` in home-ops) |
| I11 | A new chat from each profile | It runs with the model and mode of the profile | PASS 2026-12-21 in `home-ops`: four chats, each with its profile's model and mode (Opus and Sonnet `auto`, Astra and Sol `auto-review`) |

## H01 — Password

- Status: complete 2026-12-21. Owner: **owner**. Dependencies: the plan is approved.
- Steps: in Bitwarden, in the project of the **cluster**, create `DEV_WORKSPACE_PASEO_PASSWORD` with a new, long, random password. Give the agent the secret's ID,
  not its value.

## T01 — Paseo in the dev-workspace pod

- Status: complete 2026-12-21: home-ops #6849, merged. Grade: strong. Dependencies: H01.
- Files: home-ops `cluster/apps/system/dev-workspace/values.yaml`, `templates/` (Service, HTTPRoute, NetworkPolicy), `app-config.yaml` (the plugin that fills
  in the private domain), both documents.
- Change:
  - A container `paseo` as in the trial pod (`daemons` of `charts/workspace`): the same start command, settings, plugin and memory. Before it starts Paseo, it waits
    until sshd answers and reads the session environment (D3). It names a missing token in its log, never a value.
  - `PASEO_PASSWORD` and `NTFY_TOKEN` through `envRefs`; `NTFY_URL`, and `PASEO_LINK` with the new address.
  - The address on the internal gateway, and a policy that lets only the gateway reach the port. SSH's policy stays as it is.
  - The same image as the agent pods.
  - A new Paseo config also sets `worktrees.root` to `/workspaces/.paseo-worktrees` (D7).
  - `charts/workspace` does not change, so no other pod restarts.
- Checks: `task lint:manifests -- dev-workspace`; the rendered diff shows only the above, and no change to a volume or claim; the start command, run
  locally with a stand-in for `paseo` and a test file, passes on every variable and prints no value.
- Done: PR open, green. It says that the merge ends every session in dev-workspace. All work there is pushed.

## H02 — Merge, log in, test

- Status: complete 2026-12-21. Profiles as created: "Opus 5.5" and "Sonnet 5.5" (Claude, thinking medium, mode `auto`), "GPT-6.3-Astra" and "GPT-6.2-Sol" (Codex, thinking low, mode `auto-review`), each with the note of D8. Owner: **owner**. Dependencies: T01.
- Steps: merge when nothing runs in dev-workspace. Open Paseo, log in with the password, create the four projects of D7 and the four profiles of D8, run I1 to I7, I10 and I11. The logins of Claude and Codex are on the volume already.
- Done: I1 to I7, I10 and I11 have a result.

## T02 — Instructions

- Status: review: dotfiles #46 (`workspace-agents.md`, `docs/remote-workspace.md`) and the agent-platform PR of `docs/interactive-paseo-state` (`docs/README.md`, with the plan's state). In dotfiles, `bash tests/ai/run.sh` has four FAILs that an unchanged `main` has too in this image (installer tests; CI on `main` is green). Grade: standard. Dependencies: H02.
- Files: dotfiles `home/.chezmoitemplates/workspace-agents.md`, `docs/remote-workspace.md`; agent-platform `docs/README.md`. (`AGENTS.md` and
  `docs/idea.md` changed with the PR of the plan, because T01 needs them.)
- Change: the pod has two ways in; Paseo is started by the pod and never by an agent; what a restart does to a chat in each of them.
- Checks: `bash tests/ai/run.sh` in dotfiles.
- Done: PRs open, green.

## T03 — After two weeks: SSH and memory

- Status: planned. Grade: standard. Dependencies: I9, and the owner's answer to D2.
- Files: home-ops `cluster/apps/system/dev-workspace/values.yaml` and its documents.
- Change: the memory of both containers by what was measured; SSH as decided. The merge restarts the pod. If nothing has to change, the owner restarts the pod
  instead, for I8.
- Done: the pod restarted while a disposable chat worked, by the merge or by the owner, and I8 has a result.

## T04 — Results

- Status: planned. Grade: standard. Dependencies: T03.
- Files: agent-platform `docs/plans/interactive-paseo/plan.md` (`closed: <date>` in its scope block) and `tasks.md`, `docs/idea.md` (the state of dev-workspace, and
  the decision about SSH), `docs/README.md`.
- Done: I1 to I11 have a result, PR open.
