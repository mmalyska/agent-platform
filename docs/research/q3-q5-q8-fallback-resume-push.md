# Research: API fallback, resumable work, notifications (open questions 3, 5 and 8)

Written 2026-12-16, after the evaluation of Paseo, Sillage and Agent Canvas ([evaluation.md](evaluation.md)) and before
a trial pod. It answers the three questions left open in [idea.md](../idea.md). Conclusions that change the idea are
proposed at the end; they go into `idea.md` only after the owner agrees.

Evidence levels: **tested** (run on dev-workspace on 2026-12-16; help output and file layout only, no servers),
**observed** (read from home-ops on 2026-12-16), **read** (primary source), **reported** (secondary source, or a fetch agent's summary of part of a page), **inferred**
(my conclusion). None of the documentation pages showed a date; all were read on 2026-12-16.

## 3. Max plan API credits as the fallback

**Answer: yes. The monthly credits cover `claude -p` and the Agent SDK when they run with an API key from the linked
Console organization. They do not cover interactive Claude Code, and when they run out, requests stop.**

Source (**read**): https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans,
and https://support.claude.com/en/articles/11145838-using-claude-code-with-your-pro-or-max-plan.

- **Amounts:** Max $100 a month, Ultra $200 a month; Team pools $20 per Standard and $100 per Premium seat up to $500.
  Pro, Free and Enterprise get none. Claimable after seven days on the plan.
- **Claim:** claude.ai → Settings → Billing → "API credits" → "Link organization", choosing or creating a Console
  organization. "You can link only one Console organization, and each Console organization can receive credits from
  only one plan." Changing the link needs support.
- **Covered:** the Messages and Batches APIs, the Console Playground, Claude Managed Agents and the Agent SDK. The FAQ:
  the credits "cover `claude -p` and the Claude Agent SDK when you run them yourself with an API key from your linked
  Claude Console organization".
- **Not covered:** "Interactive Claude Code in the terminal, IDE, desktop, or web", extra usage in the Claude apps, and
  runs started by the Claude Code GitHub Action, an IDE extension or the desktop app, even with `-p`. Signed in with
  the plan, `claude -p` draws from the plan's limits as before.
- **Lifetime:** refreshed each billing cycle, no roll-over, used before purchased credits. Everyone with a key in the
  linked organization draws from one balance.
- **When used up:** "If the organization has no other credits, API requests stop until your next monthly credits
  arrive. Usage is never charged to your Claude plan." With purchased credits or auto-reload, usage continues and is
  paid.
- **Side effect** (**read**, article 11145838): if `ANTHROPIC_API_KEY` is set, Claude Code uses it instead of the
  subscription. The key must therefore reach only the fallback runs, never an interactive or subscription pod.

Assessment (**inferred**):

- This is the "small API budget" of principle 10, and it is free with the plan. Leaving the Console organization
  without purchased credits and without auto-reload turns the credits into a hard monthly cap: nothing is billed
  beyond them.
- It is also the cleanest terms position for unattended Claude work: the legal page says products built on the Agent
  SDK should use API keys, and this is exactly that.
- It fits operations that must run even when the subscription windows are spent (an alert pre-analysis, for example),
  not bulk work: $100 to $200 at API prices is small next to what the subscription windows allow.
- The cache is shorter on an API key: Claude Code asks for the 5-minute TTL unless `promptCacheTtl` is `1h` (see
  question 5). Fallback runs should be short and one-shot anyway.
- Remote Control does not work with an API key (question 8), so fallback runs are headless only.

### The owner's case (2026-12-16)

The owner has **Claude Pro**, which gets no API credits, so the above does not apply. The owner's fallback is an
**OpenRouter** account with a $10 top-up.

- Claude Code can use OpenRouter through its Anthropic-compatible endpoint: `ANTHROPIC_BASE_URL=https://openrouter.ai/api`
  with the OpenRouter key in `ANTHROPIC_AUTH_TOKEN` and `ANTHROPIC_API_KEY` empty (**reported**, from
  https://openrouter.ai/docs/guides/guides/claude-code-integration and OpenRouter's blog; the exact variables differ
  between their pages). OpenRouter says Claude Code is only guaranteed to work with Anthropic as the provider, so pin
  Anthropic as the top provider. With a non-Anthropic base URL, Claude Code turns Remote Control off.
- Codex can use it as a model provider in `config.toml` (`model_provider = "openrouter"`; **reported**,
  https://openrouter.ai/docs/guides/coding-agents/codex-cli).
- Both stay the unmodified CLIs (principle 1); OpenRouter is pay-as-you-go API use, so no subscription terms apply.
- $10 buys little at Claude or GPT API prices: enough for a few short critical runs (an alert pre-analysis), not for
  feature work. The top-up itself is the cap if auto top-up stays off; a per-key credit limit on OpenRouter, if
  available, would cap each runner separately (not checked).
- As with an Anthropic key, the OpenRouter key goes only to fallback runs, never to interactive or subscription pods,
  because the base URL and token override the subscription login.

## 5. Session persistence and file-based memory

**Answer: resuming a chat is cheap only inside the prompt-cache window (one hour for Claude on a subscription).
Beyond it, a resume rereads the whole history at full price, so multi-day work should restart from small files
(principle 2) and treat transcripts as a short-term convenience.**

### What the CLIs keep

Claude Code (**read**, https://code.claude.com/docs/en/sessions, https://code.claude.com/docs/en/memory):

- Transcripts are JSONL at `~/.claude/projects/<project>/<session-id>.jsonl`; kept 30 days by default
  (`cleanupPeriodDays`). `claude --continue`, `claude --resume <name|id>`, `--fork-session` and `/branch` reopen or fork
  them. Sessions started with `-p` or the Agent SDK are left out of the picker and `--continue` but can be resumed by
  ID. Some launch flags (`--mcp-config`, `--settings`, `--add-dir`, …) are not restored.
- Auto memory is on by default: notes Claude writes under `~/.claude/projects/<project>/memory/`, the first 200 lines
  or 25 KB of `MEMORY.md` loaded at start, excluded from the retention sweep. "Files are not shared across machines or
  cloud environments." CLAUDE.md and auto memory "are context … They aren't enforced configuration."

Codex (**tested** with codex-cli 0.166.0, and **read**/**reported** from https://learn.chatgpt.com/codex):

- `codex resume [SESSION_ID] [--last] [--all]` and `codex exec resume [SESSION_ID] [--last] [PROMPT]` reopen a session,
  headless included. Transcripts are under `~/.codex/sessions/<year>/…` with an index in `session_index.jsonl` (seen on
  dev-workspace); the documentation describes only `history.jsonl` and a size cap (`history.max_bytes`), no time-based
  retention.
- Memories are **off by default** (`[features] memories = true`), stored under `$CODEX_HOME`, generated in the
  background from idle sessions (`min_rollout_idle_hours` 6, `max_rollout_age_days` 30), with secrets redacted
  (**reported**). Compaction is configurable (`model_auto_compact_token_limit`, `compact_prompt`, `PreCompact` and
  `PostCompact` hooks).

### What a resume costs

- **Read** (https://code.claude.com/docs/en/prompt-caching): "Claude Code requests the one-hour TTL only on a Claude
  subscription within your plan's included usage." API keys, subagents and usage beyond the plan get five minutes by
  default. `promptCacheTtl` / `CLAUDE_CODE_PROMPT_CACHE_TTL` (and `subagentPromptCacheTtl`) set `5m` or `1h` (v2.1.242+).
- **Read**, same page: "After a break longer than the cache lifetime, there is no cache left to read", and the history
  is reprocessed as uncached input. Resuming an old session is when `/compact` costs most.
- Not documented: how cache reads and writes weigh against the subscription windows, and anything about prompt caching
  for Codex on a ChatGPT plan.

### Patterns (inferred)

1. **Files are the memory; transcripts are a cache.** Within an hour, `--continue` or `codex resume` is the cheapest
   way on. After that, a fresh session that reads a small handoff (as this repository does with `docs/handoff.md`)
   costs only the files it reads, while a resume costs the whole history. A long transcript is the worst case on both
   counts: costly to resume, and compacted with loss.
2. **One work item, one directory of state.** Idea, spec, plan, tasks with checkboxes, a short handoff and a decision
   log, in the repository of the work (home-ops already does this in `.plans/<slug>/`). A dispatched run reads them,
   works one task, writes progress and a handoff, and ends. Principle 7 limits each file's size.
3. **Auto memory in git, not on the pod.** Claude's auto memory and Codex memories are machine-local. In a pod they are
   lost with an `emptyDir`, and on a shared volume they mix projects and trust levels. home-ops already keeps its
   memory in `.claude/memory/` in git with symlinks from `~/.claude`; the platform can do the same per repository, or
   turn auto memory off for background runs (`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`) and keep Codex memories off, so
   that what an agent learns arrives by PR (principle 6).
4. **Keep transcripts on a volume for a few days**, for resumes within the hour and for audit, with the default 30-day
   sweep. Several runs of one serialized stream can share it; different trust levels cannot.
5. **Interactive sessions over days:** the owner picks up from the files, not from the old chat, once the hour has
   passed. A skill or command that writes the handoff at the end of a session makes this a habit.

## 8. Notifications and the phone

**Answer: the phone client must serve Claude and Codex alike, so Claude Code's own Remote Control is not the answer
(it is Claude only). Paseo stays the session client; both CLIs report through their hooks to a self-hosted ntfy;
GitHub's app covers merges. Discord is not used for agents, and alerts move off it later (owner, 2026-12-16).**

### Claude Code Remote Control

**Read** (https://code.claude.com/docs/en/remote-control, https://code.claude.com/docs/en/mobile; parts of the first
page **reported**) and **tested** (`claude remote-control --help`, Claude Code 2.1.336):

- `claude remote-control` (alias `claude rc`) is a server that shows local sessions in the Claude mobile app and on
  claude.ai/code. Several concurrent sessions from one process (`--capacity`, default 32), each in the same directory,
  in its own git worktree (`--spawn worktree`) or one session only. `--permission-mode`, `--settings` (read once at
  start; "Keep it where sessions can't write") and `--name` set new sessions up. The help adds: "Your projects on
  claude.ai can also ask Claude to work in this directory."
- "Your local Claude Code session makes outbound HTTPS requests only and never opens inbound ports". No relay to run,
  no LAN exposure.
- Pushes: "Push when actions required" (permission prompts and questions) and "Push when Claude decides" (for example a
  long task finished), switched on in `/config`. Permission prompts and questions stay open until answered from the
  phone. The mobile app does not offer Bypass permissions as a mode.
- Requirements: a claude.ai subscription login; "API keys are not supported", and setup tokens cannot open sessions.
  The process must keep running. Server mode gives up after about 10 minutes without network; a stopped server's
  sessions can be reattached for about four hours (`--continue`, `--session-id`); crashed sessions restart on the next
  message (v2.1.238+). Some commands (`/plugin`, `/resume`) are local only.
- Known issue: push delivery to linked phones failed for some users (GitHub issue anthropics/claude-code#60208,
  **reported**, not read).

Assessment: in a pod, `claude rc --spawn worktree` would cover for Claude what Paseo covered in the evaluation (C2
phone, C7 one view, C8 approvals on the phone), with nothing to self-host. **Set aside by the owner (2026-12-16):** it
shows only Claude sessions, and the owner wants to use Claude and Codex interchangeably from one client. It is also
off whenever Claude Code runs through OpenRouter (question 3).

### Codex

- **Reported** (https://learn.chatgpt.com/codex/remote-connections): phone access pairs with the ChatGPT **desktop app**
  on a Mac or Windows host (which can in turn reach an SSH host). The host must stay awake with the app open; setup
  cannot start from the CLI. Not usable for a CLI in a pod without a desktop machine in the loop.
- **Read**: Codex has hooks (`PermissionRequest`, `Stop`, `SessionEnd`, …; stdin JSON with `session_id`, `cwd`,
  `last_assistant_message`) and a `notify` command run when a turn completes. Hooks outside managed config must be
  trusted once with `/hooks`.
- Inside the platform agents run with prompts off (principle 3), so Codex rarely asks; what the owner needs from Codex
  runs is "finished", "blocked" and a link. A `Stop` hook or `notify` that posts to a push channel covers that.

### Push channel for everything else

- **Observed** in home-ops: the owner already gets Alertmanager alerts and Hermes messages on **Discord**. There is no
  ntfy in the cluster (the Q7 research proposed it).
- **Read** (https://code.claude.com/docs/en/hooks): Claude Code `Notification` hooks fire on `permission_prompt`,
  `idle_prompt`, `agent_needs_input`, `agent_completed` and quota auto-resume events; `Stop` carries the final message;
  `http` hooks POST the event JSON directly. Notification hooks cannot block.
- Claude Code Channels (**read**, https://code.claude.com/docs/en/channels, research preview) push Telegram, Discord or
  iMessage messages into a running session and can relay permission prompts; "Anyone who can reply through the
  channel can approve or deny tool use in your session". A second way to reach a session from the phone; not needed if
  Remote Control works.
- Options considered: (a) a Discord channel through a webhook (no new service); (b) ntfy self-hosted (a new app to
  run; content stays in the cluster up to Apple's or Google's push service when the iOS or Firebase upstream is used;
  action buttons that can POST, which the Q7 design used for mutation approvals). **The owner chose ntfy and wants to
  stop using Discord (2026-12-16).**
- Alerts later: Alertmanager has no native ntfy receiver; its generic webhook receiver feeds a bridge such as
  xenrox/ntfy-alertmanager (priority, tags, action buttons such as "silence") or alexbakker/alertmanager-ntfy
  (**reported**, https://docs.ntfy.sh/integrations/). This is a home-ops change of its own, outside the platform.
- Hooks make the push independent of the session client: Claude Code `Notification` (`permission_prompt`,
  `agent_needs_input`, `agent_completed`) and `Stop`, Codex `PermissionRequest`, `Stop` and `notify`, all posting to
  the same ntfy topic with the same fields (agent, CLI, repository, what it needs, link). Paseo's own pushes through
  Expo can then stay off, or stay as a second path; the trial decides.

### Where each kind of event goes (inferred)

| Event | Channel |
|---|---|
| A Claude or Codex session asks a question or a permission | Hook → ntfy push; answered in Paseo |
| A Claude or Codex background run finishes or is blocked | Hook → ntfy, with a link to the PR or the handoff file |
| A PR waits for the owner's review or merge | GitHub notifications and app (already there) |
| A cluster mutation request | ntfy with the request's context and approve or reject buttons (design from Q7) |
| An alert pre-analysis is ready | ntfy, with a link; the alert itself moves from Discord to ntfy later |

The single view of "what runs, what is blocked" (scenario "Glance") is then split: sessions in Paseo, PRs in GitHub,
events in ntfy. Whether that is good enough, or a small status page is needed,
is for the trial to show.

## Changes to idea.md (agreed by the owner on 2026-12-16, applied)

1. Question 3 answered for the owner's case: Claude Pro has no API credits; the fallback is OpenRouter (pay-as-you-go,
   small top-up, no auto top-up), used by the unmodified CLIs only in fallback runs.
2. Question 5 answered: resume within the cache hour, restart from files after it; per-work-item state files in the
   work's repository; auto memory kept in git or off for background runs, Codex memories off; transcripts on a volume
   per trust level with the default 30-day retention.
3. Question 8 answered: one session client for Claude and Codex alike (Paseo, to be trialled), not Claude Code Remote
   Control; both CLIs push through hooks to a self-hosted ntfy; GitHub for merges; no Discord for agent events, and
   alerts move from Discord to ntfy later (home-ops).

## Not checked

- Whether cache reads count against the subscription windows; Codex prompt caching on a ChatGPT plan.
- The exact payload of Codex `notify`; Codex `tui.notifications` event names.
- Remote Control in a container: login state on a volume, behaviour when the pod restarts, push delivery
  (issue #60208); Codex remote connections to an SSH host from the desktop app.
- OpenRouter per-key credit limits; Claude Code through OpenRouter tested end to end.
