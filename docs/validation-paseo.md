# Validation: does the idea hold with Paseo?

Written 2026-12-16, after the cluster trial and the self-starting daemon (home-ops #6749). It checks the goal, the
principles and the scenarios of [idea.md](idea.md) against Paseo, the chosen session client, and records the owner's
answers from the same day. Evidence: [evaluation.md](evaluation.md) (tested or read), the trial pod in home-ops
(`cluster/apps/ai/agent-workspaces`), and the pages listed at the end. Items marked **untested** were not run.

## Verdict

Paseo holds as the **session layer**: interactive and long-running work, schedules, and the view of running agents
from laptop and phone. It is not the whole platform. With the owner's answers below, the open parts are:

1. **Paseo security**: what an agent with prompts off can change, the plugin trust model, the daemon's exposure.
2. **Long-running work** after the cache hour: a fresh agent from a handoff file instead of re-reading the
   transcript; candidate plugin Continuity Plus, not yet audited.
3. **Reactive work** through Paseo Hub: untested.
4. **Usage limits**: Paseo shows them but does not queue, pause or resume; candidate plugin Usage Auto Resume, not
   yet read.
5. **Good neighbour**: the trial pod has no priority class and Paseo has no queue.
6. **Alerts**: no path from Alertmanager to an agent yet.

## The five modes

| Mode | Met? | Evidence and gap |
|---|---|---|
| Interactive | Yes (tested) | Both CLIs from the phone; approve and deny work; the app reconnects after a lock; VPN outside the LAN (owner, 2026-12-16) |
| Long-running, resumable | Partly | Survives pod and daemon restarts and resumes running agents by itself (tested). But the resume re-sends into the old conversation: after the prompt-cache hour that re-reads the whole transcript from the usage limits, against the decision of 2026-12-16 (resume within the hour, otherwise restart from state files). Compaction in long sessions is not addressed by Paseo. Candidate: Continuity Plus (below) |
| Scheduled | Yes, with a rule | `paseo schedule` runs on cron (tested once). Schedules may share the daemon with interactive work if every run starts in its own worktree (owner, 2026-12-16). Without the worktree option agents share the checkout (seen in the trial) |
| Reactive | Untested | Paseo Hub: GitHub events with a required `from_users` allowlist (read); needs a GitHub App and a public HTTPS endpoint. The daemon has no generic webhook. Alerts: Hub integrates with Discord, where Alertmanager already posts (owner); see "Alerts" |
| Dispatched | Likely, untested | Hub label trigger, or `paseo run`, with an agent that opens the PR with `gh` |

The one view: Paseo shows every agent of every daemon added as a host, with its state and pending prompts (read;
several hosts **untested**). PRs waiting for a merge stay in GitHub; pushes from both CLIs come through ntfy.

## Principles

| # | Principle | Met? | Notes |
|---|---|---|---|
| 1 | Same harness | Yes | Real CLIs with the owner's `~/.claude` and `~/.codex` (tested) |
| 2 | Memory in files | Partly | Paseo neither helps nor hinders; the handoff-file discipline must come from skills, or from a plugin such as Continuity Plus |
| 3 | Free inside, fenced at the edge | Yes, by design | All agents of a daemon share its pod, token and egress, so separation is **one Paseo pod per credential set and config** (owner, 2026-12-16) |
| 4 | Approvals in one place | Partly | Paseo shows its agents' prompts; merges stay in GitHub, cluster mutations need structured requests (decision 2026-12-15); ntfy unifies the pushes |
| 5 | One identity per role | Outside Paseo | The approver identity and rulesets live in GitHub (Hermes pattern) |
| 6 | Agents never rewrite their own rules | **Open** | With prompts off and a writable home volume, an agent can change `~/.claude` and `~/.codex` (instructions, plugins, hooks) and the `agent-ntfy` script. The owner accepts that pushes and resumes rely on Paseo (2026-12-16); what stays open is keeping the rules themselves out of the agent's reach. Part of "Paseo security" |
| 7 | Compact coordination | Neutral | Paseo's cross-agent messages pass text; state files stay the medium |
| 8 | Trusted input only | Yes for GitHub (read) | Hub requires an author allowlist on every trigger; the daemon is guarded by one password and the LAN or VPN |
| 9 | Good neighbour | **No, not yet** | The trial pod has no priority class (`charts/workspace` sets none). Paseo has no queue and keeps idle agents for an hour (about 240 MB each), so too many agents end in an OOM kill of the daemon container (sshd is in its own container since #6749) |
| 10 | Subscription first | Partly | Logins stay with the CLIs. `paseo usage` only shows the limits: nothing queues by quota, pauses at a limit or gives interactive work priority. Candidate: Usage Auto Resume (below) |
| 11 | Little upkeep | Risk | One maintainer, releases almost daily; the hardening (dictation, relay, CORS, idle agent limit) must be rechecked on upgrades. Custom code so far: `agent-ntfy`, `paseo-start` |
| 12 | Ready for others | Yes | One daemon per person with their own logins fits principle 10 |

## Scenarios

| Scenario | Met? | Gap |
|---|---|---|
| Alert | No | No trigger path from Alertmanager to an agent |
| Idea to execution | Yes for interactive work | Multi-day work rests on handoff files, not on Paseo |
| Dispatch and validate | Plausible | Hub and cross-review by a second agent untested |
| Glance | Yes | Paseo over LAN or VPN, ntfy pushes; merges in the GitHub app |
| Quiet neighbour | No, not yet | Priority class, memory sizing and a cap on agents per pod |

## Owner's answers (2026-12-16)

- **Long-running sessions**: check the Paseo plugin Continuity Plus for security and viability.
- **Schedules**: cron in Paseo is fine without a separate daemon, as long as each run starts in its own worktree.
- **Reactive**: test Paseo Hub for Renovate PR checks on each new PR (rather than daily) and for agent checks of PRs
  the owner opens.
- **Separation**: separate Paseo pods with different configurations, for example credentials.
- **Security**: research Paseo security: sandboxing, rule violations and the rest.
- **Alerts**: Paseo Hub integrates with Discord, where Alertmanager already pushes alerts; how to make Discord
  obsolete is researched later.
- **Outside the LAN**: phone and laptop use a VPN.
- **Pushes and resumes** may rely on Paseo.

Proposed as decisions in [idea.md](idea.md) (same PR, wording for the owner to confirm): schedules in Paseo with a
worktree per run; one Paseo pod per credential set and config; VPN outside the LAN; pushes and resumes may rely on
Paseo.

## Continuity Plus: first look

Read from its marketplace page and GitHub metadata on 2026-12-16; the code was not read.

- **What it does** (read): a cache-expiry warning when an agent idles; "new chat on same model", which writes a
  secret-redacted handoff (capped at 30,000 characters in automatic mode) to `<workspace>/.paseo/continuity-plus/`
  and starts a new agent with the same provider, model and mode; a Markdown checkpoint after each turn without an LLM
  call; an in-place `/compact` button; failover to the next provider on a quota or rate-limit error. Runs as a
  daemon hook (`agent.turn.after`) and a client UI.
- **Fit**: the handoff is the decision of 2026-12-16 (restart from files after the cache hour) done by a tool.
- **Trust**: "Paseo plugins run as trusted, unsandboxed code with access to the daemon filesystem and Paseo API".
  It holds the same trust as Paseo itself.
- **Maturity**: repository `hibyezero/paseo-continuity-plus`, MIT, created 2026-12-07, 4 commits (last 2026-12-13,
  v0.3.2), 0 stars, 24 installs, one author. The marketplace version is a commit hash, so it can be pinned; a fork is
  the realistic upkeep path.
- **Constraints**: the failover chain must never include OpenRouter (its key stays out of interactive and subscription
  pods, decision 2026-12-16). Checkpoints are gitignored and local to the pod: good for resuming there, not memory
  in git. The LLM summary option sends redacted excerpts to the summarizer's provider.

**Usage Auto Resume** (1.2k installs, same marketplace) may cover pausing at a usage limit and resuming after the
reset (principle 10). Not read yet.

## Alerts

Hub's Discord integration would let alerts that Alertmanager already posts to Discord start an agent. It conflicts
with the decision of 2026-12-16 that Discord is not used for agent events, unless that decision is amended to allow
Discord as the alert bridge until it is replaced. **Owner, 2026-12-16: wait until the Hub research shows whether a
generic webhook trigger exists**; the decision stays as it is until then. With a generic webhook, Alertmanager posts to
Hub directly and Discord is not needed; without one, the amendment is reconsidered.

## Research and tests to do

1. **Paseo security** (paper first, then the trial pod). Paper part done 2026-12-16:
   [research-paseo-security.md](research-paseo-security.md); Hub has a generic webhook trigger.
   - daemon authentication, the API surface, CORS (`https://app.paseo.sh` allowed by default), `PASEO_HOSTNAMES`;
   - plugin trust: install, update and pinning; what the plugin API can do (start agents, answer prompts);
   - what an agent with prompts off can change: `~/.paseo` config and resume prompt, plugins, the CLIs' hooks,
     instructions and plugins, the `agent-ntfy` script; which of them should come from the image or git
     (principle 6);
   - sandboxing: Paseo runs agents as child processes with no sandbox of its own; the pod is the sandbox
     (decision 2026-12-15);
   - outbound calls: Expo push, relay, update checks, plugin marketplace;
   - Hub: webhook signature checks, GitHub App permissions, the allowlist, where Hub runs and what it stores;
   - `SECURITY.md`, published advisories, how fast fixes ship.
2. **Plugins** (source read 2026-12-16: [audit-paseo-plugins.md](audit-paseo-plugins.md)): read the source of Continuity Plus and Usage Auto Resume (Paseo API calls, file writes, network,
   redaction); then try them in the trial pod, pinned to a commit.
3. **Paseo Hub trial** on a scratch repository: a check on each new PR (Renovate-style) and an agent review of PRs
   the owner opens; the author allowlist; the list of trigger types (GitHub, Discord, generic webhook?); a generic webhook decides the alert path (see "Alerts"). Needs a
   GitHub App and a public HTTPS endpoint: a home-ops change with the owner's consent.
4. **Good neighbour** (home-ops): a low priority class for agent pods, memory sized per daemon, a cap on idle agents.
5. **Later**: alerts without Discord.

## Pages read

- https://paseo.sh/plugins/hibyezero/continuity-plus (2026-12-16, by a fetch agent)
- https://github.com/hibyezero/paseo-continuity-plus (metadata and commit list through `gh`, 2026-12-16)
- Earlier pages: [evaluation.md](evaluation.md), "Pages read"
