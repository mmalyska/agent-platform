# Hook configuration for agent-ntfy, and the attribution setting

The agent image installs [agent-ntfy](agent-ntfy) and these hooks system-wide, so a new home volume needs no hook setup:

| CLI | File here | Path in the image |
|---|---|---|
| Claude Code | [hooks/claude-code.json](hooks/claude-code.json) | `/etc/claude-code/managed-settings.d/agent-ntfy.json` |
| Codex | [hooks/codex.json](hooks/codex.json) | `/etc/codex/hooks.json` |

Both are root-owned and add to the hooks in the home directory. Codex runs hooks from `/etc/codex` without asking for
trust. Without `NTFY_URL` and `NTFY_TOKEN` in the environment, `agent-ntfy` does nothing.

`AGENT_NTFY_FINISHED` has three values. `off` turns off the push for a finished turn and keeps the one for a permission prompt. The triggers of
Paseo Hub set it (`run.env`) for the reviews they start: each review is a finished turn, and what needs the owner comes from
[review-watch](review-watch.md). It is not set for the pod, so a chat that a person starts there still says when it ends or asks something.

`AGENT_NTFY_FINISHED=marked` is for a pod where agents carry out plans: there every finished turn of every agent, sub-agents and
heartbeat turns included, would push. With `marked` a finished turn pushes only when its last message starts with one of the
markers of [orchestrator.md](../agent-rules/orchestrator.md) ("Messages to the owner"): `QUESTION:`, `DECISION:` or `DONE:`.
Blank lines and Markdown emphasis before the marker are allowed (`**DECISION:** would merge #5`); the marker is upper case and
ends with a colon. Notifications and permission prompts push as before. Any other value, or none, means `on`: every finished turn
pushes.

Paseo runs hidden turns to name a new workspace and to write commit and PR texts. `agent-ntfy` recognises their JSON reply
and sends no push for them. After raising Paseo, check that the fields are still the same.

The Claude Code file also turns off AI attribution in commits and pull requests (`attribution` with empty texts, and the
older `includeCoAuthoredBy: false`). As a managed setting it wins over the settings in the home directory, so every agent pod
has it. Codex adds no attribution by itself.

`idle_prompt` is left out for Claude Code: it fires a minute after every finished turn and repeats the "finished" push.

## Without the image

Install `agent-ntfy` at `/usr/local/bin/agent-ntfy` or change the path in the hooks. Use an absolute path: Codex does not
expand `~` in a hook command. Merge the files into `~/.claude/settings.json` and `~/.codex/hooks.json`.

Codex runs a hook from the home directory only after it is trusted: run `codex`, then `/hooks`, and trust each one. A
changed definition is skipped until it is trusted again, silently.

Do not keep the Codex hooks in both places: Codex does not merge equal hooks, and every push would arrive twice.
