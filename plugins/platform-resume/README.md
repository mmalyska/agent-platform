# platform-resume

A server-only [Paseo](https://paseo.sh) plugin that continues Claude Code and Codex agents after a subscription usage
limit stopped them. The behaviour is specified in
[docs/plans/resume-plugin/spec.md](../../docs/plans/resume-plugin/spec.md).

## What it does

1. When a turn ends on a usage limit, the plugin records a job and pushes "usage limit" to ntfy. It reads the reset
   time from the limit notice when the notice states one.
2. When the job is due (the stated reset plus 2 minutes, or a backoff step from 15 minutes up to 2 hours), it asks
   Paseo for the provider's usage (`listUsage`). It waits while any window is used up, and never resumes without a
   positive answer.
3. Before acting it checks the gates. A job is cancelled, with a push, when:
   - you wrote to the agent since the stop;
   - a permission prompt is pending;
   - the agent is gone or archived;
   - the provider or model changed;
   - the agent runs on an API-billed route;
   - the agent's class or its switch is off;
   - a cap is reached.
4. If the stop is less than 55 minutes old, the same session continues: one follow-up message, still inside the
   prompt-cache hour.
5. Otherwise it starts a **fresh agent** in the same workspace, with the same provider, model, mode, thinking option and
   provider options. The fresh agent's first prompt names the repository and branch, the old agent's last request and
   the git state, and tells it to read the repository's `AGENTS.md` and the branch's state file. The prompt contains no
   transcript.
6. When the fresh agent's first turn starts, the old agent is archived: Paseo hides it, and the CLI's transcript stays
   on disk.

By default it covers only top-level interactive agents:

| Class | Default | Why |
|---|---|---|
| Schedule runs | Off; reported with a push | Paseo archives their worktree when the run ends; the next run retries |
| Background helpers | Off | Their parent resumes them |
| Subagents | Off | Their parent resumes them |

Set `"platform-resume.enabled": true` or `false` in an agent's Paseo metadata to override the class switch for that
agent.

It only acts on agents whose work lives in git: continuity comes from the state file each agent keeps current on its
branch, as the repository's `AGENTS.md` says.

## Install

The plugin needs Paseo 0.21.5 or later and plugins turned on (`pluginsEnabled: true` in `~/.paseo/config.json`).

```sh
paseo plugin install /path/to/agent-platform/plugins/platform-resume
paseo plugin ls                       # platform-resume: running
paseo plugin logs platform-resume
```

Paseo compiles the plugin in place. Its run-time imports are only `@getpaseo/plugin`, `zod` and Node's own modules,
so it needs no `npm install` on the daemon host.

In production the plugin sits at a root-owned path in the image, and the daemon config marks it required
(`paseo plugin require platform-resume`), so a daemon without a working plugin refuses to start.

## Configuration

Without configuration the defaults apply. To change them, point `PLATFORM_RESUME_CONFIG` at a JSON file with the keys
to override. [config/example.json](config/example.json) lists every key with its default. A missing or invalid file
stops the plugin, with the reason in `paseo plugin logs platform-resume`.

| Key | Default | Meaning |
|---|---|---|
| `coverage.interactive` / `scheduled` / `background` / `subagents` | `true` / `false` / `false` / `false` | Which agents are resumed |
| `providers` | `["claude", "codex"]` | Providers the plugin acts on |
| `cacheWindowMinutes` | `55` | A younger stop continues the session; an older one starts a fresh agent |
| `graceMinutes` | `2` | Wait after a stated reset time |
| `backoff.initialMinutes` / `maxMinutes` | `15` / `120` | Retry interval without a known reset, doubling |
| `caps.perStop` / `perAgentPerDay` | `3` / `4` | Resumes per stop chain (a fresh agent inherits the chain) and per agent per day |
| `usageFailuresBeforePush` | `3` | Failed usage checks in a row before one push |
| `prompts.continue` / `prompts.fresh` | see the example | The fresh prompt's placeholders: `{repository}`, `{branch}`, `{lastRequest}`, `{gitStatus}`, `{recentCommits}`, `{oldAgentId}`, `{oldAgentTitle}` |
| `ntfy.url` | `NTFY_URL` | Topic URL; the token is read only from `NTFY_TOKEN` |

## State and logs

- State: `$PASEO_HOME/plugin-data/platform-resume/state.json` (default `~/.paseo`), mode `0600`.
- A job is saved as `sending` before anything is sent. If the daemon stops at that moment, the job is reported as
  "resume uncertain" at the next start and never sent again.
- `paseo plugin logs platform-resume` shows one line per decision, with the agent ID: start-up counts, stop recorded
  (reset, next check, attempt), usage not renewed or unknown, cancelled with reason, continued, fresh agent started or
  failed, old agent archived. Never prompts, tokens or file contents.

## Turn it off

```sh
paseo plugin unrequire platform-resume     # if it was required
paseo plugin disable platform-resume       # jobs stay on disk and are ignored
paseo plugin remove platform-resume
```

If a required plugin keeps the daemon from starting, run `paseo plugin unrequire platform-resume --offline`, or
remove `"required": true` from its entry in `~/.paseo/config.json`.

## Limits

- **Usage data is undocumented upstream.** Paseo's built-in usage sources read undocumented provider endpoints. If
  those change, usage checks fail, nothing resumes, and after three failures you get one push.
- **One login per provider per daemon.** `listUsage` is not scoped to an agent. With two logins for one provider, the
  plugin cannot tell them apart and does not resume.
- **No client right after a restart.** A plugin gets a Paseo client only inside hook calls. After a daemon restart,
  due jobs wait for the first agent activity, which Paseo's resume after restart provides at once.
- **Development:** `npm ci`, then `npm run check` (typecheck and tests). CI runs the same on every PR that touches
  `plugins/`.
