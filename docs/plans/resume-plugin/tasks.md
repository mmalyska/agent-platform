# Tasks: Paseo plugin for auto resume and continuity

Belongs to [plan.md](plan.md); the behaviour is defined in [spec.md](spec.md). T tasks are agent work in a linked
worktree; H tasks are the owner's (the trial pod has no exec from dev-workspace). Unless a task says otherwise:

- **Owner:** the build session, solo, in a worktree on `feat/resume-plugin-<suffix>` (or the target repository's own
  branch rule).
- **Authority:** commits only; push and PR when the owner asks.
- **Plugin checks:** `npm run typecheck` and `npm test` in `plugins/platform-resume`, each in its own call, with the
  exit status recorded.
- **Status values:** planned, in_progress, review, blocked, complete. Evidence: PASS, FAIL, NOT RUN, NOT APPLICABLE.

## Progress

- [x] H01 Paseo version in the trial pod
- [x] T01 Scaffold the plugin
- [x] T02 CI for the plugin
- [x] T03 Config
- [x] T04 Limit detection
- [x] T05 Coverage and gates
- [x] T06 Job store
- [x] T07 Usage check
- [x] T08 Continue or fresh, archive
- [x] T09 ntfy pushes
- [x] T10 Wiring
- [x] T11 Plugin README and public-readiness check
- [x] T12 Work-state skill (claude-plugins)
- [x] T13 Global instruction and plugin pin (dotfiles)
- [x] T14 State line in each repository's `AGENTS.md`
- [x] H02 Install in the trial pod
- [x] H03 Observe a real limit stop
- [x] T15 Trial results and fixes
- [x] T19 Public-readiness audit of agent-platform
- [x] H05 Make agent-platform public
- [x] T20 New-repository requirements for agent-platform
- [x] T16 Image: Paseo, `agent-ntfy`, plugin in `dev-workstation`
- [x] T17 Trial pod from the image, plugin required (home-ops)
- [x] H04 Merge and verify T17
- [x] T18 Egress note
- [ ] T22 A new agent pod without hand steps
- [x] T21 Push rule in home-ops

## H01 — Paseo version in the trial pod

- Status: complete. Owner: **owner**, over SSH.
- Files: none (the answer goes into T01's evidence).
- Step: `paseo --version` in the trial pod.
- Evidence: PASS, 2026-12-17: `0.21.5`, the latest release and the version this plan was read against.
- Done: T01 pins 0.21.5.

## T01 — Scaffold the plugin

- Status: complete (2026-12-17; evidence in [handoff.md](handoff.md)).

- Files: `plugins/platform-resume/{paseo-plugin.json,package.json,package-lock.json,tsconfig.json,.gitignore,index.server.ts,server/.gitkeep}`.
- Change: a server-only project in the layout `paseo plugin init --server-only` produces, written by hand (Paseo is not
  installed in dev-workspace). Manifest `id: platform-resume`, `name`, `description`, `requirements.paseo: ">=<H01
  version>"`. `devDependencies` pin `@getpaseo/plugin` and `@getpaseo/protocol` to the H01 version, plus `typescript`,
  `tsx`, `zod`, `@types/node`. Scripts `typecheck`, `test`, `check`. `index.server.ts` returns a no-op cleanup.
- Dependencies: H01.
- Checks: `npm ci`; `npm run typecheck`; `npm test` (no tests yet: the runner exits 0).
- Done: all three exit 0; the lockfile is committed.
- Rollback: delete the directory.

## T02 — CI for the plugin

- Status: complete (2026-12-17): first run on PR A green, run 50044279874 (npm ci, typecheck, 8 of 8 tests).

- Files: `.github/workflows/plugin-check.yaml`.
- Change: on pull requests and pushes to `main` that touch `plugins/**` or the workflow, run `npm ci` and
  `npm run check` in each plugin directory, on `ubuntu-latest` with the Node version from `.nvmrc` or `package.json`
  `engines`. Actions are pinned by SHA. Read-only `contents` permission.
- Dependencies: T01.
- Checks: the workflow passes on the PR that adds it.
- Done: a green run linked in the evidence.
- Rollback: delete the workflow.

## T03 — Config

- Status: complete (2026-12-17). Deviation, with reason: the defaults live in the schema in code, and the file is an
  optional override named by `PLATFORM_RESUME_CONFIG` (the image sets it). Paseo compiles the plugin into a bundle, so a
  file "beside the plugin" cannot be found reliably at run time. `config/example.json` documents every key; a test keeps
  it equal to the defaults.

- Files: `plugins/platform-resume/server/config.ts`, `server/config.test.ts`, `config/default.json`.
- Change: a Zod schema with every default from the spec (class switches: interactive on, scheduled, background and
  subagents off; cache window 55 min; grace 2 min; backoff 15 min doubling to 2 h; caps 3 per stop and 4 per agent per
  day; usage-failure push after 3 failed checks; prompt templates; ntfy topic). Loaded from
  `PLATFORM_RESUME_CONFIG`, else `config/default.json` beside the plugin. A missing or invalid file fails plugin start
  with a clear error, so with `required` the daemon stops visibly.
- Dependencies: T01.
- Checks: tests for defaults from `{}`, override merge, invalid values rejected, missing file error.
- Done: tests pass; the defaults equal the spec's.
- Rollback: revert the files.

## T04 — Limit detection

- Status: complete (2026-12-17; the answer to open question 2 and the evidence are in [handoff.md](handoff.md)). The
  reference has no limit fixtures (only overload ones), so its limit tests were adapted instead of fixture files.

- Files: `server/limit.ts`, `server/limit.test.ts`, `server/fixtures/**`, `THIRD_PARTY_NOTICES.md`;
  findings in `docs/plans/resume-plugin/handoff.md`.
- Change: port `server/limit.ts` and its timeline helper from Usage Auto Resume `4314d20` (MIT; notice and licence
  text kept) and keep its fixtures for Claude and Codex. Drop providers other than Claude and Codex. Read in Paseo's
  Claude and Codex providers how a stopped turn reaches `agent.turn.after` (`failed` with a code, or `completed` with a
  notice) and write the answer (spec open question 2) into the handoff.
- Dependencies: T03.
- Checks: tests for every fixture: limit with a reset time, limit without one, context overflow and billing are not
  limits, a long text quoting a limit is not one, a canceled turn is not one.
- Done: tests pass; the answer to open question 2 is recorded with file and line.
- Rollback: revert the files.

## T05 — Coverage and gates

- Status: complete (2026-12-17): typecheck PASS, 41 tests PASS. The tests caught a mismatch between the class name
  `subagent` and the config key `subagents` (fixed with an explicit map). A login change is not a gate of its own: with
  one login per provider in a pod, T07's one-report-per-provider check covers it.

- Files: `server/coverage.ts`, `server/gates.ts` and their tests.
- Change: pure functions. Coverage by class (parent, `background`, `paseo.schedule-id` label), provider (Claude,
  Codex), API-billed route (OpenRouter environment of the agent), and the metadata override
  `platform-resume.enabled`. Gates as listed in the spec (owner wrote after the stop, pending permission, archived or
  gone, provider/model/login changed, API-billed, switched off, caps). Each returns a reason code used in pushes.
- Dependencies: T04.
- Checks: one test per class, per gate and per override; a scheduled run gives "report only".
- Done: tests pass.
- Rollback: revert the files.

## T06 — Job store

- Status: complete (2026-12-17): typecheck PASS, 51 tests PASS. Added beyond the task text: resumes carry the stop
  chain's attempt count and a fresh agent inherits it, so a fresh → limit → fresh loop still ends at `caps.perStop`;
  pending handovers (old agent to archive) are stored too, so a restart does not lose them.

- Files: `server/store.ts`, `server/store.test.ts`.
- Change: one JSON file under `$PASEO_HOME/plugin-data/platform-resume/` (default `~/.paseo`), written to a temp file
  and renamed, mode `0600`. Writes serialized in-process. One open job per agent. A job is claimed (state `sending`)
  before any prompt or agent creation, so a crash never sends twice; a `sending` job found at start is marked
  `uncertain` and reported, not resent. Unreadable rows are dropped one by one, with a log line.
- Dependencies: T05.
- Checks: tests for round trip, file mode, concurrent writes, restart recovery, claim semantics, a corrupt row.
- Done: tests pass.
- Rollback: revert the files.

## T07 — Usage check

- Status: complete (2026-12-17): typecheck PASS (including a compile-time check that the SDK's `listUsage` result fits),
  59 tests PASS. A provider is renewed when none of its windows is used up; while any is, the latest reset of the
  used-up windows decides.

- Files: `server/usage.ts`, `server/usage.test.ts`.
- Change: at due time call `context.paseo` `listUsage`, select the report for the agent's provider, and decide
  renewed, not yet (with the reported reset time) or unknown. Unknown when the call fails, the report is
  `unavailable` or `error`, or more than one report matches the provider (planning finding: `listUsage` is not scoped to
  an agent). Unknown waits with backoff and does not count toward the cap; after the configured number of failures in
  a row, one push.
- Dependencies: T06.
- Checks: tests with a fake SDK for each outcome, including two reports for one provider.
- Done: tests pass; the result shape matches the pinned `@getpaseo/plugin` types (typecheck).
- Rollback: revert the files.

## T08 — Continue or fresh, archive

- Status: complete (2026-12-17): typecheck PASS, 68 tests PASS. The creation call carries an idempotency key per stop.
  The fresh agent copies provider/model, mode, thinking option and provider options; tool policy, system prompt and MCP
  servers are not on the agent snapshot and are not copied (Paseo's own defaults and other plugins' hooks apply). The
  remote URL is reduced to `owner/repo`, so a token in it never reaches the prompt. Waiting for the first turn before
  archiving is wired in T10. To check in the trial: that the snapshot's `model` is the ID Paseo expects after `provider/`.

- Files: `server/resume.ts`, `server/prompt.ts` and their tests.
- Change: if the stopped turn ended less than the cache window ago, `agent.send(<continue prompt>)`. Otherwise create a
  fresh agent in the same workspace (`workspaces.ref(id).agents.create`) with the old agent's provider, model, mode and
  thinking option, labels linking both, and the fresh-start prompt: repository and branch, last user request
  (truncated), `git status --short`, branch and last 5 commits read with `execFile("git", …)` in the cwd (timeout,
  no shell), old agent ID and title, and the instruction to read the repository's instructions and the branch's state
  file. After the fresh agent's first turn starts (`agent.turn.before` for it, or its `activeTurn`), set metadata on
  both and archive the old agent. If creation fails, the old agent stays and a push says so.
- Dependencies: T07.
- Checks: tests with a fake SDK and a temporary git repository: both paths, prompt content and truncation, archive only
  after the first turn, failure path, a non-git cwd.
- Done: tests pass.
- Rollback: revert the files.

## T09 — ntfy pushes

- Status: complete (2026-12-17): typecheck PASS, 73 tests PASS. Titles follow `scripts/agent-ntfy`
  (`platform-resume - <agent>: <event>`); non-ASCII titles are RFC 2047 encoded because `fetch` refuses them otherwise;
  error messages are not logged verbatim, so a token in one cannot leak.

- Files: `server/notify.ts`, `server/notify.test.ts`.
- Change: POST to `NTFY_URL` with `Authorization: Bearer $NTFY_TOKEN`, title and tags per event (limit seen, resume
  planned, continued, fresh started, cancelled with reason, scheduled run cut, usage checks failing, uncertain job),
  5 s timeout, no redirects. Without the variables, log only. A failed push never blocks a resume.
- Dependencies: T08.
- Checks: tests with a fake `fetch`: headers, body per event, timeout, missing variables.
- Done: tests pass; no token appears in logs (test asserts it).
- Rollback: revert the files.

## T10 — Wiring

- Status: complete (2026-12-17): `npm run check` exit 0, 84 tests. A plugin has no Paseo client outside hook calls, so
  every hook hands its client to the runtime (as Usage Auto Resume does) and the timer waits until one arrives; after a
  restart, Paseo resuming its agents fires hooks at once. `server/paseo-adapter.ts` adapts the SDK and typechecks against
  0.21.5. The API-billed check sees the daemon environment plus each agent's launch overrides from `agent.open.before`,
  not provider environments in Paseo's config (the OpenRouter key never reaches these pods). A missed `agent.turn.before`
  is caught by the tick's sweep; a fresh agent that has not started within 30 minutes is reported.

- Files: `index.server.ts`, `server/runtime.ts`, `server/runtime.test.ts`.
- Change: register `agent.turn.after` (detect, check coverage, record or report) and `agent.turn.before` (archive
  step), a 60 s timer for due jobs, recovery of the store at start, and cleanup that removes hooks and the timer. Logs
  hold IDs and decisions, never prompts, tokens or file contents.
- Dependencies: T09.
- Checks: an end-to-end test with a fake `PluginServerContext`: a limit stop leads to a job, a due job with a renewed
  window leads to a continue or a fresh agent, a gate cancels, a restart recovers. Typecheck.
- Done: tests and typecheck pass; CI green on PR B.
- Rollback: revert the files.

## T11 — Plugin README and public-readiness check

- Status: complete (2026-12-17): README written; run-time imports checked (only `zod`, `node:*` and the plugin's own
  modules); gitleaks over the plugin tree clean; URL hosts, emails and UUIDs in `plugins/` and `docs/` are public, test
  fixtures or lockfile package metadata; no private repository names.

- Files: `plugins/platform-resume/README.md`, `docs/README.md` (plugins row), `docs/handoff.md`, this file.
- Change: what it does, config keys, install from a directory, enable, logs (`paseo plugin logs platform-resume`),
  disable and rollback. Check the plugin tree for hostnames, Bitwarden IDs, tokens and private repository names
  (the repository is public after H05).
- Dependencies: T10.
- Checks: link check; a grep for the private domain, `bws`, token patterns: no hits.
- Done: README merged with PR B.
- Rollback: revert.

## T12 — Work-state skill (claude-plugins)

- Status: complete (2026-12-17, mmalyska/claude-plugins#48, tag `ai-workflow-v0.1.6`). Was: skill written on claude-plugins branch `feat/work-state-skill` (commit `ffc511a`),
  development-lifecycle 1.3.0 → 1.4.0; `python3 -B -m unittest discover -s tests` PASS (100 tests, 3 skipped), hook tests
  PASS (100), `scripts/check_version_bump.py origin/main` PASS. Done when its PR is merged and tagged.
- Owner decision (2026-12-17): agents may push their own work branch to keep state safe (never the default branch,
  never force, no PR without the owner's word); a repository's own rules win until changed. Recorded in `idea.md`.

- Files: `plugins/development-lifecycle/skills/work-state/SKILL.md`, the plugin's manifests (version bump by
  `scripts/bump_version.py development-lifecycle minor`), fixtures it refreshes.
- Change: a skill for both CLIs. Find the branch's state file through the repository's `AGENTS.md` line; keep it
  current (where the work stands, decisions, what waits for the owner, the exact next step); update it at each
  milestone, commit it and push the branch, because a limit stop leaves no quota to write it; when there is no line,
  use the repository's handoff convention or ask.
- Dependencies: none. Read claude-plugins `README.md` and `docs/codex.md` first (no `AGENTS.md` there).
- Checks: the repository's CI and `tests/`; version bump check.
- Done: PR merged; tag `ai-workflow-vX.Y.Z` exists.
- Rollback: revert; bump again.

## T13 — Global instruction and plugin pin (dotfiles)

- Status: complete (2026-12-17, mmalyska/dotfiles#39): push rule and state-file convention in
  `home/.chezmoitemplates/workspace-agents.md` (the generated `/workspaces/AGENTS.md`), pin `ai-workflow-v0.1.6`;
  `tests/ai/run.sh` 25 PASS. Workspaces pick it up at their next `chezmoi apply`.

- Files: `home/AGENTS.md`, `home/.chezmoidata/ai-workflow.yaml` (pins the claude-plugins `ai-workflow-vX.Y.Z`
  revision; Renovate may already propose the bump), tests if a golden file changes.
- Change: one line: keep the branch's state file current and pushed (skill `work-state`); change "Push and open PRs only
  when the owner asks" in `home/.chezmoitemplates/workspace-agents.md` (and `home/AGENTS.md` if it says the same) to the
  owner's 2026-12-17 rule: pushing your own work branch is allowed, never the default branch or force, PRs only on the
  owner's word; accept the T12 version per the release sequence in claude-plugins `docs/workflow/compatibility.md`.
- Dependencies: T12. Read dotfiles `docs/remote-workspace.md` first.
- Checks: `bash tests/ai/run.sh`; no private names (public repository).
- Done: PR merged; after `chezmoi apply`, the line is in `~/AGENTS.md` (owner applies in pods that use dotfiles).
- Rollback: revert.

## T14 — State line in each repository's `AGENTS.md`

- Status: complete (2026-12-17): home-ops#6771, containers#854, dotfiles#40, claude-plugins#49. Owner: create a minimal
  `AGENTS.md` where a repository has none. Branches pushed:
  home-ops `docs/agents-state-line` (line in "Plans": the plan whose `plan.md` names the branch), containers
  `docs/agents-state-line` (new "Work state" section, `.plans/<slug>/`), dotfiles `docs/agents-md` (new `AGENTS.md`,
  `docs/plans/<slug>/`, inventory updated for dotfiles and claude-plugins), claude-plugins `docs/agents-md` (new
  `AGENTS.md`). talos-jetson-orin is skipped (owner, 2026-12-17): its fork `main` mirrors upstream (0 ahead), so a file
  there would ride along in upstream PRs; its work lives in the upstream PR branch.

- Files: `AGENTS.md` in home-ops, containers, talos-jetson-orin (if it gets one), dotfiles and claude-plugins (both
  have none: create a minimal one or put the line in their `README.md`, owner's choice at that PR).
- Change: the one line of home-ops new-repository section 7, for example home-ops: "a branch `<type>/<slug>` working on
  a plan keeps its state in `.plans/<slug>/`". Each repository's own instructions are read first, and its existing
  convention wins over the example.
- Dependencies: none.
- Checks: each repository's own checks (home-ops: prettier, markdownlint, `.agents` instruction tests).
- Done: one merged PR per repository; agent-platform already has it.
- Rollback: revert per repository.

## H02 — Install in the trial pod

- Status: complete (2026-12-17, owner): installed from `/workspaces/agent-platform/plugins/platform-resume`, not
  required. It first showed `disabled` because the daemon-wide `pluginsEnabled` switch was off; after turning it on,
  `paseo plugin logs platform-resume` showed `Loading plugin` and `Plugin ready` (14:02 UTC).

- Owner: **owner**, over SSH, with the commit of merged PR B.
- Steps: raise Paseo to the H01/T01 version if needed; `git clone` agent-platform to a directory on the home volume
  and check out the commit; `paseo plugin install <dir>/plugins/platform-resume`; `pluginsEnabled: true` if not yet;
  do **not** mark it required; set `PLATFORM_RESUME_CONFIG` only if the defaults need changing; `paseo plugin ls`
  shows it running; `paseo plugin logs platform-resume` shows the start line.
- Dependencies: T11; T12–T13 merged so trial agents keep state files.
- Done: the plugin runs; the owner sends the `plugin ls` line and the start log.
- Rollback: `paseo plugin disable platform-resume`, then `remove`.

## H03 — Observe a real limit stop

- Status: complete (2026-12-17, owner; results in [handoff.md](handoff.md), "Trial results"). A Claude chat reached its
  limit, the "usage limit" push arrived, and after the reset the same session continued with a "continued" push.

- Owner: **owner**.
- Steps: work with one Claude agent (and later one Codex agent) on a scratch task until a usage limit stops it, or
  wait for one in normal work. Keep the pushes. After the reset, check that the plugin continued or started fresh as
  the spec says, and that the old agent was archived.
- Dependencies: H02.
- Done: the owner sends the pushes and `paseo plugin logs platform-resume` around the stop and the resume.

## T15 — Trial results and fixes

- Status: complete (2026-12-17, PR #22): results recorded; fix: the plugin logged nothing on the success path, so every decision
  now leaves a log line; the real Claude notice from the trial is a test (88 tests PASS).

- Files: `docs/plans/resume-plugin/handoff.md` (results), fixtures from the real stop (redacted), fixes in
  `plugins/platform-resume/**`.
- Change: record what happened against each success criterion; add the real limit notice as a fixture; fix what broke.
- Dependencies: H03.
- Checks: plugin checks; CI.
- Done: every success criterion has PASS or a fix with a new trial; results in the handoff.
- Rollback: revert fixes.

## T19 — Public-readiness audit of agent-platform

- Status: complete (2026-12-17; findings in [handoff.md](handoff.md); licence and exposure judgement wait for the owner).

- Files: findings in `docs/plans/resume-plugin/handoff.md`; fixes anywhere in the tree.
- Change: scan the working tree **and the full git history** for the private domain, hostnames, IP addresses,
  Bitwarden IDs, tokens and keys, private repository names, and personal data beyond the owner's public GitHub
  identity (for example `gitleaks detect` over history if available, plus targeted `git log -p` greps). Fix findings in
  the tree by PR. List findings that live only in history for the owner.
- Dependencies: none (best before T01's PRs add more history).
- Checks: the scans' commands and outputs recorded; zero findings in the tree after fixes.
- Done: the owner has the findings list and decides on history (rewrite or accept).
- Rollback: revert fixes.

## H05 — Make agent-platform public

- Status: complete (2026-12-17): `gh repo view` prints `PUBLIC`; an anonymous raw fetch answers 200; GitHub detects
  the licence as MIT; no forks.

- Owner: **owner**. After T19: Settings → General → Change visibility → Public (or `gh repo edit mmalyska/agent-platform
  --visibility public --accept-visibility-change-consequences`). Outward-facing and hard to undo (forks and caches may
  keep copies), so only the owner does it.
- Done: `gh repo view mmalyska/agent-platform --json visibility` prints `PUBLIC`.

## T20 — New-repository requirements for agent-platform

- Status: complete (2026-12-18, PR #24; evidence in "T20: repository settings" in [handoff.md](handoff.md)).
- Files: `.github/CODEOWNERS`, `.github/workflows/triage-label.yaml`, `.github/renovate.json5`,
  `.github/workflows/scheduled-renovate.yaml`, `.github/workflows/plugin-check.yaml` (no path filter on PRs, so it can
  be a required check), `AGENTS.md` (no longer "private on GitHub Free").
- Change: everything in home-ops `docs/src/contributing/new-repository.md` sections 1–5 (7 is done). The ruleset and
  labels are repository settings: give the owner the exact `gh` commands, or apply them only with the owner's word.
  Add `plugin-check` as a required status check.
- Dependencies: H05 (rulesets on a free plan need a public repository).
- Checks: `gh api repos/mmalyska/agent-platform/rules/branches/main` shows the rules; Renovate opens its onboarding or
  first PR.
- Done: Hermes' gate G5 would pass for the repository.
- Rollback: revert files; delete the ruleset (owner).

## T16 — Image: Paseo, `agent-ntfy`, plugin in `dev-workstation`

- Status: complete (2026-12-18, mmalyska/containers#855). See "T16: image" in [handoff.md](handoff.md).
- Files: containers `apps/dev-workstation/{mise.toml or Dockerfile, ci/goss.yaml, README.md}` (D1 (a)).
- Change: Paseo pinned with a Renovate comment; `agent-ntfy` at a fixed path; the plugin copied from the public
  agent-platform at a pinned commit or tag to `/opt/paseo-plugins/platform-resume` (root-owned), its dependencies
  resolved at build time; Goss checks for `paseo --version`, the plugin directory and its owner. Paseo is inert in
  dev-workspace and Hermes, which never start it.
- Dependencies: T15, H05. Read containers `AGENTS.md` first.
- Checks: `cue vet` if metadata changes; `task APP=<image> CHANNEL=stable test`; PR build green.
- Done: PR merged and the image published (by containers CI).
- Rollback: revert; the previous image stays pinned in home-ops until the owner merges its update.

## T17 — Trial pod from the image, plugin required (home-ops)

- Status: complete (2026-12-18, mmalyska/home-ops#6783). See "T17 and H04: trial pod" in
  [handoff.md](handoff.md).
- Files: `cluster/apps/ai/agent-workspaces/values.yaml` (daemon command uses the image's Paseo, plugin installed from
  `/opt/paseo-plugins/platform-resume`; `required: true` in the Paseo config), `docs/src/k8s/agent-workspaces.md` (trial section without hand steps).
- Change: the daemon no longer waits for a hand-installed Paseo; a new home volume works without steps. The settings
  drift check (decision 2026-12-16) can follow in the same PR or a later one.
- Dependencies: T16, and the owner's merge of the image update.
- Checks: `helm template` / `task lint:manifests -- agent-workspaces`; prettier and markdownlint on the doc; the PR
  states that merging restarts the trial pod. The image update itself (Renovate PR in home-ops) restarts every
  workspace on `dev-workstation`, dev-workspace and Hermes included: the owner merges it at a quiet time.
- Done: PR open with an impact statement; merge is H04.
- Rollback: revert the PR (owner merges the revert).

## H04 — Merge and verify T17

- Status: complete (2026-12-18). Evidence in "T17 and H04: trial pod" in [handoff.md](handoff.md).
- Owner: **owner**. Merge, sync if needed, then in the pod: `paseo plugin ls` shows `platform-resume` running and
  required; the "daemon started" push arrives.
- Done: the owner reports both; the build session records them in the handoff and marks the plan done.

## T21 — Push rule in home-ops

- Status: complete (2026-12-17, mmalyska/home-ops#6770). Also removed the references to the instruction tests and CI job
  that home-ops dropped in #6073.

- Files: home-ops `AGENTS.md` (Permissions and Consent table), `.agents/policy/permissions.md`, `.claude/settings.json`,
  and the `.agents` instruction tests if they pin the table.
- Change: split DELIVERY so that `git push` of the agent's own work branch (not `main`, no force) is allowed without
  asking, as the owner decided on 2026-12-17; PR creation and comments stay on instruction. Read home-ops `AGENTS.md`
  and `.agents/README.md` first; keep `.claude/settings.json` and `permissions.md` in step.
- Dependencies: none. Hermes and other non-interactive runs keep their own, stricter rules.
- Checks: home-ops instruction tests, prettier, markdownlint; a dry read that `git push origin HEAD` on a feature branch
  matches the new allow rule and `git push origin main` or `--force` does not.
- Done: PR merged by the owner.
- Rollback: revert.

## T18 — Egress note

- Status: complete (2026-12-18, mmalyska/home-ops#6783, in `.plans/TODO.md`).
- Files: home-ops `.plans/TODO.md` (or the Cilium egress plan, if its owner agrees).
- Change: Paseo pods need `api.anthropic.com` (Claude Code and Paseo's usage source), `chatgpt.com` (Codex and Paseo's
  usage source) and the ntfy route; record it where the egress policy for AI workspaces will be written.
- Dependencies: none.
- Checks: home-ops prettier.
- Done: PR merged.
- Rollback: revert.

## T22 — A new agent pod without hand steps

- Status: in_progress (2026-12-18). The hooks are in the image and the password is in the pod's Secret; the image update in home-ops is left; see "T22" in
  [handoff.md](handoff.md). Goal: add the pod in git, log in to Claude Code and Codex once, and
  it runs. After T17 a new home volume still needs the Paseo password, the `agent-ntfy` hooks and Codex's trust in them.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml` (`envRefs`, `allowedBwsRefs`, the start script of the
  `paseo` container), `docs/src/k8s/agent-workspaces.md`; containers `apps/dev-workstation/**` if the hooks ship in the
  image; `scripts/hooks.md` here.
- Change:
  1. **Paseo password** (owner's decision, 2026-12-18): from Bitwarden, passed to the pod as `PASEO_PASSWORD` through
     `envRefs`; the start script of T17 accepts it. Each pod has its own password, used nowhere else.
     - Accepted trade-off: every process of the pod, the agents included, can read the plain password. Agents there
       already control their own daemon, so it gives them little.
     - Rejected: setting it by hand over SSH (only a hash in the pod, but a hand step per new home volume), and a secret
       mounted only into the `paseo` container (more to build, and agents run in that container and could read it).
     - The owner creates the secret in the `cluster` Bitwarden project. With the variable set, Paseo refuses
       `paseo daemon set-password`: the password is changed in Bitwarden, followed by a pod restart.
  2. **Hooks, without a trust question** (researched 2026-12-18): ship them in the image as system-wide, managed hooks.
     They are root-owned, apply on every home volume, and add to the user's own hooks.
     - Claude Code: `/etc/claude-code/managed-settings.d/*.json`. Managed hooks merge with the user's, and the same
       command in both runs once (docs: settings, hooks, managed settings). The docs name no approval prompt for them.
     - Codex 0.166.0: hooks of the system layer in `/etc/codex` count as managed, and managed hooks are not checked for
       trust (`codex-rs/hooks/src/engine/discovery.rs`: `hook_metadata_for_config_layer_source`, `hook_trust_status`).
       The image test asks Codex itself (`codex app-server`, `hooks/list`) for the status `managed`.
     - `agent-ntfy` does nothing, not even a log line, where no push target is set (dev-workspace, Hermes).
     - In the trial pod, remove the hooks from `~/.codex/hooks.json` afterwards, or Codex may push twice.
- Not in scope: the logins of Claude Code and Codex (the owner's subscriptions, in a browser; kept on the backed-up home
  volume), and the one-time move of the trial pod (H04).
- Dependencies: H04 (Paseo runs from the image), and the owner's Bitwarden secret for the password.
- Checks: those of T17; the start script with stubs for a new volume and for existing hook files; then a pod with an
  empty home volume (the owner's step).
- Done: on an empty home volume only the two logins are left.
- Rollback: revert the PRs. The password then comes from Paseo's config again (`paseo daemon set-password`).
