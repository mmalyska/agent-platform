# Handoff: resume plugin build

State of the build of [plan.md](plan.md) (tasks in [tasks.md](tasks.md)). Updated 2026-12-17, session 6.

## Where it stands

- Branch `feat/resume-plugin-scaffold` (worktree `.worktrees/feat/resume-plugin-scaffold`), from `main` at `876ff45`:
  PR A (T01–T03), plus the MIT `LICENSE` the owner chose on 2026-12-17.
- **T19 done** (findings below): nothing in the tree or the history needs a fix before the repository goes public. The
  owner chose MIT; the exposure judgement (point 2 below) is still the owner's before H05.
- **T01, T02, T03 done** (evidence below). PR A is #18.
- Next: after PR A merges, T04 on `feat/resume-plugin-behaviour` (PR B is T04–T11).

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
