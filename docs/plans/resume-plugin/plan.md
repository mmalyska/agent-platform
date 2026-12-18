# Paseo plugin for auto resume and continuity: plan

**Date:** 2026-12-17
**Status:** Complete (2026-12-18); started on the owner's go of 2026-12-17. D1 and D2 were answered and H01 done on 2026-12-17. The local
validation pass is recorded at the end.
**Spec:** [spec.md](spec.md), accepted 2026-12-17. Tasks: [tasks.md](tasks.md).

## Resume state

```yaml
task: resume-plugin
profile: deep
topology: solo
owner: the session that holds this plan (Claude Code or Codex in dev-workspace)
integrator: not applicable (solo)
base_sha: 6e67d4a2919085e43dc02110d1c04356f77036d2
branch: docs/resume-plugin-plan
worktree: /workspaces/agent-platform/.worktrees/docs/resume-plugin-plan
status: complete (2026-12-18; T01–T22, H01–H05)
next_action: none; the next version is in spec.md, "Out of scope"
```

A build session works on branches `feat/resume-plugin-<suffix>` (agent-platform `AGENTS.md`, "Where a branch's state
lives"), so its state stays in this folder: the checkboxes in `tasks.md` and a `handoff.md` here while work is in
progress.

## Objective and non-goals

- **Objective:** the plugin of the spec, `platform-resume`, built and tested in this repository, trialled in the trial
  pod, then shipped in the image with the daemon configured to require it. Agents learn to keep a pushed state file on
  their work branch.
- **Non-goals:** everything in the spec's "Out of scope", including the next-version continuity triggers; quota-aware
  queuing; the Hub trial; other Paseo pods.
- **Acceptance:** the spec's success criteria. CI runs typecheck and unit tests on every PR that touches the plugin.
  The trial shows one real limit stop end to end. The image gives a new home volume a working daemon with the plugin
  and no manual steps.

## Architecture

One server-only Paseo plugin (TypeScript, no client part) under `plugins/platform-resume/`:

| Module (`server/`) | Responsibility | Spec item |
|---|---|---|
| `config.ts` | Zod schema with the defaults; an optional override file named by `PLATFORM_RESUME_CONFIG` (set by the image) | 12 |
| `limit.ts` | Is this turn a usage-limit stop, and what reset time does the notice state; ported from Usage Auto Resume (MIT, with notice) | 1 |
| `coverage.ts` | Is the agent covered: class switches, metadata override, provider, API-billed route | 9, 10 |
| `store.ts` | Durable job store (one file, `0600`, serialized writes, claim before send) | 2 |
| `usage.ts` | Has the window renewed: `listUsage`, report for the agent's provider, exhausted or not, failure count | 3 |
| `gates.ts` | The spec's gates, checked at delivery | Gates |
| `resume.ts` | Continue or fresh; the fresh-start prompt (git read with `execFile`, no shell); archive the old agent after the new one's first turn | 5, 7, 14 |
| `notify.ts` | ntfy pushes (`NTFY_URL`, `NTFY_TOKEN` from the daemon environment) | 11 |
| `index.server.ts` | Wiring: `agent.turn.after` hook, a timer, recovery at start | all |

The SDK pieces the design rests on were read in Paseo `b3872ba` (0.21.5): `agent.turn.after` and the timeline
(`public-docs/plugins/hooks.md`), `agent.archive()` and agent creation (`public-docs/sdk/`), `listUsage` and the
built-in usage sources, `paseo.schedule-id` labels (`schedule/service.ts`), plugin manifests, directory installs and
`required` (`public-docs/plugins/reference.md`). A later Paseo can differ: the plugin pins the SDK version that matches
the daemon (T01).

**Spec open question 1 (`listUsage` scope), partly answered while planning:** `listUsage` returns every account the
daemon discovered, not one scoped to an agent (read, `plugins/index.ts:311`, `session/usage/usage-session.ts`). With one
login per provider in a pod (decision 2026-12-16), the report for the agent's provider is unambiguous. T07 relies on
that and fails safe (no resume, a push) if a provider has more than one report.

**Spec open question 2 (how a limit stop arrives):** answered in T04 from the reference plugin's fixtures and Paseo's
Claude and Codex providers, then checked against the real stop in the trial (H03).

## Decisions (answered by the owner on 2026-12-17)

- **D1. Where Paseo, `agent-ntfy` and the plugin go in an image.** Owner: **(a), extend `dev-workstation`.**
  - (a) Add them to `dev-workstation` (recommended): one image and one Renovate stream (low upkeep). Paseo is installed
    but inert in dev-workspace and Hermes, which never start it. Each Paseo bump rebuilds the image, and the image
    update restarts every workspace.
  - (b) A new image `agent-workstation` built `FROM dev-workstation`: agent pods restart alone on a Paseo bump, at the
    cost of a second image to build and update.
  - **2026-12-18, owner:** (a) stays for v1; the next version moves to (b). The image now also carries system-wide hooks
    (T22), and more parts that only agent pods need are coming. The current parts are one `RUN` step, one `mise.toml`
    line and one block of tests in `apps/dev-workstation`, so they can move together.
- **D2. The plugin source becomes public if it ships in the image.** Owner: **(a), make the plugin public by making
  agent-platform public** (not a separate repository). T19, H05 and T20 cover the audit, the switch and the
  new-repository requirements. `containers` and the GHCR
  images are public; agent-platform is private.
  - (a) Make the plugin public (recommended): keep it in this repository and make the repository public, which
    `AGENTS.md` already prepares for, or move `plugins/` to a public repository. The plugin holds no secret.
  - (b) Keep it private and install it at pod start from git at a pinned commit with the pod's token. This needs that
    token to read agent-platform, and the code no longer sits at a root-owned path in the image, which the
    2026-12-16 decision chose so that agents cannot edit the plugin.

H01 (2026-12-17): the trial pod runs Paseo **0.21.5**, the version read for this plan; T01 pins it.

## Scope and ownership

| Repository and paths | Change | Writer | Delivery |
|---|---|---|---|
| agent-platform `plugins/platform-resume/**`, `.github/workflows/plugin-check.yaml` | The plugin, its tests and CI | build session | PRs on the owner's word |
| agent-platform `docs/plans/resume-plugin/**`, `docs/handoff.md`, `docs/README.md` | State, trial results | build session | same PRs |
| agent-platform whole tree and history; `AGENTS.md`, `.github/**` | Public-readiness audit and fixes; new-repository requirements | build session | PRs; **the visibility switch is the owner's** (H05) |
| claude-plugins `plugins/development-lifecycle/**` | A work-state skill; version bump | build session | PR; accepted in dotfiles by a second PR |
| dotfiles `home/AGENTS.md`, plugin pin | One line on state files; accept the new plugin version | build session | PR |
| home-ops, containers, dotfiles, claude-plugins, talos-jetson-orin `AGENTS.md` | One line naming where a branch's state lives (new-repository section 7) | build session | one PR per repository |
| containers `apps/<D1 image>/**` | Paseo pinned, `agent-ntfy`, the plugin directory, Goss tests | build session | PR; image published on merge |
| home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, `docs/src/k8s/agent-workspaces.md`, `.plans/TODO.md` | Daemon from the image, plugin required, egress note | build session | PR; **merge restarts the trial pod and is the owner's** |
| Trial pod (`mmalyska-agent-trial`) | Install, enable, observe | **owner** (no exec from dev-workspace) | not applicable |

## Tasks and dependencies

Details in [tasks.md](tasks.md). Serial in solo; the graph shows order, not permission for parallel work.

```text
H01 ─> T01 ─> T02
        T01 ─> T03 ─> T04 ─> T05 ─> T06 ─> T07 ─> T08 ─> T09 ─> T10 ─> T11 ─> H02 ─> H03 ─> T15
T12 ─> T13            (independent of the plugin; before H03 so trial agents keep state files)
T14                   (independent; any time)
T19 ─> H05 ─> T20     (agent-platform goes public; before T16)
T15, H05 ─> T16 ─> T17 ─> H04
T18, T21              (independent; any time)
```

Suggested PRs (agent-platform): PR A = T01–T03 (scaffold, CI, config); PR B = T04–T11 (behaviour). Then one PR each for
T19, T20, T12, T13, every repository in T14, T16, T17, T18, and the trial results (T15).

## Quality gates and evidence

| Gate | Command or method | Result |
|---|---|---|
| Typecheck | `npm run typecheck` in `plugins/platform-resume` | NOT RUN (no code yet) |
| Unit tests | `npm test` (Node's test runner through `tsx`) | NOT RUN |
| CI | `plugin-check` workflow on the PR | NOT RUN |
| Markdown links resolve | link check over `git ls-files '*.md'` | NOT RUN for this plan's PR yet |
| claude-plugins checks | its CI, version bump check, `tests/` | NOT RUN |
| dotfiles tests | `bash tests/ai/run.sh` | NOT RUN |
| home-ops docs and values | `task lint:manifests -- agent-workspaces`, prettier, markdownlint | NOT RUN |
| Image | `task APP=<image> CHANNEL=stable test` (Goss) and PR build | NOT RUN |
| Trial | the owner's steps H02–H03; plugin log and pushes match | NOT RUN |

Each check is recorded in `tasks.md` as PASS, FAIL, NOT RUN or NOT APPLICABLE, with its command and result.

## Authorization and runtime impact

- **Authority now:** plan only (owner, 2026-12-17: "start the plan"). Building needs the owner's go.
- **Actors:** solo; no subagents unless the owner asks.
- **Delivery:** commits in worktrees are allowed; push and PRs only when the owner asks, per PR.
- **Runtime:** none from this workspace. Steps in the trial pod are the owner's (H01–H04). Merging the home-ops PR
  (T17) syncs `agent-workspaces` and restarts the trial pod: the owner's action, with the impact stated in the PR. An
  image change reaches pods through the owner's Renovate merge in home-ops, which restarts every workspace using
  that image (with D1 (a): dev-workspace and Hermes too).
- **Missing capability:** no Paseo in dev-workspace (3 GiB limit), so nothing runs against a live daemon from here;
  live evidence comes only from the owner's trial.

## Rollout and rollback

- **Rollout:** unit tests and CI, then the trial with the plugin installed from a directory and **not required**, then
  the image with `required: true`.
- **Rollback in the trial:** `paseo plugin disable platform-resume`; jobs stay on disk and are ignored. Remove it with
  `paseo plugin remove platform-resume`.
- **Rollback after T17:** revert the home-ops PR (the daemon starts without `required`), or `paseo plugin unrequire
  platform-resume --offline` in the pod if the daemon refuses to start. An image rollback is a revert of the digest in
  home-ops, by the owner.
- Agents keep working without the plugin; only automatic resume stops.

## Status and next action

Completed: the spec. Pending: everything in `tasks.md`.

Risks for the plan itself:
- Paseo moves fast (0.21.5 at planning). T01 pins the SDK to the trial pod's version; a bump is a deliberate change
  (decision 2026-12-16).
- Without a real limit stop, the trial cannot pass. On Pro the five-hour limit is reached in a few hours of heavy
  work, so the owner can provoke one.
- Going public exposes the whole repository and its history: T19 audits both before H05; a finding in history
  that cannot stay public needs the owner's call (rewrite history or accept).

Next action: on the owner's go, T19 and T01.

## Plan validation (local pass by the author, not an independent review)

Draft checked on 2026-12-17 against the plan procedure:

- **Paths:** every task names the files it writes, or Files none with a reason. Tasks that record findings (T04 on the
  stop shape, T15 trial results) name `docs/plans/resume-plugin/handoff.md` or `tasks.md` as output.
- **Dependencies:** match the graph. T12–T13 come before H03 so trial agents already keep state files. T16 waits for
  T15 and H05 (after T19), and T20 follows H05.
- **Decision branches:** D1 changed only T16 (image path) and the restart scope in T17. D2 (a) added T19, H05 and T20
  before T16. Both were answered on 2026-12-17, so no conditional branch is left.
- **Commands and expected results:** given per task. Live checks are owner tasks (H) and say what evidence comes back.
- **Done and rollback:** per task.
- **Authority:** no task pushes, merges or changes the cluster without the owner. The home-ops merge and the trial pod
  are named as the owner's.
- **Corrections in this pass:** (1) the first draft shipped the plugin in the image without noticing that the image is
  public: added D2. (2) The first draft made the trial install use `required: true`, which turns a plugin bug into a
  daemon that will not start: the trial now runs without it, and T17 adds it. (3) Spec open question 1 was answered
  from source while planning, and T07 fails safe if the assumption breaks.
- **Limits:** the Paseo facts come from source at `b3872ba`, not a running daemon. The trial pod's Paseo version is
  unknown until H01.
