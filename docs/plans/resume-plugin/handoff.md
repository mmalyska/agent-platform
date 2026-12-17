# Handoff: resume plugin build

State of the build of [plan.md](plan.md) (tasks in [tasks.md](tasks.md)). Updated 2026-12-17, session 6.

## Where it stands

- Branch `feat/resume-plugin-scaffold` (worktree `.worktrees/feat/resume-plugin-scaffold`), from `main` at `876ff45`.
- **T19 done** (findings below): nothing in the tree or the history needs a fix before the repository goes public. Two
  points wait for the owner.
- **T01 done**: `plugins/platform-resume/` scaffolded by hand in the layout of Paseo's `paseo plugin init --server-only`
  (read in `packages/cli/src/commands/plugin/scaffold.ts` at `b3872ba`), pinned to Paseo 0.21.5.
- Next: T02 (CI), T03 (config); then PR A (T01–T03) when the owner asks.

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

1. **No licence.** A public repository without a `LICENSE` file is "all rights reserved". The plugin will port code
   from Usage Auto Resume (MIT), which any common licence allows with its notice kept. Pick one (for example MIT or
   Apache-2.0) or keep none; T20 adds the file.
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
