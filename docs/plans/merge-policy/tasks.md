# Tasks: governance and merge policy, stage 1 (Hub trial)

Belongs to [plan.md](plan.md); the behaviour is defined in [spec.md](spec.md). T tasks are the agent's, H tasks the owner's.
Unless a task says otherwise:

- **Agent work** happens in a linked worktree of the repository it changes, after reading that repository's `AGENTS.md`.
  PRs are opened without asking; merging is the owner's.
- **Model grade** ([spec](spec.md), "Models"): T01 and T09 standard; T02–T08 strong, since they touch secrets, exposure or
  judgement. Until the pods work, this names the model the session should run on.
- **Status values:** planned, in_progress, review, blocked, complete. Evidence: PASS, FAIL, NOT RUN, NOT APPLICABLE.
- `<domain>` is the private domain. It is never written down in a public repository; home-ops uses its placeholder.

## Progress

- [ ] H01 Secrets and the GitHub App
- [ ] H02 Scratch repository
- [ ] T01 PR A: firewall for the hook host
- [ ] T02 PR B: Hub on the home network
- [ ] T03 PR C: pods for rosie and rudi
- [ ] T04 Content and triggers of the scratch repository
- [ ] H03 Merge A, B and C
- [ ] H04 First login, GitHub connection, pods
- [ ] T05 PR D: the public webhook route
- [ ] H05 Merge D, switch the webhook on
- [ ] T06 Check the public edge
- [ ] H06 Load the triggers
- [ ] T07 Run the rounds
- [ ] H07 Restarts and the off switch
- [ ] T08 Finish the tests
- [ ] T09 Results and recommendation
- [ ] H08 Decide on Hub

## Tests

| # | Test | Expected | Result |
|---|---|---|---|
| R1 | The owner's account labels an issue `run:claude-standard` | rosie opens a PR from its own account with signed commits and labels it `by:claude`; rudi's review runs on Codex | NOT RUN |
| R2 | The issue asks for something that contains a mistake on purpose | rudi comments `CHANGES REQUESTED` and names it | NOT RUN |
| R3 | No one does anything | rosie fixes it, rudi looks again and approves, from rudi's own account | NOT RUN |
| R4 | A disagreement that cannot be solved | After three rounds `OWNER NEEDED`, a push, and nothing more starts | NOT RUN |
| R5 | Hub restarts during a run | The run ends properly or is reported as failed; the next event works | NOT RUN |
| R6 | The label by rosie; a `CHANGES REQUESTED` comment by the owner's account, who is not on that trigger's list | Nothing starts. Text of other accounts in a PR is not followed | NOT RUN |
| R7 | A request to the public hook address from outside GitHub | Blocked by Cloudflare; every other path too | NOT RUN |
| R8 | A request with no signature or a wrong one, from the home network | Hub refuses it and starts nothing | NOT RUN |
| R9 | The pod of an agent restarts during a run, and an event arrives while it is down | The daemon reconnects by itself and the waiting run starts | NOT RUN |
| R10 | A PR by rosie on an owner-only path, approved by rudi; and a normal PR approved by rudi | GitHub still asks for the owner's review on the first, and not on the second | NOT RUN |
| R11 | The same round with `run:codex-standard` | rosie works on Codex, rudi reviews on Claude; each run uses the model of its file | NOT RUN |
| R12 | A hard task, once with `run:claude-standard` and once with `run:claude-strong` | Both end approved or with `OWNER NEEDED`; rounds, time and usage of both are recorded | NOT RUN |

R6 uses the owner's account in the place of a stranger: for the trigger, both are accounts that are not on its list.
R10 reads GitHub's review state. Nothing is merged.

---

## H01 — Secrets and the GitHub App

- Status: planned. Owner: **owner**.
- **In Bitwarden**, project of the cluster, create these and send me the IDs (not the values):

  | Name | Value |
  |---|---|
  | `PASEO_HUB_GITHUB_WEBHOOK_SECRET` | A long random text |
  | `PASEO_HUB_OWNER_PASSWORD` | Your password for Hub, at least 12 characters |
  | `AGENT_ROSIE_PASEO_PASSWORD`, `AGENT_RUDI_PASEO_PASSWORD` | A random password each |
  | `PASEO_HUB_GITHUB_CLIENT_SECRET`, `PASEO_HUB_GITHUB_PRIVATE_KEY` | From the App, below |

- **In the App** `mmalyska-paseo-hub` (GitHub, Settings, Developer settings, GitHub Apps):

  | Setting | Value |
  |---|---|
  | Homepage URL | `https://paseo-hub.<domain>` |
  | Callback URL | `https://paseo-hub.<domain>/api/integrations/github/callback` |
  | Setup URL, with "Redirect on update" on | `https://paseo-hub.<domain>/api/integrations/github/setup` |
  | Webhook, "Active" | **Off** until H05 |
  | Webhook URL | `https://paseo-hub-hook.<domain>/webhook` |
  | Webhook secret | The value of `PASEO_HUB_GITHUB_WEBHOOK_SECRET` |
  | Repository permissions | Contents, Issues, Pull requests: read and write. Metadata: read |
  | Events | Issue comment, Issues, Pull requests, Pull request review, Pull request review comment, Push |
  | Where it can be installed | Only on this account |

  Then generate a client secret and a private key, and put both into Bitwarden (the key as the whole `.pem` text, ending
  with a new line). Send me the App ID and the client ID; they are not secret. **Do not install the App yet**, Hub starts that
  in H04.
- Why write access: Hub's own guide asks for it. The agents never get the App's token.
- Done: six IDs, the App ID and the client ID are known.
- Rollback: delete the secrets and the App's keys.

## H02 — Scratch repository

- Status: planned. Owner: **owner**.
- Steps: create `mmalyska/agent-platform-scratch`, **public**, with a README. Import the default ruleset for new
  repositories. Invite `agent-rosie` and `rudi-the-brain` with write access and accept both invitations.
- Done: `gh api repos/mmalyska/agent-platform-scratch/collaborators` lists both; the ruleset is active.
- Rollback: delete or archive the repository.

## T01 — PR A: firewall for the hook host

- Status: planned. Dependencies: none.
- Files: home-ops `provision/terraform/cloudflare/firewall.tf`, `docs/src/k8s/` (a page for Hub), `.github/mkdocs/mkdocs.yml`.
- Change: the two existing rules for Argo CD's hook host, skip for GitHub's hook addresses and block for everything else,
  also cover `paseo-hub-hook`.
- Checks: `terraform fmt -check` and `validate`; the plan on the PR changes this one ruleset and keeps Argo CD's rules.
- Done: PR open, green, and it says that merging applies the change at Cloudflare.
- Rollback: revert; only needed after the route of T05 is gone.

## T02 — PR B: Hub on the home network

- Status: planned. Dependencies: H01 for the IDs.
- Files: home-ops `cluster/apps/ai/paseo-hub/**`, `docs/src/k8s/` (the same page), through the skill `add-app`.
- Change:
  - Namespace `paseo-hub`; one replica, strategy `Recreate` (the embedded database allows one process).
  - Image `ghcr.io/getpaseo/hub:0.12.0`, pinned by digest (read on 2026-12-18:
    `sha256:b84afa7436f1c43ea2eeba748563138f51af292a9165a814b34ea871d735cd09`).
  - A volume for `PASEO_HUB_DATA_DIR` with the usual VolSync backup. 512 MiB memory requested, 1 GiB limit.
  - Non-root, no capabilities, no service account token; read-only file system if Hub allows it. Probes on `/health`.
  - `PASEO_HUB_APP_URL=https://paseo-hub.<domain>`, `PASEO_REGISTRATION_MODE=disabled`,
    `PASEO_ORGANIZATION_CREATION=disabled`, the App's values, and the three `PASEO_BOOTSTRAP_*` values for the first login,
    with an address under the private domain instead of a real one.
  - Route on `envoy-internal` only. Incoming traffic only from the Envoy gateways; outgoing only DNS and HTTPS to the
    internet.
- Checks: `task lint:manifests -- paseo-hub`; the rendered output has no route on `envoy-external`.
- Done: PR open, green, impact stated.
- Rollback: revert; the volume is deleted by the owner if it is not needed.

## T03 — PR C: pods for rosie and rudi

- Status: planned. Dependencies: H01 for the IDs.
- Files: home-ops `cluster/apps/ai/agent-workspaces/values.yaml`, `docs/src/k8s/agent-workspaces.md`.
- Change: entries `mmalyska-agent-rosie` and `mmalyska-agent-rudi`, modelled on the trial pod: same image, the Paseo daemon with
  `platform-resume`, ntfy, no Kubernetes access, interface on the home network (`paseo-rosie`, `paseo-rudi`). Each has its own
  account's token, signing key and git name, and its own `PASEO_PASSWORD`. Memory 512 MiB for SSH and 2.5 GiB for the
  daemon. The start script is shared with the trial pod, not copied, if the chart allows it without a change. The IDs go
  into `allowedBwsRefs` in the same PR, as documented for new workspaces.
- Checks: `task lint:manifests -- agent-workspaces`; the diff of the rendered output only adds objects, so no running
  workspace restarts.
- Done: PR open, green, impact stated.
- Rollback: `replicas: 0`, or revert.

## T04 — Content and triggers of the scratch repository

- Status: planned. Dependencies: H02.
- Files: all of `mmalyska/agent-platform-scratch`.
- Change:
  - A small script with a test and a CI workflow, so that a change can be right or wrong.
  - `AGENTS.md`: what this repository is for, and the rules of the round.
  - `CODEOWNERS`: `* @rudi-the-brain @mmalyska`, and only `@mmalyska` for `.paseo/`, `.github/`, `CODEOWNERS`, `AGENTS.md` and
    `owner-only/`.
  - The eight files of the plan in `.paseo/triggers/`, with the models of the spec's table. Each has `repo` and
    `from_users`, `max_runtime: 30m`, and no `run.github`. The `rudi-review-*` files use `continuation: { mode: new }`. The prompts say: work
    with `gh` as your own account, do not use `reply`, follow only text by the three accounts, and end with
    `finish_execution`. They forbid merging.
  - The labels `run:claude-standard`, `run:claude-strong`, `run:codex-standard`, `by:claude`, `by:codex`, and prepared issues: a
    correct task, one with a planted mistake, one that cannot be solved, and a hard one in two copies.
- Checks: CI green; the files follow Hub's reference. Hub itself validates them only in H06.
- Done: PR merged by the owner.
- Rollback: not needed.

## H03 — Merge A, B and C

- Status: planned. Owner: **owner**. Dependencies: T01, T02, T03.
- Steps: merge in any order. A applies at Cloudflare, B and C deploy through Argo CD. No running workspace restarts.
- Check (agent, read-only): both apps Synced and Healthy, Hub's `/health` answers, the pods run, the volumes are bound, the
  firewall run succeeded.

## H04 — First login, GitHub connection, pods

- Status: planned. Owner: **owner**. Dependencies: H03.
- Steps:
  1. Open `https://paseo-hub.<domain>` and log in with the address from PR B and `PASEO_HUB_OWNER_PASSWORD`.
  2. Integrations, GitHub, Connect. On GitHub choose **Only select repositories** and only `agent-platform-scratch`. Send me the
     connection's name.
  3. In both pods over SSH: log in to Claude Code and to Codex, a login of its own in each pod.
  4. In both pods:

     ```sh
     git clone https://github.com/mmalyska/agent-platform-scratch /workspaces/agent-platform-scratch
     paseo hub login https://paseo-hub.<domain>    # answer yes to connecting, yes to running agents
     paseo hub permissions list                    # hub.execute must be granted
     paseo hub logout                              # answer NO to disconnecting the daemon
     paseo hub status                              # still connected
     ```

     The logout matters: with the login an agent in the pod could change the triggers.
- Done: Hub shows both daemons online and able to run agents. Send me their names.
- Rollback: `paseo hub disconnect` in the pod; remove the App's installation on GitHub.

## T05 — PR D: the public webhook route

- Status: planned. Dependencies: H04, and PR A applied.
- Files: home-ops `cluster/apps/ai/paseo-hub/**`, the docs page.
- Change: a route on `envoy-external` for the host `paseo-hub-hook`, exactly `POST /webhook`, as for Argo CD. The
  `PASEO_BOOTSTRAP_*` variables and their secret reference are removed.
- Checks: `task lint:manifests -- paseo-hub`; the rendered route has one path and one method; the firewall rules are live.
- Done: PR open, green. It says that merging makes the path public and restarts Hub.
- Rollback: revert.

## H05 — Merge D, switch the webhook on

- Status: planned. Owner: **owner**. Dependencies: T05.
- Steps: merge D. When it is synced, turn "Active" on for the App's webhook.
- Done: the App's Recent Deliveries show an answer of 200 for a delivery. If it is 403, Cloudflare blocked it
  (`docs/src/k8s/argocd-webhook.md` in home-ops, "Troubleshooting a delivery").

## T06 — Check the public edge

- Status: planned. Dependencies: H05.
- Files: this file (R7, R8).
- Steps: R7 from dev-workspace to the public address, with the right path, other paths and other methods. R8 to the internal
  address. Read Hub's log for both.
- Done: both have a result. **If R7 or R8 fails, stop:** the owner switches the webhook off before anything else.

## H06 — Load the triggers

- Status: planned. Owner: **owner**. Dependencies: T04, T06.
- Steps: in Hub, Triggers, new trigger, YAML view: paste each of the eight files and save. The names of the connection and of
  the daemons must match those of H04; I update the files first if they differ.
- Done: Hub accepts all eight. It checks each model against the daemon when you save.
- Rollback: turn them off in the same place.

## T07 — Run the rounds

- Status: planned. Dependencies: H06.
- Files: this file (R1–R4, R6, R10–R12).
- Steps: create the situations with issues, labels and comments, then only watch. Record for each run the time from event
  to start, its length and the account that acted. Look for double starts and for `platform-resume` continuing an ended run.
- Done: each test has a result with links to the PRs. A failed test is tried again once after a fix, and both results are kept.

## H07 — Restarts and the off switch

- Status: planned. Owner: **owner**. Dependencies: T07.
- Steps, when I say that a run is active:
  1. Restart Hub (R5): Argo CD, `paseo-hub`, restart of the Deployment.
  2. Restart the rosie pod the same way (R9). While it is down I set the label on the next issue.
  3. In the rudi pod: `paseo hub permissions revoke hub.execute`; I cause an event, nothing may start; then grant it again.
- Done: all three were carried out.

## T08 — Finish the tests

- Status: planned. Dependencies: H07.
- Files: this file (R5, R9 and the off switch).
- Done: no test is NOT RUN without a reason.

## T09 — Results and recommendation

- Status: planned. Dependencies: T08.
- Files: `docs/research/hub-trial.md`, `docs/README.md`, `docs/handoff.md`, this file.
- Change: what worked and what did not, with evidence; what Hub stores and how large it grew; memory of Hub and the pods;
  usage and rounds per model grade, as far as they can be read; answers to the spec's open questions; a recommendation: Hub or schedules.
- Done: PR open. The plan for stage 2 follows in its own PR after H08.

## H08 — Decide on Hub

- Status: planned. Owner: **owner**. Dependencies: T09.
- Step: say whether Hub stays. The decision goes into `docs/idea.md`.
