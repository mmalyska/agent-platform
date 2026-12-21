# review-watch

[review-watch](review-watch) watches over the reviewer, `rudi-the-brain`. It runs as a second container in rudi's pod, next
to the Paseo daemon, and uses no model. The agent image installs it as `/usr/local/bin/review-watch`. Stage 2 of the merge
policy, decision D7.

Every five minutes it does three things.

**1. Is the reviewer there?** It reads `paseo hub status --json`. If the daemon is not `connected`, or `hub.execute` is
missing from its permissions, twice in a row, it sends one push, and one more when it is well again.

**2. Is a review missing?** One GitHub query finds the open pull requests of the watched repositories that are not drafts and
are by `agent-rosie` or `mmalyska`, and whether `rudi-the-brain` has reviewed their latest commit. For a commit without one:

| Time | What it does |
|---|---|
| Less than 5 minutes after it was first seen | Waits |
| 5 minutes after | Start 1, through Hub |
| 10 minutes after start 1 | Start 2 |
| 20 minutes after it was first seen, and 10 minutes after the last start | One push to the owner that names the pull request. Nothing more for this commit |

- **It never starts a review while one runs** (`paseo ls` shows a running agent), or when `paseo ls` fails. It tries again
  in the next round. The push waits as well, until an hour after the commit was first seen.
- **At most two starts per commit.** A start counts when Hub answers `202`. Any other answer (`409`: the trigger is off;
  no answer: Hub is down) is tried again in the next round, and named in the push.
- **Each start has an idempotency key** of repository, number, commit and attempt. If the state file is lost, Hub returns
  the earlier run instead of starting another.
- A new commit starts the count again. A reviewed, closed or draft pull request is forgotten.

**3. Is an approval right?** For each approval by `rudi-the-brain` of the latest commit it runs [merge-gate](merge-gate.md) once. One push to
the owner if the repository's mode is not `approve`, if the gate does not say `may-approve`, or if the gate failed in three
rounds. It does not take the approval back. It sees open pull requests only: one that is merged within five minutes of its
approval is missed.

Why a review goes missing does not matter: an event lost while Hub was down, a run cut off by a restart, a failed agent.

## Settings

| Variable | Meaning |
|---|---|
| `REVIEW_WATCH_REPOS` | Watched repositories, `owner/name`, separated by spaces. Required |
| `REVIEW_WEBHOOK_URL` | The address Hub shows for the trigger `review-missing`, by Hub's service inside the cluster |
| `REVIEW_WEBHOOK_SECRET` | Its secret, `PASEO_HUB_REVIEW_WEBHOOK_SECRET` in the Bitwarden project of the cluster |
| `NTFY_URL`, `NTFY_TOKEN` | The ntfy topic and token. Without them it only logs |
| `REVIEW_WATCH_TIMES` | The three times in seconds, default `300 600 1200` |
| `PASEO_HOST` | The daemon, default `127.0.0.1:6767` |
| `REVIEW_WATCH_STATE` | Its state, default `~/.local/state/review-watch/state.json`. Keep it on the home volume |

`gh` must be logged in as an account that can read the watched repositories. In rudi's pod that is `rudi-the-brain`. It
logs to stderr: `kubectl logs <pod> -c review-watch`.

Tests: `bash scripts/test-review-watch.sh` (fake `paseo`, GitHub, Hub, ntfy and `merge-gate`).

## The trigger review-missing

Its text is [.paseo/triggers/review-missing.yml](../.paseo/triggers/review-missing.yml). The owner saves it in Hub (Triggers, YAML
view), chooses **Create secret**, and stores the secret in Bitwarden. Hub gives it an address of the form `/webhooks/wh_<id>`. A later
change of the text goes into the existing trigger: the address and the secret then stay.

The body that review-watch sends: `{"repository": "owner/name", "pull_request": 12, "head_sha": "<sha>", "attempt": 1}`.
