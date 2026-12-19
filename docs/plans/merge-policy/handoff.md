# Handoff: governance and merge policy

State of the work on [plan.md](plan.md) (tasks in [tasks.md](tasks.md)). Updated 2026-12-19, end of session 8.

## Where it stands

**The plan for stage 1 is approved** (PR #33 merged 2026-12-18, with D1–D6 as recommended). Session 8 opened the PRs of the
two tasks that need nothing from the owner; both wait for the owner's merge. Nothing else exists yet: no Hub, no rudi pod, no
scratch repository. The GitHub App `mmalyska-paseo-hub` exists but is empty.

| Task | PR | State |
|---|---|---|
| T01, dotfiles: remote workspace commits as `agent-rosie` | dotfiles #42 | Open, CI green (Linux, macOS, Windows). Merged **with H01**, not before |
| T02, home-ops PR A: firewall for the hook host | home-ops #6800 | Open, all checks green. HCP Terraform plan: 0 to add, 1 to change, 0 to destroy |

Read in this order: "Target setup" in [idea.md](../../idea.md), "How work flows" in [spec.md](spec.md), [plan.md](plan.md),
[tasks.md](tasks.md).

## Next

| Who | Task | Notes |
|---|---|---|
| Owner | **Merge #6800** (T02) | Checked on 2026-12-19 with a plan from dev-workspace: the one change is `cloudflare_ruleset.zone_level_custom_waf`, only its first two rules' expressions and descriptions. Merging applies at Cloudflare; safe now, `paseo-hub-hook` has no route until T06 |
| Owner | **H01**, dev-workspace gets rosie's token | Ready: T01's PR is open. Merge dotfiles #42 in step 5, and home-ops #6788 for the restart in step 6. Ends every session in dev-workspace |
| Owner | **H02**, five secrets and the App's settings | Afterwards send the five Bitwarden IDs, the App ID and the client ID. T03 and T04 wait for them |
| Owner | **H03**, create the scratch repository | T05 waits for it |
| Agent | After H01: the check of H01 | `gh api user -q .login` prints `agent-rosie`; a pushed commit has the reason `valid`; `/workspaces/AGENTS.md` names `agent-rosie` |
| Agent | **T03, T04** after H02; **T05** after H03 | Grade strong. T06 only after #6800 is applied and H05 is done |

These PRs are covered by the approved plan, so they are opened without asking. Every merge is the owner's.

**Keep home-ops #6788 open until H01.** It updates the image of dev-workspace, so merging it restarts the pod. H01 needs a
restart anyway.

## Found in session 8

- **How the PRs were made:** the session ran in a Paseo daemon outside dev-workspace. A Claude chat orchestrated; each task
  went to a Codex sub-agent (`gpt-6.2-sol`, thinking medium, mode `full-access`, the owner's choice for standard grade) in a
  Paseo worktree of its own (`create_workspace`, isolation `worktree`, branch-off `origin/main`). Both finished alone; the
  orchestrator checked each diff. This is close to what test R1 expects of the orchestrator.
- **Claude Code's auto mode refused to start the T01 sub-agent** ("Undermining Oversight": a full-access agent changing the git
  identity and the token text). The owner allowed it. Expect the same for tasks that touch identity, tokens or permissions;
  ask the owner, do not work around it.
- **Agents cannot read HCP Terraform runs.** GitHub shows only the status line and the link; the run page and log need a
  Terraform Cloud token, and this pod has none (`TF_TOKEN_app_terraform_io` unset, no `credentials.tfrc.json`). The owner
  uploads the log, or later puts a read-only team token (read runs only) into the pod's secrets. T03, T04 and T06 will hit
  this again when they touch Terraform.
- **The first plan of #6800 errored outside the PR:** the Bitwarden provider got `invalid_client`, so `bw_access_token` in the
  Terraform Cloud workspace `Cloudflare` had expired or been revoked (the last good run was 2026-12-07). The owner replaced it
  on 2026-12-18 and the plan passed. A plan error with "0 to change" before it is not a plan of the PR.
- **dotfiles' `tests/ai/run.sh` checks that it leaves the home directory alone.** In a home that changes meanwhile (a running
  Paseo daemon), run it with a temporary `HOME`; CI is the reference.
- **T01's text says a classic token** for rosie, as H01 step 1 does.

## What to know before starting

- **Before H01, dev-workspace still acts as `mmalyska`,** an admin who may bypass rulesets. After it, as `agent-rosie`: a PR
  needs an approval by the owner or rudi, and repository settings are out of reach. First thing in the first session after
  H01: the check in the task.
- **After H01 read `/workspaces/AGENTS.md` again.** T01 changes its text about the token and the signing key.
- **Order of the home-ops PRs:** A, B and C in any order; D (public route) only when A is applied and H05 is done.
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
