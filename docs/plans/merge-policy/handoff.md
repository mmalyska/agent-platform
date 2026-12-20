# Handoff: governance and merge policy

Updated 2026-12-20, end of session 11. Replace outdated text here instead of adding to it.

## Where it stands

- **Stage 1 is complete.** Paseo Hub and the orchestrator were tried, and **Hub stays** (owner). [Results](../../research/hub-trial.md), tests R1–R16 in
  [tasks.md](tasks.md).
- **Stage 2 is approved** (PR #40, D1–D7 as recommended). [Plan](stage-2/plan.md), [tasks](stage-2/tasks.md).
- **T01 to T05 and H01 are complete** (2026-12-20): `CODEOWNERS` with the owner's paths is on the default branch of all 11 repositories, S1
  passed. The owner's answers in home-ops #6828: `charts/workspace`, `charts/volsync`, `charts/pgsql-cnpg` are the owner's; `.github/mkdocs/` is
  rudi's. Hermes' denylist on home-ops `main` matches.
- **T06 and T07 are complete** (agent-platform #43, containers #860; image `dev-workstation` `sha256:73a479f8…` from `7120d97c`).
  **H02, first part, done:** trigger `review-missing` saved (path `/webhooks/wh_PAhALXxHI6EwgHVDSPXmuE9FV5w0Yrt5`), its secret in the
  cluster's Bitwarden project as `PASEO_HUB_REVIEW_WEBHOOK_SECRET` (ID only in home-ops `allowedBwsRefs` and `envRefs`).
- **T08 and H02 are complete** (home-ops #6829, #6830). The H02 check passed: apps healthy, new image in the four pods, `review-watch` running
  and quiet.
- **T09 is complete:** scratch #16 merged, triggers saved again (H03 step 1); and home-ops #6831 (owner path) and #6832 (normal path) for S2, both `do-not-merge`. The trial's PRs
  #4 to #15 are closed, their branches kept.
- **The owner asked 2026-12-20 whether Alertmanager could report failing reviews.** Answer: possible, but Alertmanager sends only to
  Discord today; first move alerts to ntfy (a small plan of its own), then `review-watch` can post to Alertmanager's API. No decision yet.
- home-ops `cluster/apps/ai/hermes-agent/README.md` still mentions the digest-only exception. Hermes' skills need no change.

| Runs now | Where |
|---|---|
| Paseo Hub 0.12.0, interface on the home network, `POST /webhook` public for GitHub only | home-ops `cluster/apps/ai/paseo-hub`, docs `docs/src/k8s/paseo-hub.md` and `paseo-hub-webhook.md` |
| The rudi pod `mmalyska-agent-rudi`, daemon `agent-rudi` in Hub, logged in to Codex | home-ops `cluster/apps/ai/agent-workspaces` |
| The trial pod `mmalyska-agent-trial`: rosie, the orchestrator's chats | The same |
| Two triggers, `review-rosie` and `review-owner`, for the scratch repository only | `mmalyska/agent-platform-scratch`, `.paseo/triggers/`. The owner pastes them into Hub |

**Nothing but the scratch repository is connected to Hub,** and no agent merges anything. Both belong to later stages.

## Next

H03 paused on 2026-12-20 at 23:25 UTC, during S8. S2, S3, S5 (the owner still confirms that the setting was removed in the trial pod),
S6 (owner's PR) and S7 have results in stage-2/tasks.md.

| Who | Task | Notes |
|---|---|---|
| Owner | Say whether the push "rudi: no review of mmalyska/agent-platform-scratch#23" arrived (due about 00:01 UTC) and how many | Then turn `review-missing` on again in Hub |
| Owner | Confirm S5: the attribution setting was removed in the **trial pod** before the chat | |
| Agent | S8 from the log: `kubectl -n agent-workspaces logs deploy/ws-mmalyska-agent-rudi -c review-watch` (lost if the pod restarts; the state file `~/.local/state/review-watch/state.json` then still shows `pushed: true`). Close scratch #23 | |
| Owner | **S4**: in the rudi pod `paseo hub permissions revoke hub.execute`, 15 minutes, then `grant` | Expected: one push within 10 minutes, one when it is back |
| Agent | **T10**: results, and the plan for stage 3 | Also: the owner asked whether `review-watch`'s times (10/25/40 minutes) could be shorter, as settings; reviews took under a minute. And whether Alertmanager should carry these alerts (first move alerts from Discord to ntfy) |

The owner's test script (`test-pr.sh` on the laptop): opens an unsigned one-line PR as `mmalyska` in the scratch repository and restarts
the rudi pod 20 seconds later. A restart before the review starts only delays it: the deployment is `Recreate` and Hub keeps the event.

PRs of the approved plan are opened without asking. Every merge is the owner's. Solo, in dev-workspace (D6).

## What to know before starting

**Accounts and access**

- dev-workspace acts as `agent-rosie`. It cannot change repository settings, and cannot push to `talos-jetson-orin`.
- It has no `exec` into the agent pods or Hub. Steps there are the owner's, over SSH. Give exact commands, and ask for the output.
- `paseo` over SSH in an agent pod needs `export PASEO_HOST=127.0.0.1:6767`. Never follow its advice to run `paseo daemon start`.
- **New secrets go into the Bitwarden project of the cluster.** In stage 1 they first landed in the project of dev-workspace, which the cluster
  cannot read (404), and where every agent here could. Say it each time.
- A new secret of an existing workspace takes two PRs in home-ops: the ID in `allowedBwsRefs` first.
- home-ops has Argo CD without pruning: something removed or renamed in git stays in the cluster until the owner deletes it. Compare the rendered
  objects before and after.

**For T01 to T05**

- Hermes holds no copy of the denylist: changing `.agents/policy/hermes-merge-policy.md` deploys nothing. Its digest-only exception for
  github-workflows has to end.
- In `CODEOWNERS` the last matching line wins. The scratch repository has a working example, tried with R14.
- GitHub's check for a branch: `gh api "repos/mmalyska/<repo>/codeowners/errors?ref=<branch>"`.
- home-ops has a folder with a typing error in its name, `cluster/apps/system/envoy-gateweay`. The pattern must have it too.

**For T06 to T08**

- The start of the orchestrator's, sub-agents' and reviewer's rules is `AGENTS.md` in the scratch repository.
- A query that finds missing reviews, tried on 2026-12-20 (cost: 1 point). A review counts if its commit is `headRefOid`:

  ```graphql
  query($q: String!) {
    search(query: $q, type: ISSUE, first: 50) {
      nodes { ... on PullRequest {
        number isDraft headRefOid author { login } repository { nameWithOwner }
        reviews(last: 20, author: "rudi-the-brain") { nodes { submittedAt state commit { oid } } }
      } }
    }
  }
  ```

  with `q` = `repo:<owner>/<name> is:pr is:open draft:false`.
- Starting a run over `webhook.received` is read in Hub's documentation (`public-docs/hub/triggers/webhooks.md`), **not tried**.
- Hub matches `from_users` against who caused the event, not the PR's author. So nothing that rudi does on GitHub starts a review.
- Both pods use one start script through a YAML anchor, so a change restarts both. Let the start push name its pod in T08, which restarts them
  anyway.

**Hub and Paseo, learned in the trial**

- A 401 or 403 makes the daemon give up for good (`revoked` in `paseo hub status`). How to connect it again: home-ops
  `docs/src/k8s/paseo-hub.md`, "Restarts". It gets a new identity, so every trigger must be saved again.
- The gateway answered such a 403 by itself while Hub restarted. Fixed with home-ops #6817. When Envoy Gateway is updated, check that both
  policies `*-websocket-upgrade` are still `Programmed`, and whether their issue 9452 is solved.
- Hub does not repeat a failed run. The off switch (`hub.execute`) pauses: waiting events start when it is back, up to 30 minutes later.
- GitHub shows the list "Subscribe to events" only while the App's webhook is active.
- Paseo has no setting for the number of sub-agents. The orchestrator exceeded its limit of two once.

**Working here**

- Claude Code's auto mode refuses some steps around identity, tokens and agents without prompts ("Undermining Oversight"). In stage 1: running
  Hub's parser over the triggers, and downloading an Envoy binary. Do what is possible without it, say what was not checked, and leave the
  permission to the owner.
- No Paseo, Hub or other agent server in dev-workspace (memory).
- A Terraform PR of home-ops is applied only after its run is confirmed in HCP Terraform. That needs the owner's consent each time.

## Open ends

- **The trial's PRs** #4 to #15 in the scratch repository stay open and unmerged: the results link to them. T09 of stage 2 closes them. Do not
  delete the repository or its branches.
- **R8, second half,** was not run: a comment with orders by an account that is none of the three.
- **Claude's usage for one plan** is unknown. S7 measures it, with nothing else running.
- The attribution setting was set by hand in the trial pod's home. T06 and T07 bring it into the image.

## Sources

| Fact | Where |
|---|---|
| Triggers, YAML reference, daemons, security, API | `getpaseo/paseo` at v0.21.5, `public-docs/hub/**` |
| What the trigger parser accepts | `getpaseo/hub` at v0.12.0, `src/triggers/configuration/` |
| How a daemon connects, retries and gives up | `getpaseo/paseo`, `packages/server/src/server/hub/relationship-controller.ts` and `relationship-remote.ts` |
| Why Hub refuses a daemon | `getpaseo/hub`, `src/daemons/registry.ts` |
| Sub-agents, worktrees, heartbeats | `getpaseo/paseo`, `public-docs/orchestration*.md`, `mcp.md` |

## Later, already decided

- Stage 3: the gate script, triggers for real repositories, rudi reports "would approve". Its plan is T10 of stage 2.
- After stage 2, with a plan of its own: interactive work moves from dev-workspace to Paseo, and dev-workspace is removed. The fallback is the
  local devcontainer on the owner's laptop. Before that: another way for SSH to the agent pods, and a check of its volumes for work that was
  never pushed.
