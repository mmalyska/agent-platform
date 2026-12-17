# Research: open questions 1, 2 and 4

Started 2026-12-15, after the owner confirmed the principles in [idea.md](../idea.md). This document answers open
questions 1 (reading usage limits from a program), 2 (unattended Codex on a ChatGPT subscription) and 4 (existing
open-source platforms), with sources and dates. Conclusions that change the idea are proposed at the end; they go into
`idea.md` only after the owner agrees.

Evidence levels used below: **tested** (run on dev-workspace on 2026-12-15), **read** (quoted from a primary source),
**reported** (secondary source or summary, not checked).

## 1. Reading usage limits from a program

**Answer: yes, for both CLIs, without scraping and without unofficial endpoints.**

### Claude Code

- **Tested** (Claude Code 2.1.336, the owner's subscription login): `claude -p … --output-format stream-json --verbose` emits a
  `rate_limit_event` line after the first model response:

  ```json
  {"type":"rate_limit_event","rate_limit_info":{"status":"allowed","resetsAt":1797381600,
   "rateLimitType":"five_hour","overageStatus":"rejected","isUsingOverage":false,
   "unifiedWindows":{"five_hour":{"utilization":0.04,"resetsAt":1797381600,"status":"allowed"},
                     "seven_day":{"utilization":0.05,"resetsAt":1797879600,"status":"allowed"}}}}
  ```

  `utilization` is a fraction (0 to 1), `resetsAt` is Unix seconds. A headless run therefore reports the remaining quota
  of both windows as it works, and a runner can stop starting new work when a window nears its limit.
- **Read**: the statusline command receives `rate_limits.five_hour` and `rate_limits.seven_day`, each with
  `used_percentage` (0 to 100) and `resets_at` (Unix seconds). "`rate_limits`: appears only for claude.ai Pro, Max, and
  Ultra subscribers … only after the first API response in the session. Each window … may be independently absent."
  Source: https://code.claude.com/docs/en/statusline (no date shown; read 2026-12-15). An older bug where the field was
  missing (issues #45133 and #40094, April 2026) was closed as a duplicate without a stated fix version; the field was
  present in the test above.
- Limitation: both sources report usage only from inside a session, after a model call. There is no documented way to
  ask for the quota without spending a (small) request. Tools that call an OAuth usage endpoint directly exist but use
  an unofficial endpoint (**reported**); avoid.

### Codex

- **Tested** (codex-cli 0.166.0, Plus plan): `codex app-server` over stdio, JSON-RPC method `account/rateLimits/read`,
  returns without a model call:

  ```json
  {"rateLimits":{"limitId":"codex","primary":{"usedPercent":0,"windowDurationMins":300,"resetsAt":1797382468},
   "secondary":{"usedPercent":18,"windowDurationMins":10080,"resetsAt":1797656445},
   "credits":{"hasCredits":false,"unlimited":false,"balance":"0"},"planType":"plus","rateLimitReachedType":null},
   "rateLimitResetCredits":{"availableCount":1,…}}
  ```

  `primary` is the five-hour window, `secondary` the weekly one. The server also pushes `account/rateLimits/updated`
  when limits change. Source for the methods: https://learn.chatgpt.com/docs/app-server (formerly
  developers.openai.com/codex/app-server; no date shown; read 2026-12-15).
- Codex can be asked for its quota before starting work, at no cost. Claude Code cannot (see above).

### Consequence

Quota-aware queuing (principle 10) is feasible with documented interfaces: check Codex before a run, watch Claude's
`rate_limit_event` during a run, pause new work above a threshold and resume after `resetsAt`. Both subscriptions share
these windows with the owner's interactive use, so the threshold must leave headroom for interactive work.

## 2. Unattended Codex on a ChatGPT subscription

**Answer: documented and not forbidden for private, trusted automation run as the owner's own account; API keys are
the recommended default. The LiteLLM `chatgpt/` proxy is outside what the docs describe.**

What OpenAI documents (all **read** on 2026-12-15, no page dates shown unless noted):

- `codex exec` in scripts and CI is documented: https://learn.chatgpt.com/docs/non-interactive-mode. Its section "Use
  ChatGPT-managed auth in CI/CD (advanced)" is for "users who need ChatGPT/Codex rate limits instead of API key usage",
  and says "Do not use this workflow for public or open-source repositories."
- https://learn.chatgpt.com/docs/auth/ci-cd-auth: "This is an advanced workflow for enterprise and other trusted private
  automation. API keys are still the recommended option for most CI/CD jobs." Conditions include "the runner is trusted
  private infrastructure" and "only one machine or serialized job stream will use a given `auth.json` copy". Operational
  rules: "Use one `auth.json` per runner or per serialized workflow stream. Do not share the same file across concurrent
  jobs or multiple machines." Codex refreshes the token bundle when `last_refresh` is older than about 8 days and writes
  it back; seed `auth.json` only if missing, and persist the refreshed file. (Parts of this page were read through a
  summary; treat the wording as close, not exact.)
- https://learn.chatgpt.com/docs/auth: headless machines should use `codex login --device-auth` (enable device code
  login in ChatGPT security settings first) or copy `~/.codex/auth.json`. "Use API key authentication for programmatic
  Codex CLI workflows, such as CI/CD jobs." "Don't expose Codex execution in untrusted or public environments."
- App-server doc: local or open-source applications using app-server authentication may continue; "App-server
  authentication has never been permitted for commercial or hosted services" (read through a summary). "Hosted" is not
  defined; the contrast is with a local application. A platform that offers the owner's login to other users would be
  "hosted"; the owner running Codex for themself in their own cluster is closer to "local".
- Terms of Use (https://openai.com/policies/row-terms-of-use/, effective 2026-01-01; EU version updated 2026-01-16):
  "You may not share your account credentials or make your account available to anyone else"; forbidden:
  "Automatically or programmatically extracting data or Output" and to "circumvent any rate limits". No clause on CI or
  automation by the account holder. Service Terms (updated 2026-12-14), section 4 on Codex, covers only output
  licensing.
- Help article https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan: no mention of CI,
  headless or shared use.

Assessment:

- **Allowed in practice:** the owner's own ChatGPT login, one `auth.json` per serialized stream of `codex exec` runs,
  on private infrastructure, for work started only by the owner and the owner's agents, on repositories the owner
  controls, public or private. This matches principle 10 and the docs' "trusted private automation" (see "Public
  repositories" below).
- **Not allowed:** making the owner's login available to other people (principle 12, "others later": each person needs
  their own login), and running Codex with the owner's login where strangers can trigger it or on untrusted input
  (principle 8 already excludes this).
- **Grey:** the "programmatically extracting … Output" clause is generic and, read literally, would also cover the
  documented `codex exec`; OpenAI's own docs describe that use, so it is read as aimed at scraping. Running several
  parallel Codex jobs needs one login state per stream, and they all draw from one quota.
- **Public repositories** (owner's question, 2026-12-15, about home-ops). "Do not use this workflow for public or
  open-source repositories" is security guidance in the CI/CD page, not a clause of the Terms of Use or Service Terms,
  which say nothing about public repositories. It protects a login file on a CI runner that repository events trigger:
  on a public repository, a stranger's pull request from a fork can change the workflow or the code it runs and read
  `auth.json`. The platform differs: agents run in pods in the owner's cluster, and only events by the owner and the
  owner's agents start work (principle 8), so a stranger's PR, issue or comment never starts a run. A public repository
  only means anyone can read the code; dev-workspace already runs a logged-in Codex on the public home-ops
  interactively. The remaining risk is untrusted text, not public code: content written by strangers (issues, fork
  PRs, comments) can carry prompt injection, and Codex holds the login file inside its own sandbox. Conditions:
  1. Runs start only from an author allowlist (principle 8), and agents do not read strangers' issues, PRs or comments
     on public repositories.
  2. Network egress of agent pods is limited (home-ops plan `cilium-observability-egress`).
  3. One login state per serialized job stream.

  Under these conditions, public repositories are allowed. This is a reading of the docs, not a statement by OpenAI.
- **LiteLLM `chatgpt/` proxy:** it relays the subscription's tokens to other programs through a non-Codex client. The
  CI/CD page says its guidance does not apply to "generic OAuth clients outside Codex", and principle 10 says the
  platform never relays credentials. Proposal: the platform does not use the LiteLLM `chatgpt/` route for agent work.
  Whether to keep it for its current uses is a separate home-ops decision.
- Remaining uncertainty: nothing from OpenAI explicitly says "a personal Plus/Pro account may run scheduled `codex exec`
  jobs". If that certainty matters, ask OpenAI support. For Claude, the equivalent rule (end user, unmodified binary,
  own subscription, "ordinary, individual usage") is already in `idea.md`.

## 4. Existing open-source platforms

Read 2026-12-15 from the project pages listed below (summarised by a fetch agent; star counts and dates as shown that
day). None covers all five modes. The candidates split into two groups: phone-friendly session hubs, and heavier
Kubernetes-native control planes.

| Project | Licence | Size | Runs real CLIs | Deploy | Phone | Survives disconnect | Schedule / webhook | Remote approvals | Notes |
|---|---|---|---|---|---|---|---|---|---|
| [Paseo](https://github.com/getpaseo/paseo) + Hub | Apache-2.0 | 28.1k stars, release 2026-12-09 | Yes | Docker, npm; no K8s docs | Apps (iOS, Android, web) | Daemon owns sessions; restart not documented | Hub: GitHub, Linear, Slack, Discord, schedules, webhooks | Not documented | Default relay run by the project (E2E-encrypted, sees metadata); self-hostable relay image |
| [Sillage](https://github.com/MarlBurroW/sillage) | MIT | 80 stars | Yes | Docker, Helm chart, systemd | PWA, push over HTTPS | Yes | Schedules, cron, webhooks | Yes: allow, deny, reply from phone | Small project; no OS-level isolation between users |
| [OpenHands Agent Canvas](https://github.com/OpenHands/OpenHands) | MIT | 95.6k stars (repo) | Yes, via ACP, plus own agent | npm, Docker, Helm chart | Browser; phone not stated | Server mode | Schedules and webhooks (separate automation repo), GitHub, Slack | Not stated | Unauthenticated single-tenant as installed (**reported**) |
| [Garcon](https://github.com/cfal/garcon) | GPL-3.0 | 111 stars | Yes | Docker, systemd | Responsive web | Transcripts persist | Scheduled prompts; no webhooks | In-UI | Does not sandbox agents |
| [Hub by Icons8](https://github.com/icons8/hub) | Apache-2.0 | 121 stars | Yes | Installers, systemd | Web, Telegram | Watchdog, resumes | Scheduler | Buttons in web and Telegram | Runs with permissions bypassed; experimental |
| [Netclode](https://github.com/angristan/netclode) | not stated | 268 stars | Yes (Agent SDK wrapping the CLIs) | k3s, Kata microVMs, JuiceFS, Redis, Tailscale | Own iOS app | Yes (Redis Streams) | GitHub bot (webhook); schedule not stated | Not stated | Needs KVM; reference design rather than product ([blog](https://stanislas.blog/2026/02/netclode-self-hosted-cloud-coding-agent/), 2026-02-03) |
| [Aixle Flow](https://github.com/AixleHQ/flow) | Apache-2.0 | 51 stars | Yes | Docker, K8s for agent containers | Browser | Temporal-durable runs | Cron, webhooks, GitHub issues (**reported**) | Approval gates in workflows | Rails, Postgres, Redis, Temporal, Traefik: heavy upkeep; CLA |

Also checked and set aside: Zuse (AGPL, no task board or sandbox, vendor-written comparison), Coder Agents (Coder was
removed on 2026-12-14; community tier caps five concurrent agents), Claude Managed Agents self-hosted (no webhooks or
schedules, per aq.dev), Cline (scheduled runs default to auto-approve), AQ (hosted dashboard), Proliferate (repository
link returned 404). Lightweight option for GitHub-triggered work without a control plane: the official
`anthropics/claude-code-action` and `openai/codex-action` on self-hosted runners (**reported**, not read).

Sources: https://github.com/andyrewlee/awesome-agent-orchestrators, https://paseo.sh/docs (pages why, connectivity,
security, hub), https://www.zuse.sh/blog/open-source-coding-agent-orchestrators (2026-12-10),
https://aq.dev/guides/self-hosted-ai-coding-agents/ (2026-12-10), and the repositories in the table.

Observations:

- **Subscription fit.** All candidates run the CLIs with the user's own login on the user's machine, which matches
  principle 10. Hosted relays (Paseo's default relay, Paseo Hub's hosted mode) carry traffic but not credentials;
  self-hosting both removes the question.
- **Gaps common to all:** no Kubernetes-native scheduling with priority and quotas (principle 9), no separate push and
  approve identities (principle 5), no risk-based merge policy, no cluster-mutation approvals (principle 4). These are
  either platform pieces to build or existing cluster pieces (`agent-workspaces`, resource guardrails, GitHub rulesets).
- **Approvals.** Principle 3 means agents run without prompts inside the sandbox, so the approval inbox is not about CLI
  permission prompts. It covers merges and cluster mutations, which happen outside the agent. Phone approval of CLI
  prompts (Sillage, Hub) is therefore less important than it first looks.
- **Shortlist for a closer look:** Paseo with Hub (maturity, real CLIs, GitHub triggers; check daemon-restart survival,
  self-hosted Hub, running the daemon in a pod), Sillage (closest feature match, Helm chart; small project, so risk of
  abandonment), Agent Canvas (schedules and webhooks, Helm; needs auth in front). Netclode is a reference for the
  Kubernetes session design, not a candidate.

## Changes to idea.md (agreed by the owner on 2026-12-15, applied)

1. Open question 1: answered (both CLIs report quota to programs; Codex before a run, Claude during one).
2. Open question 2: answered as above; add a decision that the platform runs Codex only with the owner's own login,
   one login state per serialized job stream, on private infrastructure, for work started only by trusted authors and
   never on untrusted input (public repositories allowed), and does not use the LiteLLM `chatgpt/` route for agent
   work.
3. Open question 4: replace with "Evaluate Paseo with Hub, Sillage and Agent Canvas hands-on against the scenarios",
   and note the common gaps the platform must fill itself.

## Not yet researched

Questions 3 (Max plan API credits), 5 (session persistence and file memory), 6 (sandboxing on Kubernetes and Talos),
7 (approval and policy mechanism) and 8 (notifications and the phone).
