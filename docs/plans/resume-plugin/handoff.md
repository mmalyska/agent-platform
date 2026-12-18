# Handoff: resume plugin build

State of the build of [plan.md](plan.md) (tasks in [tasks.md](tasks.md)). Updated 2026-12-18, session 7.

## Where it stands

Updated 2026-12-18, session 7. In progress: **T20** on branch `chore/resume-plugin-repo-requirements`. Its files are
done; the repository settings wait for the owner (next section). The owner chose T20 before T16.

- **Done:**
  - T01–T15: the plugin, its CI, agent instructions in every repository, the trial results and fixes (PRs #18, #19,
    #22).
  - T19 and T21: the audit; home-ops' push rule.
  - H01–H03: Paseo 0.21.5, the plugin installed in the trial pod (not required), a real limit stop handled.
  - H05: the repository is public, MIT.
- **Next:**
  - **T20:** the owner's settings below, then the merge, then the checks at the end of that section.
  - **T16:** containers `apps/dev-workstation`:
    - Paseo pinned with a Renovate comment;
    - `agent-ntfy` at a fixed path;
    - the plugin copied from public agent-platform at a pinned commit to `/opt/paseo-plugins/platform-resume`,
      root-owned;
    - Goss checks.

    Read containers `AGENTS.md` first. Paseo is inert in dev-workspace and Hermes.
  - Then **T17** (home-ops: the trial pod's daemon from the image, plugin required, docs without hand steps), **H04**
    (the owner merges and verifies), and **T18** (egress note, any time).
- **The owner's next small step:** `git -C /workspaces/agent-platform pull && paseo plugin reload platform-resume` in
  the trial pod, for the decision logging from #22.
- **Open checks for a later limit stop:**
  - the fresh-agent path (a stop more than 55 minutes old at the reset);
  - a Codex agent;
  - a gate cancelling;
  - the snapshot's `model` value after `provider/`;
  - hooks arriving soon after a daemon restart.

## T20: repository settings (the owner's)

Do steps 1 to 4 **before merging** the T20 PR: the merge starts Renovate, which fails without the app and secrets.

1. **Collaborator:** invite `rudi-the-brain` with write access, and accept the invitation from that account. Only
   `mmalyska` and `agent-rosie` have access today, and GitHub ignores a code owner without write access.
2. **Renovate app:** install `bendo-bot` on the repository.
3. **Secrets:** each command prompts for the value or reads the key file.

   ```sh
   gh secret set BOT_APP_CLIENT_ID --repo mmalyska/agent-platform
   gh secret set BOT_APP_PRIVATE_KEY --repo mmalyska/agent-platform < <path to the app's private key>
   ```

4. **Labels:**

   ```sh
   gh label create triage/needed --repo mmalyska/agent-platform --color fbca04 --description "Not checked, or the diff changed"
   gh label create triage/clean --repo mmalyska/agent-platform --color 0e8a16 --description "Passed every gate"
   gh label create triage/owner --repo mmalyska/agent-platform --color d93f0b --description "Waiting for the owner"
   ```

5. **Dependabot:** turn off security updates (Settings, Advanced Security); keep the alerts on, Renovate reads them.
   Two of its runs failed on 2026-12-17 (`semver` and `i18next` in `plugins/platform-resume`).
6. **Ruleset, after merging the T20 PR.** Until then a PR that touches no plugin would wait forever for the check. It is
   the `hermes-protection` ruleset of the sibling repositories plus the required check, with rebase as the only merge
   method, as in the repository's settings. `5` is the admin role (the only bypass), `15368` is GitHub Actions.

   ```sh
   gh api --method POST repos/mmalyska/agent-platform/rulesets --input - <<'EOF'
   {
     "name": "hermes-protection",
     "target": "branch",
     "enforcement": "active",
     "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
     "bypass_actors": [{ "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always" }],
     "rules": [
       { "type": "deletion" },
       { "type": "non_fast_forward" },
       { "type": "pull_request", "parameters": {
         "required_approving_review_count": 1,
         "require_code_owner_review": true,
         "require_last_push_approval": true,
         "dismiss_stale_reviews_on_push": true,
         "required_review_thread_resolution": false,
         "allowed_merge_methods": ["rebase"] } },
       { "type": "required_status_checks", "parameters": {
         "strict_required_status_checks_policy": false,
         "required_status_checks": [
           { "context": "Typecheck and test (platform-resume)", "integration_id": 15368 }] } }
     ]
   }
   EOF
   ```

   A new plugin in the `plugin-check` matrix needs its own entry in `required_status_checks`.

File checks (2026-12-18): `renovate-config-validator --strict --no-global` (Renovate 45.41.4) PASS; the workflows and
the ruleset JSON parse PASS; `gitleaks dir` PASS; creating the ruleset and a Renovate run NOT RUN (owner's settings).

Checks afterwards (read-only): `gh api repos/mmalyska/agent-platform/rules/branches/main` lists the four rules;
`gh run list --workflow scheduled-renovate.yaml` shows a green run and the Renovate Dashboard issue exists.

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
