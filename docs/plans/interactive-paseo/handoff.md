# Handoff: interactive work in Paseo

Updated 2026-12-26. Replace outdated text here instead of adding to it.

## Where it stands

- The [plan](plan.md) is approved (#54). T01 (home-ops #6849), H02 (I1 to I7, I10, I11) and T02 (dotfiles #46, #55) are complete, all 2026-12-21.
- **Now: two weeks of use, until about 2027-01-04** (I9: no out-of-memory kill; the highest memory use of both containers). Then T03 and T04.
- The state branch is `docs/interactive-paseo-state` (renamed from `docs/interactive-paseo-use`, 2026-12-22, by the rule of agent-platform #57). T03's PR merges it in and carries it.

## Since T02

- **The trial pod's Paseo as a second host:** the owner's web UI on `paseo-dev` could not add `paseo-trial` ("Transport closed (code 1006)": the trial daemon refused the origin). home-ops #6850 (merged 2026-12-22) sets `PASEO_CORS_ORIGINS` on the trial daemon to `paseo-dev`'s origin, one way only. That host list lives in the browser, so each device adds it on its own.
- **Decided 2026-12-22 (owner): option A, both pods stay** (`idea.md`, Decisions). dev-workspace keeps the interactive work and its rights; the trial pod keeps the unattended agents. One place to work is the web UI of `paseo-dev`, which already lists `paseo-trial` (home-ops #6850). Not chosen: B, one pod with everything (unattended agents would get Argo CD sync, Terraform, exec), and C, one pod with fewer rights (sync and Terraform on the laptop). The owner can change it later.
- **The trial daemon is a destination host of `paseo-dev` (2026-12-26, owner).** The owner ran `paseo host add` against dev-workspace's daemon
  with the gateway address `wss://paseo-trial.<private domain>/ws` and the trial's Paseo password (label `trial`). The in-cluster Service does not work:
  `agent-workspaces` lets only the gateway in, and the trial daemon accepts only its gateway name (`PASEO_HOSTNAMES`). No home-ops change was needed.
  The registration lives in `~/.paseo/hosts.json` on dev-workspace's home volume and survives restarts; `list_workspaces` on the trial's `serverId`
  answered. So a chat in `paseo-dev`, opened in the browser or on the phone, can start the orchestrator in the trial pod and talk to it
  (`list_hosts`, then `create_agent` and `send_agent_prompt` with that `serverId`). One connection is enough now.
  The owner accepted the cost: every agent in dev-workspace can drive agents in the trial pod, which can also restart and scale in `rook-ceph`, and
  the trial password sits in `hosts.json`. This changes the one-way rule of home-ops #6850 at the daemon level. To undo: `paseo host rm <registration-id>`.
  If the host shows `authentication_failed`, the trial password changed: `paseo host update` or add it again. The CLI in a Paseo chat needs
  `env -u PASEO_HOME paseo --host 127.0.0.1:6767 host ls`, since the chat sets both `PASEO_HOME` and `PASEO_HOST`.
- **dev-workspace still runs the old image** (`sha256:6c0c108b…`). The new one (`sha256:489fb30e…`, containers #868) carries `MISE_GO_SET_GOBIN=false` (containers #867): until it is in, the first home-ops commit after a pod restart needs `env -u GOBIN MISE_GO_SET_GOBIN=false git commit …`. Its digest change restarts this pod; that restart can serve as I8 if a disposable chat runs meanwhile.
- dotfiles: `bash tests/ai/run.sh` has four installer FAILs in this image that `main` has too (CI is green); not looked into.

## The first sync

The first automated sync (19:45:19) ran from a copy of the app without the `cluster-secrets` plugin, because the merge brought the plugin and the manifests together: the
HTTPRoute was refused (`<secret:private-domain>` is not a host name) and the Paseo container got the placeholder in its variables. Argo CD started a new sync from the current
spec by itself at 19:48:17, with the plugin; it succeeded and restarted the pod once more. Nobody had to step in. A later change that adds the plugin to an app together with
`<secret:...>` tokens can do the same: expect one failed sync and a second restart.

## After the merge

1. Done 2026-12-21 19:49 (Synced and Healthy on `fd5ef76`, 2/2 ready, "daemon started", route Accepted with a real host name, no placeholder left). Agent, read-only: `kubectl -n argocd get application dev-workspace` is Synced and Healthy; the pod in the namespace `dev-workspace` has two ready containers;
   `kubectl -n dev-workspace logs deploy/ws-dev-workspace -c paseo` shows "daemon started" without a missing token; the HTTPRoute is accepted.
2. Done 2026-12-21: H02 (projects, profiles, I1 to I7, I10, I11).
3. Done 2026-12-21: T02, dotfiles #46 and #55.
4. Two weeks of use (I9: the highest memory use of both containers), then T03 and T04.

If the pod does not come back: `kubectl -n dev-workspace describe pod` from the laptop's devcontainer. `Pending` means that no node has 7.5 GiB free (only `mc1` and `mc3` had, on
2026-12-21). Reverting #6849 on GitHub brings the old pod back.

## What to know

- The app dev-workspace now uses the `cluster-secrets` plugin of Argo CD. The plan did not name that; the address needs the private domain.
- The Paseo container restarts every 30 s until `PASEO_PASSWORD` is in the Secret `dev-workspace-env`. That is meant to be so.
- It does not start before sshd answers, since the tokens come from there: after five minutes it exits and tries again. A single missing token does not stop it; the start
  push names it.

## Open elsewhere

- Merge policy, stage 3: H03 (the alerts plan of home-ops, `.plans/alerts-ntfy`, carried out in the trial pod; the owner's H01 there comes first), then T08. G7 has passed with #6849 (recorded on this
  branch). [Its handoff](../merge-policy/handoff.md).
- s3-bucket-cleaner: containers #866 is merged. home-ops has to take the digest `sha256:af74f7de…` (Renovate, #6805). The nightly run then logs "objects found".
