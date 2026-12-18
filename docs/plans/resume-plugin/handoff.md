# Handoff: resume plugin build

State of the build of [plan.md](plan.md) (tasks in [tasks.md](tasks.md)). Updated 2026-12-18, session 7.

## Where it stands

**The v1 plan is complete (2026-12-18, session 7).** The trial pod runs Paseo, the plugin (required), its password and the
push hooks from the image and Bitwarden; a new pod needs only the logins of Claude Code and Codex.

- **Done:**
  - T01–T15: the plugin, its CI, agent instructions in every repository, the trial results and fixes (PRs #18, #19,
    #22).
  - T19 and T21: the audit; home-ops' push rule.
  - H01–H03: Paseo 0.21.5, the plugin installed in the trial pod (not required), a real limit stop handled.
  - H05: the repository is public, MIT.
  - T16–T18, T20, T22, H04: the image, the trial pod on it, repository requirements, a new pod without hand steps.
- **Next:** nothing in this plan. The next version, with an image of its own, is in [spec.md](spec.md), "Out of scope".
- **Open checks for a later limit stop:**
  - the fresh-agent path (a stop more than 55 minutes old at the reset);
  - a Codex agent;
  - a gate cancelling;
  - the snapshot's `model` value after `provider/`;
  - hooks arriving soon after a daemon restart.

## T16: image (containers, `apps/dev-workstation`)

| What | Where in the image | Pin |
|---|---|---|
| Paseo (`npm:@getpaseo/cli` through mise) | `paseo` on `PATH` | 0.21.5, the trialled version; Renovate opens a PR only when ticked in the dashboard |
| `agent-ntfy` | `/usr/local/bin/agent-ntfy` | `AGENT_PLATFORM_SHA`, weekly with the other tools |
| The plugin, root-owned | `/opt/paseo-plugins/platform-resume` | the same commit |

Checked in the source of Paseo 0.21.5 and its packages:

- Plugins are compiled in memory, so a read-only directory works and no `npm install` is needed.
- `node-pty` ships prebuilt binaries for x64 and arm64; mise runs no install scripts and the image has no compiler.
- The Claude Agent SDK brings its own Claude Code binary (371 MB per libc variant). Paseo always starts the `claude` it
  finds and fails without one, so the build deletes the bundled ones. The rest of Paseo is about 330 MB unpacked.
- Paseo's self-update cannot write to `/opt/mise`.
- No published advisory affects 0.21.5 (read 2026-12-18); 0.21.6 lists fixes only.

| Check | Result |
|---|---|
| `cue vet`, Renovate config validator, `gitleaks` | PASS |
| Fetching the plugin and `agent-ntfy` by commit | PASS (in a scratch directory) |
| Image build and Goss on amd64 and arm64 | PASS: containers run 50283264013, 114 checks on each platform, 0 failed. One of them starts a Paseo daemon with the plugin required from its read-only directory: `platform-resume` is `running` |

## T17 and H04: trial pod

What the home-ops branch does: the container `paseo` runs `/usr/local/bin/paseo`. On a new home volume it writes a
config that requires the plugin and resumes agents after a restart. It waits until a password is set, because Paseo has no
authentication without one. It never changes an existing config, but the start push says when the plugin entry differs.

| Check (2026-12-18) | Result |
|---|---|
| `task lint:manifests -- agent-workspaces`, chart test, prettier, yamllint, shellcheck of the start script | PASS |
| Start script with stubs: new volume, second start, existing config with the old plugin path | PASS |
| In the pod, after the merge (home-ops#6783) | PASS: Argo CD Synced and Healthy; both containers on the new image, 0 restarts; password authentication on; the expected "config does not require the plugin" push at the first start |
| H04, the plugin entry switched at 11:50 UTC | PASS: `plugin ls` shows `/opt/paseo-plugins/platform-resume`, running, required; its log says `started: 0 waiting jobs, 0 handovers, 0 uncertain` |
| H04, old installs and hooks | PASS after a correction: the old installs are gone from `~/.local/bin`. Claude Code's hooks used `~/.local/bin/agent-ntfy`, which the `sed` below did not match, so they were broken until the owner fixed the path. The owner then confirmed that pushes arrive with the corrected hooks (2026-12-18) |
| A restart with the plugin required | NOT RUN in the pod; the image's Goss test covers it |

**H04, after the merge and the pod restart,** over SSH in the trial pod (the first start push says that the config does
not require the image's plugin, which is expected):

```sh
paseo=/usr/local/bin/paseo
$paseo plugin remove platform-resume        # the copy from the git checkout; its jobs and history stay
$paseo plugin install /opt/paseo-plugins/platform-resume
$paseo plugin require platform-resume
npm uninstall -g @getpaseo/cli              # the old Paseo in ~/.local, else it wins in an SSH session
sed -i -E 's#(/home/vscode|~)/.local/bin/agent-ntfy#/usr/local/bin/agent-ntfy#g' ~/.claude/settings.json ~/.codex/hooks.json
rm ~/.local/bin/agent-ntfy
hash -r; command -v paseo                   # /usr/local/bin/paseo
paseo plugin ls                             # platform-resume: running, required
```

Then run `codex`, `/hooks`, and trust the changed hooks: until then Codex skips them silently.

## T22: a new agent pod without hand steps

| Part | Where | State |
|---|---|---|
| Hook files, quiet `agent-ntfy`, the decision for an image of its own in the next version | #29 | Merged |
| Hooks installed in the image, Goss tests | containers#856 | Merged, with the test fix #857; published as `sha256:23c9aa4e…` |
| `PASEO_PASSWORD` from Bitwarden | home-ops#6784, #6785, #6786 | Merged; in the pod's Secret since 12:28 UTC, used from the next pod start |

In the trial pod since 13:03 UTC on 2026-12-18 (home-ops#6787): all pods on the new image, the daemon runs with the required
plugin and password authentication, and Codex runs its built-in hook without a trust question.

A new chat sent two "finished" pushes. The hooks were not doubled: Paseo names a new workspace with a hidden turn, with
Claude Haiku by default, and that turn fires the Stop hook too (log: `claude Stop` 13 seconds before `codex Stop`).
`agent-ntfy` now skips replies that are exactly one of Paseo's JSON schemas (`scripts/test-agent-ntfy.sh`, 12 cases).

The fix reaches the pods through `AGENT_PLATFORM_SHA` in containers (Renovate, weekly) and the next image update in
   home-ops. Until then a new workspace sends one extra push for its name.

With the hooks gone from the home directory, a push from Claude Code arrived too (the owner, 2026-12-18): both CLIs push
through the hooks of the image alone.

**Lesson:** a new secret for an existing workspace takes two PRs, first `allowedBwsRefs`, then `envRefs`. Both in one
(#6784) left Argo CD in `ComparisonError`: its server-side diff is tested against the live allowlist. It is in the
home-ops docs now.

| Check (2026-12-18) | Result |
|---|---|
| `agent-ntfy`: no target (no output, no files), only one variable set (logged), both set (pushes) | PASS, with curl stubbed; shellcheck PASS |
| Codex 0.166.0 reads `hooks/codex.json` | PASS: 2 hooks, no warnings; `untrusted` from a home directory, as expected |
| The same hooks in `/etc/codex` are `managed` | PASS: containers run 50291889210, both platforms, 117 checks each, 0 failed |
| Claude Code runs the hooks from `managed-settings.d` | PASS: a push arrived in the trial pod without hooks in the home directory (the owner, 2026-12-18) |
| The cluster reads the password | PASS: ExternalSecret `SecretSynced` with `PASEO_PASSWORD`; app Synced and Healthy; no pod restarted |

## T20: repository settings

Complete on 2026-12-18:

- `rudi-the-brain` has write access, the `triage/*` labels exist, Dependabot security updates are off (the owner's word).
- The `bendo-bot` app and its secrets work: the first Renovate run after the merge passed and opened the dashboard (#26).
- The owner imported the ruleset `hermes-protection` on the website (the workspace token has no Administration
  permission, on purpose). `gh api repos/mmalyska/agent-platform/rules/branches/main` shows deletion, force push, pull
  request (one code-owner approval, last push approved, rebase only) and the required check
  `Typecheck and test (platform-resume)`.
- A new plugin in the `plugin-check` matrix needs its own required check in the ruleset.

## Trial results (H03, 2026-12-17)

Plugin started 14:02:03 UTC (`Loading plugin`, `Plugin ready`). A Claude chat stopped on its usage limit shortly after.

| Success criterion (spec) | Result | Evidence |
|---|---|---|
| A limit stop is recorded and pushed | PASS | The owner received the "usage limit" push |
| The window's renewal is checked before acting | PASS | Resume only after the reset; no resume before it |
| Within the cache window the same session continues | PASS | The chat received the plugin's configured continue prompt word for word ("Your last turn was stopped by a usage limit, which has now renewed. Continue the unfinished work from where it stopped."); "continued" push; `state.json` `resumes` has one entry for agent `5e72da65…` at 14:12:03.669Z, attempt 1, and no `handovers` (a fresh start would have left one) |
| Resumed within 10 minutes of the renewal | PASS | 14:12:03 is the plugin's 60-second tick after start; `jobs` empty afterwards |
| Jobs survive a restart, never sent twice | NOT RUN in the trial | Unit tests only |
| A fresh agent after the cache window, old one archived | NOT RUN in the trial | The stop was less than 55 minutes old at the reset; unit tests only |
| Codex stops | NOT RUN in the trial | Only a Claude chat was used |
| Gates cancel with a push | NOT RUN in the trial | The owner did not write during the wait; unit tests only |

**Finding, fixed in T15:** `paseo plugin logs platform-resume` showed only Paseo's two start lines. The plugin pushed on
every step but logged only when it ignored an agent or something failed, so a successful run left no trace in the log
(the README claimed otherwise). Every decision is now logged with the agent ID: start-up counts, stop recorded with its
reset and next check, usage not renewed or unknown, cancelled with reason, continued, fresh agent started or failed,
old agent archived.

**The real notice**, as Paseo showed it in the chat: `[System Error] You've hit your 5-hour limit · resets 2:10pm (UTC) · out
of usage credits`. The reset 14:10 UTC plus the 2-minute grace is 14:12, the minute the plugin resumed. It is now a test
in `server/limit.test.ts`, checked as the failed turn's error and as a timeline message (88 tests PASS).

## Constraints found while building

- **Run-time imports:** Paseo gives a server plugin only `@getpaseo/plugin`, its `/server*` entries and `zod`
  (`public-docs/plugins/reference.md`, "Server runtime"), plus Node's own modules. Types from other packages must be
  derived from `@getpaseo/plugin` (`server/paseo-types.ts`), never imported at run time.

## T04: how a limit stop arrives (spec open question 2, answered)

In Paseo 0.21.5 both providers report a usage-limit stop as a **failed turn whose error message is the provider's
notice**. The plugin receives `outcome: { kind: "failed", error: { message, code } }`
(`packages/server/src/server/plugins/lifecycle/index.ts:396`).

- Claude Code ends such a turn with a `result` of subtype `success` and `is_error`. Paseo turns it into `turn_failed`
  with the result text (`providers/claude/agent.ts`, `appendTurnOutcomeEvents`). `code` is set only when the text
  contains "code N".
- Codex ends it with turn status `failed`. Paseo emits `turn_failed` with the turn's `errorMessage`
  (`providers/codex-app-server-agent.ts`, near line 7550).
- Detection therefore reads the outcome first, then the turn's error and notice items, then a short closing assistant
  text (older Paseo versions reported Claude's notice that way; the case stays covered).

T04 evidence: `npm run typecheck` PASS; `npm test` PASS, 31 tests (23 limit cases: 21 adapted from the reference, 2
for the 0.21.5 shape). The real notices from the trial (H03) become fixtures in T15.

## T19: public-readiness audit (2026-12-17, at `876ff45`)

| Check | Command or method | Result |
|---|---|---|
| Secrets in history | `gitleaks git --redact .` (gitleaks 8.30.1), 54 commits | PASS: no leaks |
| Secrets in the tree | `gitleaks dir --redact .` | PASS: no leaks |
| Hosts and addresses | every domain, URL host and IPv4 in `git log -p --all` | PASS: only public services (GitHub, Anthropic, OpenAI, OpenRouter, Paseo, ntfy docs, Sillage, OpenHands and similar), loopback, `0.0.0.0` and `ntfy.example.org` |
| Bitwarden IDs | UUID pattern over history | PASS: none |
| Emails and keys | email pattern; SSH and private key headers | PASS: none |
| Commit identities | `git log --all --format='%an <%ae> %cn <%ce>'` | PASS: only the owner's GitHub noreply address (and GitHub's for one merge) |
| Private repository names | names of the owner's private repositories, as words, over history | PASS: only `agent-platform` itself |
| PR and issue text | titles, bodies, comments and review comments of every PR and issue, same checks plus gitleaks | PASS |
| Passwords in prose | `git grep -i password` | PASS: every hit describes Paseo's behaviour; no value |

Nothing to fix in the tree, and nothing found only in history, so no history rewrite is needed.

**For the owner before H05:**

1. **Licence:** the owner chose **MIT** (2026-12-17); `LICENSE` is added with PR A. Code ported from Usage Auto
   Resume (MIT) keeps its notice.
2. **What a public reader learns** (no fix needed, a judgement): the documents describe the trial setup's security
   posture (Paseo on a LAN-only route behind one password, one daemon as one trust domain, the egress gaps), the
   bot account names (already public in home-ops) and that the owner uses Claude Pro and ChatGPT Plus. No hostname,
   address or credential is in them.

## T01: evidence

| Check | Result |
|---|---|
| `npm install` | PASS: 22 packages, 78 MB, no React Native (server-only, as Paseo's scaffold) |
| `npm run typecheck` | PASS (exit 0) |
| `npm test` | PASS: 1 test (the entry point returns a cleanup function) |
| `npm ci` from the lockfile, after deleting `node_modules` | PASS |

Notes:
- npm 11 skipped esbuild's install script ("not yet covered by allowScripts"); `tsx` works through esbuild's platform
  package, so nothing is approved.
- Imports are extensionless, as in Paseo's examples.
- `zod` is pinned to 4.6.7, the exact peer version of `@getpaseo/plugin` 0.21.5.

## T02 and T03: evidence

| Check | Result |
|---|---|
| T02 workflow lint | NOT RUN locally (no actionlint or YAML parser in dev-workspace) |
| T02 first run | PASS: run 50044279874 on PR #18, every step green, 8 of 8 tests, 16 s |
| T02 actions pinned | `actions/checkout` v7.0.1 `3d3c42e`, `actions/setup-node` v7.2.0 `8fccf15` (latest releases, 2026-12-17); Node from `.nvmrc` (26, as in the image) |
| T03 `npm run typecheck` | PASS (exit 0) |
| T03 `npm test` | PASS: 8 tests (defaults equal the spec's; nested partial overrides; 11 invalid inputs rejected; no file without the variable; file read and merged; missing, unparsable and invalid file errors; `config/example.json` equals the defaults) |

## Lessons

- `gh pr checks` fails in dev-workspace ("Resource not accessible by personal access token": the fine-grained token
  cannot read the check rollup). Read CI with `gh run list` and `gh run view <id> --json jobs` instead.
- Self-review of PR B (local pass by the author, not an independent review) found a race: a stop recorded while a
  resume was being sent was deleted when the resume was recorded. `finishResume` now ends only a job still in
  `sending`; a test covers it.
