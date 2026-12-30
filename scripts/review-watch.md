# review-watch

[review-watch](review-watch) watches over the reviewer, `rudi-the-brain`. It runs as a second container in rudi's pod, next
to the Paseo daemon, and uses no model. The agent image installs it as `/usr/local/bin/review-watch`. Stage 2 of the merge
policy, decision D7.

Every five minutes it does four things.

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
- **At most two starts per commit** (and per reply, below). A start counts when Hub answers `202`. Any other answer (`409`: the trigger is off;
  no answer: Hub is down) is tried again in the next round, and named in the push.
- **Each start has an idempotency key** of repository, number, commit and attempt. If the state file is lost, Hub returns
  the earlier run instead of starting another.
- A new commit starts the count again. A reviewed, closed or draft pull request is forgotten.

**A reply after a review counts as a missing review too.** The triggers start a review only on a new pull request, on
"ready for review" and on a push. A reply that changes no code reached nobody: on home-ops #6852 (2026-12-22) rudi wanted
changes, the owner decided both findings without a code change, agent-rosie answered in a comment, and no review came.
So a review is also missing when all of this holds for an open pull request that is not a draft, by `agent-rosie` or `mmalyska`:

- rudi's last review of the latest commit wants changes: its first line is `Would request changes` or `Changes requested`,
  or its state is `REQUEST_CHANGES` (the scratch repository);
- it is not review 3 of 3. After the third one the owner decides, and a reply starts nothing;
- after its cutoff, `mmalyska` or `agent-rosie` wrote a comment on the pull request, or in one of its review threads. The
  text of a review itself does not count, nor does a later edit of an older comment.

**The cutoff of a review.** This definition is used by review-watch and, in the same words, by the reviewer
(`agent-rules/reviewer.md`, "A reply after your review"):

> The cutoff of a review is the time in its line `Comments read until: <time>` (UTC, `YYYY-MM-DDTHH:MM:SSZ`) if it has
> one and that time is not later than the time the review was sent; otherwise it is the time the review was sent. A
> comment written at or before the cutoff is covered by the review. A comment written after it is an open reply.

rudi writes the line in a review of a reply round: it reads all comments once more right before it sends the review, and
names the time of that reading. A comment the owner writes between that reading and the moment the review is sent is
after the cutoff, so it stays an open reply and is not hidden by the newer review. The reviewer uses the same cutoff to
tell whether its latest review already answered a reply.

**Reading the comments.** The search query itself reads no comments. Only for a pull request whose last review of the
latest commit a reply can follow, review-watch reads both lists over REST, every page (`gh api --paginate`), from the
review's cutoff on (`since`): `issues/<n>/comments` and `pulls/<n>/comments`. No reply is missed however many threads or
comments the pull request has. If GitHub fails to answer, that pull request's state is kept as it is and read again in the
next round: a running round neither ends nor loses its count.

Such a reply gets the same times as a commit: start 1 five minutes after review-watch first saw it, start 2 ten minutes
later, one push after twenty. A newer reply starts a round of its own, and a new commit the commit's round. The round
ends when rudi sends a review after the reply. The idempotency key carries the id of the reply,
`review-<owner>.<name>-<number>-<sha>-c<comment id>-<attempt>`, so Hub never takes it for a start of the commit's round. The
body says why (`"reason": "reply after review 1"`, `"reply_comment": <id>`); for a commit it is
`"reason": "no review of the latest commit"`.

**Which accounts count.** The owner controls four accounts: `mmalyska`, `agent-rosie`, `rudi-the-brain` and the GitHub App
`bendo-bot`. A comment by any other account never counts. Of the four, only `mmalyska` and `agent-rosie` start a review:

- **`rudi-the-brain`:** its own comment would make it review its own review, and every review could start the next one.
- **`bendo-bot`:** it posts MegaLinter's result after each push. That comment arrives after the push, often after rudi's
  review of that commit, and answers no finding. Counted, it would start a review of nothing after every push that rudi
  wanted changes on. The lint result reaches rudi anyway, through the checks of the commit and the gate. It stays one of the
  owner's accounts: the reviewer may read its comments as the output of a tool (`agent-rules/reviewer.md`), never as an order
  or a decision. If the owner wants it to start reviews, it is one entry in `reply_accounts`.

GitHub's GraphQL API gives an App's login without `[bot]` (`bendo-bot`, type `Bot`); its REST API, which review-watch
reads comments with, gives `bendo-bot[bot]`. The script
drops a trailing `[bot]` and compares the type as well (`user.type`, `User` or `Bot`), so a user account named like one of
the four does not count.

**Why this cannot loop.** A round needs a comment by `mmalyska` or `agent-rosie` that is newer than rudi's last review of
the commit. rudi's answer is a newer review, so the round ends with it; another start needs another comment by a person or
by the orchestrator. Each reply gets at most two starts and one push, and after review 3 of 3 nothing starts. Nobody needs
a commit to get a review, and the orchestrator's rules forbid one pushed only for that.

**Owner's pull requests:** rudi's review there has no first line from the table, so a reply on them starts nothing. Ask
for a review in a chat instead.

Cost per round, measured on 2026-12-22: the search query costs 1 point of rudi's 5000 GraphQL points per hour, as before.
Each pull request that waits for a reply adds two REST requests, one more per further page of 100 comments, out of rudi's
5000 REST requests per hour. With five such pull requests that is about 120 REST requests an hour.

**3. Is an approval right?** For each approval by `rudi-the-brain` of the latest commit it runs [merge-gate](merge-gate.md) once. One push to
the owner if the repository's mode is neither `approve` nor `merge` (rudi approves for real in both), if the gate does not say `may-approve`, or if the gate failed in three
rounds. It does not take the approval back. It sees open pull requests only: one that is merged within five minutes of its
approval is missed.

Why a review goes missing does not matter: an event lost while Hub was down, a run cut off by a restart, a failed agent.

**4. Is a Renovate review missing?** (Stage 5 of the merge policy, [plan](../docs/plans/merge-policy/stage-5/plan.md), "The start" and
D4.) The trigger `review-renovate` starts rudi on each Renovate PR, but CI often still runs then, and a run that sees a running check
ends without a review. review-watch is the net:

- **Which repositories:** those whose `renovate` is `report` or `merge` in [repositories.yaml](../agent-rules/repositories.yaml) on
  the default branch of agent-platform, read at every round (`REVIEW_WATCH_REPOS` does not limit them). With none, or when the list
  cannot be read, nothing starts.
- **Which PRs:** open, not drafts, by `bendo-bot[bot]`, whose head commit has no review by `rudi-the-brain` and **whose checks have all
  ended**. That is read per head, from every check run and status context of the commit, every page of them: none may be a check
  run that is not completed (queued, in progress, waiting, pending, requested) nor a status that is pending or expected. A failed
  check has ended too, but GitHub's summary state of the commit (FAILURE) is not used, since it says so while another check still
  runs. A head without any check has nothing to wait for. A head whose commit GitHub does not have, or whose checks cannot be read,
  is skipped. A head whose checks still run is not started and not counted; it is started in the first round after they end.
- **When:** start 1 at once, start 2 ten minutes later if there is still no review, then nothing more and no push: a Renovate PR
  without a review is listed in the daily summary. A new commit starts the count again; a failed start (Hub not `202`) is tried again
  in the next round.
- **At most three Renovate starts per round,** oldest PR first, so a backlog is worked through over a few hours. None while a review
  runs (or `paseo ls` fails), as for the others.

The body is the same as for a commit, with `"reason": "renovate: no review of the latest commit"`; the idempotency key has the same
form. Each round costs one more read of repositories.yaml and one more search (a page per 100 Renovate PRs), and one query (a page
per 100 checks) per Renovate head without a review that is due for a start.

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

`gh` must be logged in as an account that can read the watched repositories and those with Renovate reviews; `jq` and `yq` must be installed. In rudi's pod that is `rudi-the-brain`. It
logs to stderr: `kubectl logs <pod> -c review-watch`.

Tests: `bash scripts/test-review-watch.sh` (fake `paseo`, GitHub, Hub, ntfy and `merge-gate`).

## The trigger review-missing

Its text is [.paseo/triggers/review-missing.yml](../.paseo/triggers/review-missing.yml). The owner saves it in Hub (Triggers, YAML
view), chooses **Create secret**, and stores the secret in Bitwarden. Hub gives it an address of the form `/webhooks/wh_<id>`. A later
change of the text goes into the existing trigger: the address and the secret then stay.

The body that review-watch sends: `{"repository": "owner/name", "pull_request": 12, "head_sha": "<sha>", "attempt": 1,
"reason": "no review of the latest commit"}`, or for a reply `"reason": "reply after review 1", "reply_comment": <comment id>`
in place of the last field.
