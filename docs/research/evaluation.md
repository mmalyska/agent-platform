# Evaluation: Paseo with Hub, Sillage, OpenHands Agent Canvas

Open question 4 in [idea.md](../idea.md). Two passes, agreed with the owner on 2026-12-15:

1. **Paper pass** (this section, 2026-12-15): docs, READMEs, charts and release notes, against the criteria below.
2. **Local test runs** on dev-workspace, with relays and hosted services off (see "Local test runs").

Nothing is deployed to the cluster in either pass. The cluster trial that followed (home-ops PR #6746) is under
"Cluster trial (2026-12-16)".

Evidence levels: **read** (project docs or code), **reported** (fetch agent's summary of part of a page), **inferred**,
**not found** (not in the pages read; may still exist). Pages were read on 2026-12-15 by fetch agents; the lists of
pages are at the end.

## Criteria

From the goal, the principles and the research ([q1-q2-q4-usage-codex-platforms.md](q1-q2-q4-usage-codex-platforms.md),
[q6-q7-sandbox-approvals.md](q6-q7-sandbox-approvals.md)):

| # | Criterion | Principle or decision |
|---|---|---|
| C1 | Runs the unmodified `claude` and `codex` CLIs with the owner's own login; never relays credentials | 1, 10 |
| C2 | Laptop and phone; sessions survive client disconnect and server restart | Goal, scenario "Glance" |
| C3 | Long-running work in git worktrees; handoff through files | 2, 7 |
| C4 | Scheduled runs | Goal |
| C5 | Reactive runs from GitHub, filtered by author, with authenticated webhooks | 8 |
| C6 | Dispatch a task that ends as a PR | Goal |
| C7 | One view of all sessions and jobs: running, blocked, waiting | Goal |
| C8 | Questions and approvals reach the phone; agents can run with prompts off | 3, 4 |
| C9 | Runs in Kubernetes: image, persistence, per-agent pods or not, `RuntimeClass`, priority, quotas | 3, 9 |
| C10 | Aware of usage limits: pause and resume | 10 |
| C11 | Security: client auth, relay and hosted services off, telemetry, multi-user | 3, 12 |
| C12 | Health and upkeep: licence, activity, maintainers, dependencies | 11 |

## Paper pass

### Summary

| | Paseo (+ Hub) | Sillage | OpenHands Agent Canvas |
|---|---|---|---|
| C1 real CLIs | Yes: Claude through the Agent SDK and the `claude` binary, Codex through `codex app-server`; logins stay with the CLIs | Yes: same pattern (Agent SDK with the real binary, `codex app-server`); logins stay in each CLI's folder | Yes, through ACP adapters fetched with unpinned `npx -y`; container backends need the OAuth token or `auth.json` pasted into Canvas' secret store |
| C2 phone, survival | Apps (iOS, Android), web, desktop, CLI; agents owned by the daemon; restart recovery opt-in (`agents.resumeOnStartup`), best effort | PWA; server journal is the source of truth; restart clears interrupted turns, Claude sessions resumable; no automatic continuation | Web (Tailscale suggested); state on the backend; in-flight turn after restart not documented |
| C3 worktrees, handoff | Worktrees with setup and teardown; agents start and message other agents, across providers | Worktrees tracked per conversation; handoff to another CLI with a budgeted slice of the thread | Worktrees; child conversations; experimental Projects with shared files and memory |
| C4 schedules | Daemon cron schedules (new agent per run, archived on finish); Hub schedules | Interval, window, cron, date; a check script decides whether to wake | Automation service (cron) |
| C5 GitHub triggers | Hub: GitHub events with a required `from_users` allowlist; needs a GitHub App and public HTTPS | Webhooks with GitHub templates and a sandboxed JS filter; signature check not found | Custom event sources with HMAC signatures and JMESPath filters; native GitHub triggers are Enterprise-only; public URL needed |
| C6 task to PR | Hub label trigger, branch-off worktree, agent opens the PR with `gh` | Task API; agent opens the PR with `gh`; board shows PR and check state | Issue-to-PR template (polls, draft PRs) |
| C7 one view | `paseo ls -g`, Command Center across hosts; states include waiting on permission | Activity wall: needs input, running, unread | Board: needs you, working, idle, resolved; one backend at a time |
| C8 phone approvals, prompts off | Permission prompts in clients and CLI (`paseo permit`); push through Expo; per-agent `bypass` mode | Allow, deny or reply from the phone; Web Push; full-access modes, never the default | ACP permission requests are auto-granted; no push found |
| C9 Kubernetes | Docker image (port 6767, volume `/home/paseo`), CLIs added in a child image; no chart; agents are subprocesses in the daemon's container | Helm chart (one replica, PVCs, non-root, drops capabilities); agents are child processes of the server; no `runtimeClassName` | Experimental Helm chart (StatefulSet, one PVC); all agents in one pod; per-run sandboxes are Enterprise-only |
| C10 usage limits | `paseo usage` shows quotas; no pause or resume | Pauses on a usage limit, optional auto-resume after reset; quota gauges | Cost meter only; no subscription limits |
| C11 security | Relay off on new installs; password (bcrypt); "no telemetry"; owner, operator and viewer roles | Local accounts (Argon2id), no OIDC or 2FA; "no telemetry" but regular outbound calls (update check, prices, remote status) with no off switch found; one system user for all agents | Unauthenticated, single-tenant by design; PostHog in dependencies, no documented opt-out; session keys in browser storage (known issue) |
| C12 health | Apache-2.0; 28.1k stars; one maintainer plus many contributors; releases almost daily (v0.21.5 on 2026-12-15); Node 22, SQLite; Hub needs PGlite or Postgres | MIT; 81 stars; one maintainer; pre-1.0, 10 releases in 9 days (v0.61.0 on 2026-12-12); Node 22, SQLite | MIT; 95.6k stars (repo), automation service in beta; about 10 releases in 18 days; Node 24, uv, Python automation service |

### Findings that matter for the design

- **None of the three runs one pod per agent.** All run agents as child processes of one server, so every agent in that
  server shares one sandbox, one set of logins and one GitHub token. With principle 3 ("the pod is the sandbox"), the
  workable pattern is **one server per pod per trust level** (for example interactive, background, reactive), each
  with its own identity, egress policy, priority and quota. Paseo is built for several hosts in one view (`paseo host
  add`, Command Center); Sillage and Canvas show one server at a time (inferred for Sillage). This favours Paseo.
- **Phone notifications go through a third party in both Paseo and Sillage.** Paseo pushes through Expo's push
  service; Sillage through the browsers' Web Push services. Both are normal for mobile push, but the content of a
  notification leaves the cluster. The local test should check what a push carries.
- **Usage limits:** only Sillage pauses and resumes on a limit. Paseo shows quotas. The quota-aware runner from
  [q1-q2-q4-usage-codex-platforms.md](q1-q2-q4-usage-codex-platforms.md) is still needed in front of either for background work.
- **Author filtering (principle 8):** Paseo Hub requires an allowlist for every GitHub trigger, which matches the
  principle directly. Sillage and Canvas can filter in code (JS, JMESPath), which works but is easier to get wrong.
  Every option needs a public HTTPS endpoint for GitHub webhooks (the cluster already exposes services through
  Cloudflare; a home-ops decision).
- **Agent Canvas fits least:** no authentication by design, auto-granted permissions are fine under principle 3 but
  the credentials must be pasted into its own store for container backends, the ACP adapters are fetched unpinned at
  run time, analytics have no documented off switch, and native GitHub triggers are paid. Its strength (schedules,
  signed webhooks, a chart) is matched by the other two.
- **Project risk:** Paseo is mature but run by one person; Sillage is very young, run by one person and changes daily.
  Both are open source and could be forked, but upkeep (principle 11) favours fewer moving parts and a larger user
  base.

### Recommendation for the local runs (inferred)

- Test **Paseo** first (daemon and web UI, relay off; Hub only if the daemon passes), then **Sillage**.
- Leave **Agent Canvas** out of the local runs unless the owner wants it: it fails C11 by design, and nothing it offers
  is missing from the other two.
- Checks for each local run:
  1. Install and run as the unprivileged user, relay and hosted services off; record every outbound connection.
  2. A Claude and a Codex session in a git worktree of a scratch repository: start, disconnect the client, reconnect.
  3. Restart the server mid-turn: what survives, what resumes, what is lost.
  4. Run an agent with prompts off; confirm a question still reaches the client.
  5. A schedule that runs once.
  6. Usage display against the CLIs' own reports.
  7. Resource use (memory, CPU) of the server and per agent.

## Local test runs

Run on dev-workspace on 2026-12-15 by the agent, with the owner's agreement. Setup for both:

- Installed under the session's scratch directory, not in `$HOME`; Agent Canvas left out as recommended above.
- Each server ran in a cleaned environment (`env -i` with only `HOME`, `USER`, `PATH`, `LANG`, `TERM` and its own
  settings), so no workspace token (`GITHUB_TOKEN`, Argo CD, Bitwarden) and no SSH agent reached it or its agents.
  The agents used the owner's normal Claude and Codex logins and the owner's `~/.claude` and `~/.codex` configuration.
- Bound to `127.0.0.1` only. Paseo relay off; no pairing, no Hub. Sillage with no remote access.
- A throwaway git repository with one commit, not connected to GitHub.
- `~/.claude` and `~/.codex` were listed before and after. Neither tool installed skills, hooks or settings there; the
  only new files were the usual session and project files that any Claude or Codex run creates.
- Not measured: outbound connections. The workspace has no `ss`, `tcpdump` or similar, so "no telemetry" was not
  verified on the wire; the logs were read instead.

### Paseo 0.21.5 (daemon and web UI, npm package `@getpaseo/cli`)

| Check | Result |
|---|---|
| Install and run unprivileged | Works. Three native modules have install scripts; prebuilt binaries for linux-x64 were present, so no compiler was needed. Node 26 worked (needs 22.16 or newer) |
| Relay off | `daemon.relay.enabled: false` held; status shows relay disabled. The config still names `relay.paseo.sh` and allows `https://app.paseo.sh` as a CORS origin by default |
| Unannounced download | **On every start the daemon downloaded a 461 MB speech-to-text model** (parakeet, from the sherpa-onnx GitHub releases) for dictation, and failed to unpack it here (no `lbzip2`), retrying at each restart. The code has `PASEO_DICTATION_ENABLED` and voice settings; turning it off was not tested. Must be off in a pod |
| Claude agent in a worktree | Works: `paseo run --provider claude --mode bypassPermissions` in a `branch-off` worktree. The agent followed the owner's global instructions; its commit failed because commit signing needs the SSH agent, which the cleaned environment removed (expected) |
| Codex agent in a worktree | Works: `--mode full-access` |
| Client disconnect | Agents belong to the daemon; the CLI client connects and leaves without effect |
| Restart mid-turn | Default: the running agent is closed and the turn is lost. `paseo send` to the closed agent reopens the same conversation and continues (tested with Codex). With `agents.resumeOnStartup` on, a Claude agent was still closed after restart; the test was muddied because Claude had moved its `sleep` to the background and ended the turn, so automatic resume is **not confirmed** |
| Permission prompt | In `default` mode a Bash call waited as a pending permission, listed by `paseo permit ls` and denied by `paseo permit deny`; prompts are visible to any client |
| Schedule | `paseo schedule create --every 1h --max-runs 1 --run-now` ran one Codex agent, then marked the schedule completed |
| Usage | `paseo usage` showed Claude session and weekly use and Codex five-hour and weekly use, matching the CLIs' own reports in [q1-q2-q4-usage-codex-platforms.md](q1-q2-q4-usage-codex-platforms.md) |
| Web UI | Recorded as served at `http://127.0.0.1:6767/` (HTTP 200). **Corrected 2026-12-16:** the web UI is off by default (`PASEO_WEB_UI_ENABLED` / `features.webUi.enabled`, read in the 0.21.5 source); `/` answers 404 without it, so this check most likely hit another path. See "Cluster trial" |
| Memory | Supervisor about 70 MB, daemon about 320 MB, each Claude agent process about 240 MB |

### Sillage 0.61.0 (release tarball, server mode)

| Check | Result |
|---|---|
| Install and run unprivileged | Works from the release tarball with the system Node 26 (better-sqlite3 and node-pty loaded). Needs `NODE_ENV=production`, otherwise it exits on a missing log formatter (not documented) |
| Hosted services | None used; the log showed no external calls during the test (update checks and price fetches were not seen, and were not looked for on the wire) |
| Accounts and keys | First account through `/api/auth/setup`. API keys are created in the UI (or its `/api/tokens` route); **each key fixes one agent, model, effort and permission mode**, and a request cannot override them (`config_field_locked`). Unattended runs need the `tasks:autonomous` scope. Good for least privilege, awkward for automation that picks the agent per task |
| Claude task | Works through `POST /api/v1/projects/:id/tasks` with permissions bypassed; the agent made its own worktree under `.worktrees/` (the owner's global rule) |
| Codex task | Works with `sandbox: danger-full-access`, `askForApproval: never` on the key; Sillage put it in its own worktree under its data directory |
| Usage | Task events carry the CLIs' rate-limit data (`rateLimit` with type, status, utilization) |
| Restart mid-turn | The running Codex task ended as `interrupted` with a `daemon_restarted` error marked recoverable. A new message to the task continued the same conversation and finished the work |
| Schedules | 60 tools in the API, including `schedule_task`, `list_schedules`, `run_schedule`; not run |
| Memory | Server about 160 to 230 MB, plus the agent processes |

### Paseo phone access (official relay, this test only)

Run on 2026-12-15 with the owner's phone. The owner agreed to use Paseo's official relay (`relay.paseo.sh`) for this test
only; the relay was switched off and the pairing material deleted afterwards.

| Check | Result |
|---|---|
| Setup | `paseo daemon start` ignores environment variables, so `PASEO_PASSWORD` and `PASEO_DICTATION_ENABLED=false` had no effect until the daemon ran as `paseo daemon run` (foreground, environment overrides). With that, password authentication was on and the dictation model was not downloaded. `paseo daemon set-password` needs a terminal |
| Pairing | `paseo daemon pair` prints a QR code and an `https://app.paseo.sh/#offer=…` link; the phone scanned it and connected through the relay in "protected" (end-to-end encrypted) mode. A few connections were first rejected with code 4401 (authentication) |
| Approval on the phone | A pending Bash permission appeared in the app with the command and Claude's warning text, and approving it there ran the command. Once the phone showed an earlier command than the pending one (the agent had moved on to the next step) |
| Push notifications | None until notifications were re-enabled in the app; the daemon had no registered device before that. Afterwards, with the phone locked, a permission request produced a push that showed **the agent name and the command** on the lock screen; tapping it opened the request, and approving worked. Two "finished" pushes were logged as sent but did not arrive; no "finished" push was sent while the app had the agent open |
| Push content | Pushes go through Expo's service (`exp.host/--/api/v2/push/send`), so the agent name and the command text leave the cluster through a third party, in addition to Apple's or Google's push service |
| Start an agent from the phone | Worked: a Claude agent started in the app ran in the scratch repository and its result was visible from the CLI |
| Lock and reopen | Not finished: see below |

**The test ended with an OOM kill of dev-workspace** (2026-12-15 21:01:52 UTC, exit 137, limit 3 GiB). The Paseo
supervisor and daemon (about 390 MB), four idle Claude agents that Paseo kept alive (about 240 MB each), a Codex agent,
the agent's own Claude session and the VS Code server together passed the limit; the container restarted and the
owner's session ended. Paseo keeps idle agent processes for an hour by default ("releases resumable idle agent
processes after one hour", configuration docs), so memory grows with every agent started, not with every agent
running. For the platform:

- Each server pod needs a memory limit sized for its agents, and the server must cap or release idle agent processes;
  interactive sessions must not share a pod with background agents (principle 9).
- This was the original dev-workspace problem ("sessions get cut off") reproduced by test load: a runaway in
  one container ends everything in it.
- Test servers will not run in dev-workspace again; further trials need their own pod.

### What the runs changed in the assessment

- Both run the real CLIs with the owner's logins and configuration, inside a cleaned environment, without touching the
  owner's settings. Both lose an in-flight turn on restart and both continue the conversation on the next message, so
  neither keeps a turn alive across a pod restart. That fits principle 2 (memory in files) but means the platform's
  runner must re-send "continue" after a restart, or the turn is lost.
- Paseo needs hardening before a pod: dictation download off, CORS and app URL reviewed, relay left off.
- Sillage's per-key lock of agent and permissions is a useful guardrail, and its rate-limit data per task helps
  quota-aware queuing.
- Not yet tested: Paseo Hub, webhooks, several daemons in one view. Running inside a pod and reconnection after the
  phone is locked were tested in the cluster trial below.
- Phone access works well for approvals, but without the official relay it needs a reachable address (Tailscale, a
  LAN port, or a self-hosted relay), and push content goes through Expo.

## Cluster trial (2026-12-16)

Paseo 0.21.5 in its own pod, run with the owner present. The pod and ntfy came from home-ops PR #6746 (plan
`agent-platform-trial`): a workspace pod from `agent-workspaces` with a 6 GiB memory limit, Paseo's port behind an
`envoy-internal` route (LAN only), and a self-hosted ntfy on a public route with authentication (`deny-all` default,
the agent may only publish to topic `agents`, the owner may only read it). Pushes come from hooks of both CLIs, not
from Paseo: the script and hook configuration are in [scripts/](../../scripts/).

### Setup

| Check | Result |
|---|---|
| Install | `npm install -g` fails: Node lives under the image's `/opt/mise`, which is read-only. `npm config set prefix ~/.local` puts it on the home volume, where it survives restarts |
| tmux | Not in the image; the daemon runs with `nohup setsid paseo daemon run` ([scripts/paseo-start](../../scripts/paseo-start)) and must be started again after every pod restart |
| Host check | Behind the gateway every request got "403 Host not allowed" until `PASEO_HOSTNAMES` named the route's host name; IP addresses and `localhost` are allowed by default |
| Web UI | Off by default; `/` answered 404 while `/api/health` answered 200. `PASEO_WEB_UI_ENABLED=true` serves it. The phone app does not need it |
| Relay and dictation | Off (`PASEO_RELAY_ENABLED=false`, `PASEO_DICTATION_ENABLED=false`); no model download |
| Route | Gateway, Service and NetworkPolicy worked once Argo CD rendered with the `cluster-secrets` plugin (the first sync after adding the plugin applied a stale render; see home-ops) |

### Phone (task 4.2)

| Check | Result |
|---|---|
| Connect | The Android app connected to the LAN route with the daemon password; no authentication errors were seen |
| Start agents | Claude and Codex agents started from the phone and were listed by `paseo ls` in the pod |
| Default modes | **The app starts agents in automatic modes**: Claude in `auto` (Claude's classifier approves), Codex in `auto-review` (a reviewer model approves). Prompts reach the phone only when "Always Ask" (Claude `default`) or "Default Permissions" (Codex `auto`) is picked |
| Worktrees | Without the worktree option, agents share the checkout: two agents given the same task in `~/src/scratch` produced one commit on a branch one of them created, and left the checkout on that branch. With it, each agent gets its own folder under `~/.paseo/worktrees/` |
| Approve and deny | Prompts of both CLIs appeared on the phone; approving and denying both worked |
| Lock | After a lock of 2 to 3 minutes and after a lock of about 10 minutes, the app reconnected by itself and still showed the pending prompt, which could then be answered |
| Model | The app's model choice changed between runs (Opus, then Sonnet for Claude); check it when starting an agent |

### Pushes through ntfy (task 4.3)

| Check | Result |
|---|---|
| Path | Hook script in the pod, token from a Bitwarden-backed secret, ntfy topic `agents`; arrives on the owner's Android app over Wi-Fi and over mobile data. The self-hosted app holds its own connection to the server, so push text does not pass through Google's or Expo's push services |
| Claude Code | `Notification` (`permission_prompt`) and `Stop` hooks fire for agents started by Paseo (Paseo runs Claude through the Agent SDK; the permission notification still fires) |
| Codex | `PermissionRequest` and `Stop` hooks fire for agents started by Paseo. Two setup traps: a hook command with `~` never ran (use an absolute path), and a changed hook is skipped until trusted again in `/hooks` |
| Auto-review | **Codex raises `PermissionRequest` also when a reviewer model decides**, so every escalation in Auto-review sent a push that needed no answer. The hook input does not show the reviewer (`permission_mode` is `default` in both modes), but the session transcript does: `"approvals_reviewer": "user"` or `"auto_review"`. The script reads the latest value and skips the push unless it is `user`; tested in both modes |
| Gaps | `Stop` fires only when a turn ends normally: a denied prompt, an interrupted turn or a pod restart sends no "finished" push. A permission push may be the last thing heard from a stuck agent |
| Paseo's own pushes | Left off: they go through Expo and show the command on the lock screen, and two "finished" pushes did not arrive in the earlier test. Hooks also work for sessions not started by Paseo |

### Restart (task 4.4)

The owner restarted the pod (`kubectl rollout restart`) while a Claude and a Codex agent were each in a long turn
(count to 300 with a one-second sleep, then commit).

| Check | Result |
|---|---|
| Agent list | Kept (`~/.paseo` is on the home volume); after the restart the Claude agent showed `idle`, the Codex agent `closed` |
| Daemon | Not restarted by anything; started again by hand |
| Resume | `paseo send <id> "You were interrupted by a restart. Check what is done and finish the task."` reopened both agents with their conversation. **Both continued from where they stopped**: Codex checked how far `count.txt` had got and counted on from the last number (seen in the app); the owner saw Claude continue from where it stopped as well |
| Notice | The interrupted turns sent no push; a restart is silent for the owner |
| Automatic resume | Paseo's "Resume agents after restart" (`agents.resumeOnStartup`, off by default; message `agents.resumePrompt`, default "Resume working.") was then turned on with the message above. After a daemon restart from the app, **a Claude and a Codex agent that were counting both resumed by themselves**. Read in the 0.21.5 source: at start the daemon sends the message to every agent whose saved status was `running` (saved while it works, so a hard kill counts too); idle, archived and sub-agents are left alone. This explains the unconfirmed local result: that Claude agent had moved its loop to a background task and was idle. **Also worked after a pod restart**, once the daemon was started again (`paseo-start`) |
| Memory | About 1.9 GiB of the 6 GiB limit with two to four idle agents (cgroup `memory.current`, file cache included) |

### What the trial settles

- **Paseo works as the one client for both CLIs** in a pod, over the LAN, with approvals, lock and restart covered.
  The owner decided on 2026-12-16 that it stays.
- **Pushes belong to the CLIs' hooks, not to the client**: the same script serves both CLIs and any client, and
  skipping Codex's Auto-review requests keeps "permission" pushes to the ones that need an answer.
- **A restart costs the in-flight turn, not the work**: both CLIs continue from files and the transcript when told
  to, and Paseo's "Resume agents after restart" sends that message itself (principle 2).
- **The pod needs a supervisor for the daemon**: today a restart leaves Paseo stopped until someone starts it; once it
  starts, Paseo resumes the agents. What is still missing is a push saying that a restart happened.

### Open after the trial

- ~~Whether Paseo stays the session client.~~ Decided 2026-12-16: it stays ([idea.md](../idea.md), Decisions).
- Start the daemon with the pod (image entrypoint or a small supervisor), with "Resume agents after restart" on; push
  when agents are resumed.
- Make the worktree option the default for agents started from the phone, and "Always Ask" or "Default Permissions"
  when the owner wants to be asked.
- Paseo Hub with one GitHub trigger on a scratch repository (author allowlist, principle 8).
- An image with the CLIs, Paseo and the hook script, instead of installing them by hand on the home volume.

## Pages read (2026-12-15)

- Paseo: https://paseo.sh/docs and the pages connectivity, security, configuration, docker, cli, providers,
  supported-providers (claude-code, codex), hub, hub/concepts, hub/self-hosting, hub/triggers/github, hub/security,
  schedules, worktrees; https://github.com/getpaseo/paseo (README, SECURITY.md, docs/agent-lifecycle.md,
  docs/permissions.md, docs/notifications.md, docker/base/Dockerfile, releases); https://github.com/getpaseo/paseo-relay.
- Sillage: https://github.com/MarlBurroW/sillage (README, docs/features.md, docs/install.md, docs/remote-access.md,
  docs/CODEX.md, docs/desktop.md, docs/api.md, SECURITY.md, install.sh, Dockerfile, deploy/helm/sillage values and
  deployment template, releases, issues); https://usesillage.dev/security.html.
- OpenHands Agent Canvas: https://github.com/OpenHands/OpenHands (README, helm/agent-canvas, docs/SELF_HOSTING.md,
  releases); https://docs.openhands.dev (agent-canvas pages: acp-agents, setup, prebuilt automations, issue-to-pr,
  github-repo-monitor, automation-events, architecture, mobile-access, projects, conversations, troubleshooting,
  customize-and-settings, docker-execution; sdk guides agent-acp and arch security);
  https://github.com/OpenHands/automation.
