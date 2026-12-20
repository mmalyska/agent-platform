# Models

The grade is in the task. The provider is Claude, unless the task names another one. The model follows the work, not the
account.

| Grade | For | Claude Code | Codex |
|---|---|---|---|
| Standard | Normal tasks | `claude-sonnet-5-5` | `gpt-6.2-sol` |
| Strong | Planning, hard tasks, the second and later rounds of a fix, validation | `claude-opus-5-5` | `gpt-6.3-astra` |

Reviews always run on Codex with the strong model. The trigger of the review sets it, not the reviewer.
