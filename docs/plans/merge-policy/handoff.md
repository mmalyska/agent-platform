# Handoff: governance and merge policy

State of the work on [plan.md](plan.md) (tasks in [tasks.md](tasks.md)). Updated 2026-12-19, session 10.

## Where it stands

**The plan for stage 1 is approved** (PR #33 merged 2026-12-18, with D1–D6 as recommended). T01 and T02
are complete, H01 is in progress. Nothing else exists yet: no Hub, no rudi pod, no scratch repository. The GitHub App
`mmalyska-paseo-hub` exists but is empty.

| Task | PR | State |
|---|---|---|
| T01, dotfiles: remote workspace commits as `agent-rosie` | dotfiles #42 | Merged 2026-12-19, active in dev-workspace |
| T02, home-ops PR A: firewall for the hook host | home-ops #6800 | Merged and applied 2026-12-19; a fresh plan shows no changes |
| H01, dev-workspace uses rosie's existing token and key | dotfiles #44, home-ops #6809 | Merged 2026-12-19, pod restarted, git identity applied. Left: the owner revokes the old token |
| H02, secrets and the App | none | Done 2026-12-19. The Bitwarden IDs are in the two PRs below |
| T03, PR B: Hub | home-ops #6814 | Merged 2026-12-19, waits for its secrets |
| T04, PR C: the rudi pod | home-ops #6815 | Merged 2026-12-19, waits for its secret |
| H03, scratch repository | none | Done 2026-12-19 |
| T05, its content | agent-platform-scratch #1 | Open |

Read in this order: "Target setup" in [idea.md](../../idea.md), "How work flows" in [spec.md](spec.md), [plan.md](plan.md),
[tasks.md](tasks.md).

## Next

| Who | Task | Notes |
|---|---|---|
| Owner | **H01**, last step | The check passed on 2026-12-19: revoke the old token and delete `SSH_SIGNING_KEY` from the Bitwarden project of dev-workspace. Then tick H01 |
| Owner | **H04**, move the five new secrets | From the Bitwarden project of dev-workspace to that of the cluster; none may stay, or agents in dev-workspace can read them |
| Agent | Check of **H04** once the secrets are moved | T06 only after H05 |

These PRs are covered by the approved plan, so they are opened without asking. Every merge is the owner's.

**HCP Terraform has auto-apply off:** after the merge of a Terraform PR its run waits until it is confirmed, which needs the
owner's consent each time. The commit status is green meanwhile. dev-workspace can plan and read runs with its `TERRAFORM_TOKEN`.

**home-ops #6807** (merged): sub-agents may commit, push and open PRs for tasks of an approved plan. Several writers at the same
time still need the owner's explicit request there.

## Found in session 8

- **How the PRs were made:** the session ran in a Paseo daemon outside dev-workspace. A Claude chat orchestrated; each task
  went to a Codex sub-agent (`gpt-6.2-sol`, thinking medium, mode `full-access`, the owner's choice for standard grade) in a
  Paseo worktree of its own (`create_workspace`, isolation `worktree`, branch-off `origin/main`). Both finished alone; the
  orchestrator checked each diff. This is close to what test R1 expects of the orchestrator.
- **Claude Code's auto mode refused to start the T01 sub-agent** ("Undermining Oversight": a full-access agent changing the git
  identity and the token text). The owner allowed it. Expect the same for tasks that touch identity, tokens or permissions;
  ask the owner, do not work around it.
- **Agents in the Paseo pod cannot read HCP Terraform runs.** GitHub shows only the status line and the link; the run page and log need a
  Terraform Cloud token, and this pod has none (`TF_TOKEN_app_terraform_io` unset, no `credentials.tfrc.json`). The owner
  uploads the log, or later puts a read-only team token (read runs only) into the pod's secrets. T03, T04 and T06 will hit
  this again when they touch Terraform.
- **The first plan of #6800 errored outside the PR:** the Bitwarden provider got `invalid_client`, so `bw_access_token` in the
  Terraform Cloud workspace `Cloudflare` had expired or been revoked (the last good run was 2026-12-07). The owner replaced it
  on 2026-12-18 and the plan passed. A plan error with "0 to change" before it is not a plan of the PR.
- **dotfiles' `tests/ai/run.sh` checks that it leaves the home directory alone.** In a home that changes meanwhile (a running
  Paseo daemon), run it with a temporary `HOME`; CI is the reference.

## What to know before starting

- **Hub's first start is the open risk of #6814:** as user 1000 with a read-only file system, which only its source supports so far.
  If it fails, read the pod's log first; `/data/hub` and `/tmp` are the only writable places.
- **The "daemon started" push does not name the pod,** and the script is shared, so naming it restarts the trial pod. Do that
  together with another change of that pod.
- **dev-workspace acts as `agent-rosie`** since 2026-12-19: a PR needs an approval by the owner or rudi, and repository settings are
  out of reach. It cannot push to `talos-jetson-orin` (no invitation yet).
- **Order of the home-ops PRs:** B and C in any order (A is applied); D (public route) only when H05 is done.
- **A new secret for a workspace that already exists takes two PRs** in home-ops, the allowlist first. The rudi pod is new, so one
  PR is enough.
- **No Paseo or Hub in dev-workspace** (memory). What only a running Hub can show is found out after H04.
- **After a merge:** archive the Paseo workspace of its task (`archive_workspace`); it removes the worktree. Then delete the
  branch if GitHub did not.

## Where the facts come from

Nothing was tried; the clones used were temporary. Read them again when needed:

| Fact | Source |
|---|---|
| Self-hosting, GitHub App, triggers, daemons, security of Hub | `getpaseo/paseo`, `public-docs/hub/**` at v0.21.5 |
| Permissions and events of the App | `getpaseo/hub`, `src/provider-applications/guides.ts` |
| Upgrade notes, variables | `getpaseo/hub`, `CHANGELOG.md` (0.12.0) and `.env.example` |
| Sub-agents, heartbeat, profiles | `getpaseo/paseo`, `public-docs/orchestration*.md`, `mcp.md`, `agent-profiles.md` |
| Pattern for the webhook route and firewall | home-ops `docs/src/k8s/argocd-webhook.md`, `cluster/apps/core/argocd/resources/webhook-httproute.yaml` |
| Pattern for the rudi pod | home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, entry `mmalyska-agent-trial` |

Details that cost time to find:

- Hub's socket for daemons is `/api/daemons/socket`, its health check `/health`, its port 3000.
- Its image has no user of its own (it would run as root) and starts through `npm start`, which is `node dist/index.js`. T03 has
  to try a normal user, a writable data directory and a writable home.
- Version 0.12.0 locks its data directory with a kernel lock: one process, glibc, strategy `Recreate`.
- Label filters: `label` for the event "label added", `labels` for labels the PR already has.
- The main branch of Hub has steps `wait_ci` and `merge_pr`, not in 0.12.0. They would act as the App, which the plan rules out.

## Later, already decided

- Interactive work moves from dev-workspace to Paseo after stage 2, with a plan of its own. dev-workspace is then removed; the
  fallback is the local devcontainer on the owner's laptop. Before that: another way for SSH to the agent pods, which now goes
  through dev-workspace, and a check of its volumes for unpushed work.
- Still open: one pod for chats and plans, or two. The memory seen in the trial helps to decide.
