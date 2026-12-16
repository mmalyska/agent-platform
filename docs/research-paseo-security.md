# Research: Paseo security

Written 2026-12-16 (session 5), as item 1 of "Research and tests to do" in [validation-paseo.md](validation-paseo.md).
It asks what an attacker, or a misled agent, can do through Paseo, and what the platform must add around it. It is a
desk study. Nothing was installed or run. The trial pod is used only as evidence of its configuration in home-ops.

Sources: Paseo `main` at commit `1d90730` (2026-12-16, after v0.21.5; the trial pod runs v0.21.5), Hub `main` at
`9e918e1`, their docs and GitHub security advisories, home-ops `cluster/apps/ai/agent-workspaces`. Evidence levels as
in the earlier documents: **read** (primary source: code, docs, advisories), **observed** (home-ops on `main`),
**inferred** (my conclusion).

## Verdict

Paseo's own security is careful and well documented. The bigger risk is the trust model, not the code: **every agent,
terminal and plugin on a daemon acts as that daemon's owner.** One Paseo pod is one trust domain. This confirms the
decision "one Paseo pod per credential set and config" (2026-12-16).

What the platform must add: a cheap check that reports drift in config and hook files (principle 6), plugins only
audited and pinned or our own, a self-hosted Hub if Hub is used, and a version pinned by the image. The trial pod already has the network side right (LAN only, TLS at the gateway, relay off,
password set).

**Alerts:** Hub has a generic inbound webhook (`webhook.received`, Bearer secret). By the owner's rule of 2026-12-16,
this keeps the decision "Discord is not used for agent events" as it is. See "Hub".

## Findings

### 1. Daemon access and API (read)

- **Network clients.** The daemon listens on `127.0.0.1:6767` by default. With a password (`auth.password`, bcrypt in
  `config.json`, or `PASEO_PASSWORD`), every HTTP request needs `Authorization: Bearer <password>` and every WebSocket
  sends it in `hello`. Only `GET /api/health`, CORS preflight and the web UI's static files skip it. **The password
  controls access but does not encrypt.** Encryption must come from the relay, a VPN or TLS at a proxy.
- **One password = owner.** The password admits the client as principal `owner` with all owner permissions
  (`session-admission-auth.ts`; wrong guesses are throttled). Narrower principals (owner, operator and viewer
  presets over `daemon.*`, `workspace.*`, `automation.manage`, `access.manage`, `tunnel.manage`, `hub.execute`) exist
  through pairing invitations. Permissions cover the whole daemon. Per-workspace grants are planned, not shipped.
- **An owner holds a shell.** Through the file API a client reads any file the daemon user can read, outside
  `$PASEO_HOME` secrets (keypair, Hub credentials, hosts). Through terminals it runs commands. Anyone with the password
  can do what the pod's agents can, with the pod's GitHub token and signing key included.
- **The local owner endpoint.** The CLI and desktop talk to a Unix socket (mode `0600`, in a `0700` directory) that
  grants owner rights **without the password**. Every process of the daemon user can reach it, agents included.
- **Host check and CORS.** The `Host` header is checked against an allowlist (`localhost`, IP literals, plus
  `PASEO_HOSTNAMES`) against DNS rebinding. `https://app.paseo.sh` is an allowed CORS origin by default, so the hosted
  web app can talk to the daemon from a browser. Auth uses bearer headers, not cookies, so another site cannot ride on
  a logged-in browser. The allowed origin matters only if that site is compromised and the user types the password
  there. Not used here: the trial uses the daemon's own web UI and the Android app.
- **Optional MCP server** (`/mcp`, for outside clients): off by default. When on, it needs owner-made bearer tokens or
  OAuth sign-ins approved in a Paseo client. Requests with an `Origin` header are refused. A tunnel requires auth. One
  sharp edge: with both auth switches off, anyone who reaches `/mcp` gets `defaultPermissions` (empty by default).

The trial pod (observed): `PASEO_LISTEN=0.0.0.0:6767`, `PASEO_HOSTNAMES` set to its LAN name, relay off, web UI on,
TLS at the internal Envoy gateway, a name only in AdGuard, a NetworkPolicy that admits only the gateway pods, and
ingress deny-all in the namespace. The password lives in `config.json` on the home volume, not in the pod spec.
**This is a sound setup.** The hop from the gateway to the pod is plain HTTP inside the cluster.

### 2. What an agent can change (read, inferred)

Agents and terminals run as the daemon user. Paseo says it plainly: write access to the workspace means code
execution, so there is no boundary to claim. Paseo also gives agents its own tools by default
(`daemon.tools.enabled: true`, groups orchestration, schedules and change requests on; browser off).

| An agent can… | How | Lasts beyond the run? |
|---|---|---|
| Act as the daemon owner | the local owner socket, no password | while it runs |
| Start, prompt and reconfigure other agents | Paseo tools (`create_agent`, `send_agent_prompt`, `update_agent`); cross-agent actions pass the agent's own harness gate, which a full-access agent passes | yes, through the agents it starts |
| Answer permission prompts of agents it started | `respond_to_permission`, limited to descendants since 0.20.0 (GHSA-hh36) | no |
| Create schedules and heartbeats | the schedules tool group | **yes**: a recurring run that outlives the conversation |
| Edit `~/.paseo/config.json` | file write: enable plugins, open the MCP server, change `agents.resumePrompt`, tools, hostnames | **yes** |
| Install a plugin | owner socket or config | **yes**, and it runs as owner (see 3) |
| Edit `~/.claude`, `~/.codex`, hooks, the `agent-ntfy` script | file write on the home volume | **yes**, it changes every later agent |

Environment variables of `paseo daemon run` override `config.json` for startup settings (listen address, password,
relay, TLS, web UI). Plugins, tools and the resume prompt live only in `config.json` (read in
`public-docs/configuration.md`).

**Inferred:** inside one pod Paseo cannot stop an agent in full-access mode, and that matches principle 3 (free
inside, fenced at the edge). Principle 6 is at risk: an agent can rewrite the rules every later agent runs under, and
the change survives restarts on the home volume. With trusted input only (principle 8) a misled agent is unlikely,
so the answer should cost little upkeep (principle 11). Ways to keep it, cheapest first:

1. **Settings in the environment.** Startup settings (listen address, relay, web UI, password) go in the pod's
   environment, where they already override the file. No upkeep: home-ops holds them.
2. **Detect, do not restore.** At pod start, a check compares a few files (Paseo's `pluginsEnabled`, tools and resume
   prompt; the CLIs' hooks; `agent-ntfy`) with the copy in git or the image and pushes a diff through ntfy. The owner
   decides; nothing is overwritten. Agents keep the freedom to tune their setup, and a change does not go unseen.
3. **Restore at start** (chezmoi or the image) only if detection shows real drift. It costs a second source of truth
   for every setting changed in the app.
4. **Plugins off** (`pluginsEnabled: false`, the default) unless chosen, and checked by step 2.

Paseo's own agent tools (start agents, answer their prompts, schedules) stay on: they are the autonomy principle 3
asks for. A schedule an agent creates shows in Paseo's schedule list; no hook announces it (none found in the plugin
hooks), so step 2 could list new schedules too.

### 3. Plugins (read)

- Plugins are **trusted, unsandboxed code**, and Paseo says so. The server part runs in a subprocess with the daemon
  user's access. Its session is admitted with full owner rights (`OWNER_SESSION_ADMISSION` in
  `websocket-server.ts`). Client parts run in every connected app, the phone included. Install-time build steps run on
  the daemon host.
- The global switch `pluginsEnabled` is off by default. Paseo's own docs tell automated tools to ask before turning it on.
- **Pinning:** registry installs (`paseo plugin add owner/slug`) use the registry's reviewed pin. Git installs take
  `--ref` (branch, tag or commit) and record the installed commit. An update resolves the remote's default HEAD,
  shows a preview and needs approval. Install with an explicit commit, never a branch.
- A plugin can push notifications through Expo with its own title and body.

For the Continuity Plus and Usage Auto Resume audit (item 2): read every server entry point, note each `PaseoApi` call
(prompts, permission answers, mode changes), file write and network call, and treat the plugin as owner code.

### 4. Outbound calls (read)

From the server source outside tests:

| Destination | When | Off switch |
|---|---|---|
| Paseo relay | relay on | off (`PASEO_RELAY_ENABLED=false`, as in the trial) |
| `exp.host` (Expo push) | push notifications to the phone: agent name and a short body | push preferences in the app; the content goes through Expo |
| `downloads.claude.ai`, `api.github.com/repos/openai/codex/releases`, npm, Homebrew, other providers' version URLs | provider version checks in the provider installation code; the trigger was not traced | not found |
| `github.com/k2-fsa/sherpa-onnx/releases` | dictation model download | `PASEO_DICTATION_ENABLED=false` (set) |
| Plugin registry and Git hosts | plugin install and update | plugins off |
| Hub | Hub enrollment: an outbound WebSocket from the daemon | no Hub |

No telemetry package appears in the server, CLI or Hub dependencies. "No telemetry" in the docs holds for what was
read. An egress policy for agent pods (home-ops plan `cilium-observability-egress`) would allow these by name.

### 5. Hub (read)

- **Two repositories, Apache-2.0**: `getpaseo/hub` (103 stars, created 2026-08) runs both the hosted service
  (`hub.paseo.sh`) and a self-hosted instance (`ghcr.io/getpaseo/hub`, PGlite or PostgreSQL). No advisories yet.
- **Transport:** the daemon enrolls with a one-time token and keeps an **outbound** WebSocket to Hub. The daemon needs
  no public address. Hub needs a public HTTPS address for GitHub webhooks.
- **Authority:** enrolling grants nothing. `hub.execute` lets Hub create and continue agents, set their model and
  permission mode (bypass included), and archive workspaces, **on the whole daemon**. Terminals, daemon admin and access
  management need separate grants. With hosted Hub, a third party could run full-access agents in the pod. **Self-host
  it** (principle: private infrastructure).
- **GitHub webhooks:** HMAC-SHA256 over the raw body (`X-Hub-Signature-256`, constant-time compare), body size limit,
  deduplication by delivery ID, and **fail-closed** without a configured secret (503) (read in
  `src/triggers/github/webhook.ts`).
- **Author filter:** every GitHub trigger needs a non-empty `from_users` (principle 8). Push events carry no sender, so
  they only work with `"*"`. That is safe only where everyone with write access is trusted: a push event fires on
  pushes to the repository itself, not to forks. Use push triggers only on repositories whose writers are the owner,
  the owner's agents and bots. Renovate PRs come from the owner's bot, so its login goes in the
  list.
- **Per-run GitHub access:** `run.github` grants a token for listed repositories with listed permissions (for example
  `contents: read`), minted by Hub's GitHub App. This is narrower than the pod's own `GITHUB_TOKEN`, which agents also
  see.
- **Generic webhook** (`webhook.received`): a random path `/webhooks/wh_<id>`, a Bearer secret (`whsec_…`, stored as a
  hash, constant-time compare), bodies up to 32 KiB, 60 deliveries per minute, an optional `Idempotency-Key`. Hub
  frames the body as untrusted data in the prompt. Alertmanager's webhook config can send a Bearer token. A
  self-hosted Hub in the cluster takes Alertmanager posts by service name without exposure. Large grouped alerts may
  exceed 32 KiB: set `max_alerts` in the receiver.
- **Trigger files are authority.** Whoever can push to a repository that deploys `.paseo/triggers/*.yml` picks the
  daemon, directory, agent mode and GitHub grants. Keep trigger files in a repository only the owner merges to.

### 6. Track record (read)

- 13 GitHub security advisories since 2026-08: one critical (relay E2EE bypass with a low-order key, fixed by 0.5.0),
  then twelve published 2026-12-04 to 2026-12-13. They are high and medium: legacy relay replay, an Origin check
  treating `*.localhost` as loopback, an unauthenticated `/mcp/agents` on passwordless Unix-socket daemons, agent MCP
  self-approval and mode escalation, fork-PR provenance lost in worktrees, Hub enrollment leaking the pairing key, an
  Electron CVE. **All are fixed by 0.21.2.** The trial's 0.21.5 has none of them.
- Reported privately to the maintainer by email. Fixes come within days. Releases are almost daily (v0.20.1 to v0.21.5
  in 9 days). The burst in December looks like an audit, not neglect. It also shows a large attack surface, mostly in
  the parts this platform leaves off (relay, desktop, MCP server, passwordless local use).
- One maintainer wrote most of the code (about 5,900 commits; the next human about 35).

**Inferred:** pin the version in the image and update on purpose, with a look at new advisories. Do not follow nightly.
Do not let the daemon update itself from the app (`daemon.manage`).

## Decisions (agreed by the owner on 2026-12-16, in idea.md)

Revised after the owner's first reading (2026-12-16): the separate-daemon rule folds into the existing decision, and
narrowing Paseo's agent tools is dropped because it limits the autonomy of principle 3.

1. **One daemon, one trust domain.** An addition to the decision "one Paseo pod per credential set and config": every
   agent, terminal and plugin on a daemon acts as its owner, so the pod is the boundary. Agents run in the workspace
   pod that runs the daemon; the gateway only forwards traffic to it.
2. **Drift in Paseo's and the CLIs' settings is detected and reported**, not restored: a check at pod start pushes a
   diff against git or the image through ntfy (principle 6, at low upkeep). Restoring waits until drift is seen.
3. **Plugins are audited and pinned to a commit, or our own** (written from scratch or forked, changed through PRs),
   installed from git or the image, never from a branch.
4. **Hub is self-hosted** if used. `hub.execute` only on daemons meant for Hub runs. Trigger files live in a repository
   only the owner merges to. GitHub triggers name their authors; push triggers only on repositories whose writers are
   all trusted. Generic webhooks only from trusted senders inside the cluster or LAN (for example Alertmanager), with
   a Bearer secret.
5. **Paseo's version is pinned in the image** and raised on purpose after reading new advisories (agreed by the owner,
   2026-12-16).

## Effects on the next steps

- **Item 2 (plugin audit):** checklist in "Plugins" above. Both plugins run as owner.
- **Item 3 (Hub trial):** self-hosted Hub in the cluster: a home-ops change for Hub, PostgreSQL or PGlite on a volume,
  a public HTTPS route for GitHub only (a Cloudflare tunnel route), a GitHub App on a scratch repository, and the trial
  pod enrolled with `hub.execute`. Test `webhook.received` from a curl inside the cluster, then from Alertmanager.
- **Item 5 (image):** the image carries Paseo at a pinned version, `agent-ntfy`, and the drift check of decision 2.

## Not checked

- Whether the daemon accepts a read-only `config.json` (for example a ConfigMap mount). Step 1 above avoids the
  question by copying at start.
- When the provider version checks run, and whether a setting stops them.
- The Expo push body in detail (agent name and the start of the message are expected).
- The web UI's handling of the password in the browser (storage, lifetime).
- Hub's hosted service terms and what it stores. Self-hosting makes this moot.
- The relay's E2EE design beyond the docs; the relay is off.

## Pages read

- `getpaseo/paseo`: `SECURITY.md`, `docs/permissions.md`, `docs/mcp-server.md`, `docs/plugins.md`, `docs/hub.md`,
  `docs/notifications.md`, `public-docs/security.md`, `public-docs/mcp.md`, `public-docs/configuration.md`,
  `public-docs/updates.md`, `public-docs/plugins/index.md`, `public-docs/hub/security.md`, `hosted.md`,
  `self-hosting/index.md`, `self-hosting/github-app.md`, `triggers/github.md`, `triggers/webhooks.md`; source
  `packages/server/src/server/websocket-server.ts` (plugin admission), provider version checks, outbound URLs; the
  repository's security advisories (13), releases and contributors through `gh`.
- `getpaseo/hub`: `src/triggers/github/webhook.ts`, `src/triggers/webhook/`, error reporting, `package.json`.
- home-ops: `cluster/apps/ai/agent-workspaces/values.yaml` and `templates/web.yaml`.
