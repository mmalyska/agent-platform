# Handoff: resume plugin build

State of the build of [plan.md](plan.md) (tasks in [tasks.md](tasks.md)). Updated 2026-12-17, session 6.

## Where it stands

- PR B (#19) merged 2026-12-17: the plugin's behaviour (T04–T11) is on `main`.
- **T12 in review:** claude-plugins branch `feat/work-state-skill` (`ffc511a`), skill `work-state`,
  development-lifecycle 1.4.0, all repository checks PASS. Done when merged and tagged.
- **Owner decision 2026-12-17:** agents may push their own work branch to keep state safe (never the default branch,
  never force, no PR without the owner's word); a repository's own rules win until changed. Recorded in `idea.md` and
  agent-platform `AGENTS.md`; T13 carries it into the global instructions; new T21 changes home-ops.
- Next: T13 (dotfiles, after T12 is tagged), T21 (home-ops), T14 (`AGENTS.md` lines); **H02, the owner's step:**
  install the plugin in the trial pod, not required (commands in `plugins/platform-resume/README.md`).
- To check in the trial (H03), beyond the success criteria:
  - the snapshot's `model` is the ID Paseo expects after `provider/` (T08);
  - the real Claude and Codex limit notices, which become fixtures in T15;
  - that hooks arrive soon after a restart, so the timer gets its client.
- H05 can go ahead when the owner wants (see the T19 findings below).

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
