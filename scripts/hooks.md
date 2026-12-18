# Hook configuration for agent-ntfy

The `dev-workstation` image has [agent-ntfy](agent-ntfy) at `/usr/local/bin/agent-ntfy`. Elsewhere, install it there or
change the path below. Hook commands use the absolute path: Codex does not expand `~` in a hook command.

## Claude Code (`~/.claude/settings.json`)

```json
{
  "hooks": {
    "Notification": [
      {
        "matcher": "permission_prompt|elicitation_dialog|agent_needs_input",
        "hooks": [{ "type": "command", "command": "/usr/local/bin/agent-ntfy claude" }]
      }
    ],
    "Stop": [{ "hooks": [{ "type": "command", "command": "/usr/local/bin/agent-ntfy claude" }] }]
  }
}
```

`idle_prompt` is left out: it fires a minute after every finished turn and repeats the "finished" push.

## Codex (`~/.codex/hooks.json`)

```json
{
  "hooks": {
    "PermissionRequest": [
      { "hooks": [{ "type": "command", "command": "/usr/local/bin/agent-ntfy codex", "timeout": 10 }] }
    ],
    "Stop": [{ "hooks": [{ "type": "command", "command": "/usr/local/bin/agent-ntfy codex", "timeout": 10 }] }]
  }
}
```

Codex runs a hook only after it is trusted: run `codex`, then `/hooks`, and trust each one. A changed definition is
skipped until it is trusted again, silently.
