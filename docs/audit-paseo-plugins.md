# Audit: Paseo plugins Continuity Plus and Usage Auto Resume

Written 2026-12-16 (session 5), as item 2 of "Research and tests to do" in [validation-paseo.md](validation-paseo.md),
under the decision that Paseo plugins are audited third-party code pinned to a commit, or our own
([research-paseo-security.md](research-paseo-security.md)). Both plugins run as the daemon's owner: their server code
has a full owner session on the Paseo API and the daemon user's file access.

The source was read, not run. Two read-only subagents read each plugin in full against one checklist, and the main
claims were checked again in the code: agent-creating and prompt-sending calls, network hosts, credential reads,
defaults, redaction. Evidence levels: **read** (seen in code, `path:line` at the audited commit), **inferred**.

| Plugin | Audited commit | Registry pin | Size (non-test) | Author, age |
|---|---|---|---|---|
| Continuity Plus (`hibyezero/paseo-continuity-plus`, MIT) | `4bb9d8e` (v0.3.2, 2026-12-14) | `9af6370` (one commit older: lacks the v0.3.2 fix that keeps summary and background agents out of the failover loop) | about 4,000 lines | one author, 4 commits since 2026-12-07 |
| Usage Auto Resume (`babo-jeonguk/paseo-usage-auto-resume`, MIT) | `4314d20` (v1.4.5, 2026-12-13) | `4314d20`, reviewed 2026-12-12 | about 4,500 lines | one author, since 2026-10-12, active with tests and e2e |

## Verdict

**Neither plugin is malicious, and both are small in what they do.** Neither has runtime dependencies, install
scripts or build steps, so the supply chain is only their own code. Both registry reviews passed (score 4).

- **Usage Auto Resume** does one thing with its owner power: after a usage-limit stop it sends one "continue" prompt
  to the stopped agent once the limit resets (`server/resumer.ts:661`, the only call that changes anything). It
  reads the CLIs' OAuth tokens to check usage and sends them only to the vendor that issued them, but to undocumented
  usage endpoints that research Q1 advised avoiding. **It fits
  principle 10, with one conflict:** the prompt goes into the old conversation hours after the cache expired, against
  the decision "resume within the cache hour, otherwise restart from files".
- **Continuity Plus** starts new agents by itself (automatic failover to the next provider, and a summary agent), and
  writes transcript excerpts into every workspace. Its "new chat on the same model" handoff is the decision about
  restarting from files, done by a tool. **Usable only with its automatic parts turned off.**

Recommendation: try Usage Auto Resume pinned, with the settings below. Try Continuity Plus only for its manual handoff,
pinned at `4bb9d8e` from git (not the older registry pin), with failover and checkpoints off. Long term, **one plugin of
our own** that does what the platform needs: at a limit reset, a session past the cache hour starts a fresh agent from
a handoff file instead of continuing the old one. Both plugins are good sources to fork from: Usage Auto Resume for limit
detection and reset times, Continuity Plus for the handoff.

## Usage Auto Resume

**What it does (read).**

- Hooks `agent.turn.before`/`after` look for a usage-limit or overload stop and record a job. A 30 s timer delivers due
  jobs (`index.server.ts:10,58-77,118`).
- Delivery waits for the reset plus 2 minutes, checks the usage again through the vendor's API, and sends a fixed
  prompt ("Continue the unfinished work from where it stopped…", `shared/prompt.ts`), plus an optional custom prompt or
  per-job note.
- The job is claimed before sending, so a crash cannot send twice.

**Gates (read).** A job is cancelled when any of these happens:

- the user wrote after the stop;
- a permission prompt is pending;
- the provider, model or account changed;
- the route is API-billed.

Also: subagents and archived agents are skipped, background agents only with `resumeBackground` (off by default), and
there are at most 24 automatic continues per agent (`shared/schedule.ts:12`). Closed agents are reopened. It never
answers prompts, changes modes, creates agents or writes Paseo config.

**Opt-out, not opt-in (read).** Every Claude, Codex, Antigravity and OpenCode provider resumes unless listed in
`disabledProviders` (default empty, `shared/settings.ts:9`).

**Credentials (read)** — the most sensitive part:

- Claude: it reads `claudeAiOauth.accessToken` from `<CLAUDE_CONFIG_DIR|~/.claude>/.credentials.json` (on macOS, from
  the keychain), or `CLAUDE_CODE_OAUTH_TOKEN` from the agent's environment. It sends the token only to
  `api.anthropic.com/api/oauth/profile` and `/api/oauth/usage` (`server/subscription.ts:211-240`), checks that the
  account matches `claude auth status`, never refreshes or writes the token.
- Codex: it reads `~/.codex/auth.json` and sends the access token only to `chatgpt.com/backend-api/wham/usage`.
- OpenCode: it reads its key and sends it to `opencode.ai`.
- All requests: HTTPS, `redirect: "error"`, 15 s timeout.
- Tokens are not stored (only SHA-256 fingerprints), not logged, and not returned by any RPC. The `providers` RPC
  returns the account email.

**Other (read).**

- It runs `claude auth status --json` and `codex app-server --stdio` with the daemon's full environment, and no shell.
- It writes `~/.paseo/plugin-data/usage-auto-resume/jobs.json` and `history.json` with the default umask. Notes stay
  in plain text until sent.
- Logs hold IDs and decisions, not prompts or tokens.

**Fit and risks (inferred).**

- The conflict with the cache-hour decision (above). The resumed turn re-reads the whole transcript from the new
  window.
- 24 continues is a high cap for a weekly limit.
- `activeTurnBehavior: "steer"` injects into a turn that started in between.
- **Unofficial endpoints.** `api.anthropic.com/api/oauth/usage` and `chatgpt.com/backend-api/wham/usage` are not
  documented APIs. Research Q1 advised avoiding the OAuth usage endpoint ([research.md](research.md)) in favour of
  the `rate_limits` the CLIs report inside a session. For Claude and Codex, every delivery needs a fresh, successful
  check there ("a timestamp alone never authorizes a continue", `docs/behavior.md:21`). If an endpoint changes, the
  plugin fails safe: jobs wait for verification and nothing resumes. An egress policy would have to allow both
  hosts.

**Settings for a trial.**

- Pin `4314d20` and do not take updates without a diff review.
- List providers we do not want resumed in `disabledProviders`.
- Keep `resumeBackground` off and the overload retry (Labs) off.
- Keep the default prompt, or one that tells the agent to read its state file first.
- Do not put `CLAUDE_CODE_OAUTH_TOKEN` in provider environments.

## Continuity Plus

**What it does (read).**

- Hook `agent.turn.after` on every agent turn (`index.server.ts:55`).
- RPCs for session health, failover status and `failover-now`.
- The client polls every 60 s, adds a timeline card, a panel, settings, `/continuity-plus` and a `/compact` button.
- No network, no child processes, no credential reads, no environment reads besides a debug flag (checked by grep).

**Agents it creates (read).**

- **Automatic failover** (`server/failover.ts:264`):
  - When enabled (default true) and the chain has two or more entries, a turn whose error, notification or short
    final reply (≤ 400 characters) matches quota or rate-limit patterns starts a successor agent. The successor gets
    the next provider in the chain, with a redacted handoff as its prompt.
  - The default chain is Codex `auto`, then Claude `default`. In Paseo, Codex `auto` is "Default Permissions", with
    prompts. So the successor runs in a different mode than our prompts-off agents, but nothing escalates.
  - Breaker: 3 switches per chain, 5 per 10 minutes per host. Its state is in memory only (inferred: lost on restart).
  - Text an agent merely quotes can trigger it (inferred). The transcript then moves to the other vendor.
- **Manual failover** (`failover-now`):
  - It accepts any `targetProvider` from the caller, even one outside the chain.
  - The same-provider handoff inherits the current agent's mode, model and thinking. That is our main use.
- **Summary agent** (`server/summarize.ts:276`):
  - Off by default.
  - When on, it sends up to 120,000 characters of transcript to a hidden agent in the source workspace, in the
    provider's default mode.
  - "No tools" is only a prompt.

**Files (read).**

- It writes only under `<agent cwd>/.paseo/continuity-plus/`: checkpoints, `LATEST.md` and handoffs, with its own
  `.gitignore` of `*`.
- Path checks: the path is resolved with `realpath`, each segment is checked with `lstat` and links are refused, and
  writes go to a temp file that is then renamed.
- Default umask.
- **Checkpoints are on by default:** after turn 2 every workspace gets transcript excerpts (first task, latest request
  and reply, recent actions, touched files).

**Redaction (read, `server/serialize.ts:1095`).**

- Covers: `sk-` keys, GitHub tokens (`gh*_`, `github_pat_`), AWS, Google, Slack, and `Bearer` tokens.
- Misses: private keys (`-----BEGIN … PRIVATE KEY-----`), `.env` lines and `password=`, bare JWTs, credentials in
  URLs, `glpat-`, npm tokens and others.
- Failover evidence (up to 300 characters) is logged and shown unredacted.

**Settings for a trial.**

- Install from git at `4bb9d8e`.
- Keep a chain of one entry, or `enabled: false`, so there is no automatic failover.
- `autoCheckpoint: false`, the summary off, `triggers.overloaded` and `triggers.rateLimit` off, `includeSubagents`
  off.
- Use only the manual same-model handoff. Its file then goes to the decision's state files, by our skill or by hand.
- Never put OpenRouter in a chain (decision of 2026-12-16).

## Our own plugins

Paseo installs plugins from four kinds of private source, with no registry or publishing (read in
`public-docs/plugins/reference.md`, "Plugin sources", and `docs/plugins.md`):

| Source | How | Fit |
|---|---|---|
| Directory on the daemon host | `paseo plugin install /opt/paseo-plugins/<name>`; compiled and run **in place** | **Best**: built into the image at a root-owned path that agents (the daemon user) cannot edit; updated by an image PR. Matches "installed from git or the image" and "version pinned in the image" |
| Private Git repository | `git:mmalyska/<repo> --ref <commit>`, with the daemon's git credentials | Works if the pod's token can read the repository. `paseo plugin update` moves it to the default branch after a preview and approval |
| Private npm package | `npm:@scope/name@<version>`, with the daemon's npm config | Possible; publishing is upkeep with no gain here |
| Self-hosted registry | `PASEO_PLUGIN_REGISTRY` and `pluginRegistries` tokens | Too much for one person |

- Plugins run only with `pluginsEnabled: true`.
- `required: true` makes the daemon refuse to start without the plugin. That fits a plugin the platform relies on.
- Our plugins hold the same owner power, so they get the same PR review as any code in the pod.
- Paseo scaffolds a project with `paseo plugin init <dir>` (add `--server-only` for no UI).

**Inferred:** the plugin we need first is server-only:

- On a limit stop, record a job with the reset time (as Usage Auto Resume does).
- At reset, if the last turn is within the cache hour, continue. Otherwise ask the agent's repository for its state
  file and start a fresh agent with the same provider, model and mode from it (as the Continuity Plus handoff does,
  but from the repository's state file rather than a transcript excerpt).

It could live in agent-platform (`plugins/<name>`) and be copied into the image.

## Proposed next steps (need the owner)

1. **Trial Usage Auto Resume** in the trial pod, pinned, with the settings above, **if the owner accepts its use of
   the undocumented usage endpoints with the CLIs' tokens** (research Q1 advised avoiding them). Steps inside the pod
   are the owner's. It shows the reset detection and the resume on our real limits. Our own plugin could instead
   rely on the reset time in the limit message and the documented `rate_limits` of the next session.
2. **Skip Continuity Plus for now**, or try only its manual handoff with automatic parts off.
3. **Start our own resume plugin** as a spec once the trial shows how limit stops look in practice.

## Not checked

- Usage Auto Resume's Windows launch code (`cli-launch.ts`), which does not matter here.
- How Paseo resolves the `zod` import of plugins with no runtime dependencies (the registry review passed it).
- Behaviour against a live limit; nothing was run.
