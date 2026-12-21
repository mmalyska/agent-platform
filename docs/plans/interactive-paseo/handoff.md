# Handoff: interactive work in Paseo

Updated 2026-12-21. Replace outdated text here instead of adding to it.

## Where it stands

- The [plan](plan.md) is approved (agent-platform #54, D1 to D8). H01 is done.
- **T01 is home-ops #6849, merged 2026-12-21 19:45 UTC.** Step 1 of "After the merge" passed at 19:49. H02 is complete: I1 to I7, I10 and I11 passed. **T02 is in review:** dotfiles #46 and this branch's PR (it carries the plan's state). After both merge: `chezmoi apply` in the workspace rewrites `/workspaces/AGENTS.md`; then two weeks of use (I9, until about 2027-01-04), T03 and T04.
- Seen in I10: Paseo names a worktree's branch from the first prompt (not always `<type>/<slug>`), and archiving a workspace removes the folder but keeps the local branch. Both are in dotfiles #46.
- The test workspaces of I10 and I11 are archived and their seven local branches deleted (2026-12-21). Archiving also leaves an empty folder per project in `/workspaces/.paseo-worktrees`; harmless.
- This branch, `docs/interactive-paseo-state`, carries the state and is the PR of T02 on the agent-platform side. After it merges, T03 and T04 keep their state on a new branch `docs/interactive-paseo-<suffix>`.

## The first sync

The first automated sync (19:45:19) ran from a copy of the app without the `cluster-secrets` plugin, because the merge brought the plugin and the manifests together: the
HTTPRoute was refused (`<secret:private-domain>` is not a host name) and the Paseo container got the placeholder in its variables. Argo CD started a new sync from the current
spec by itself at 19:48:17, with the plugin; it succeeded and restarted the pod once more. Nobody had to step in. A later change that adds the plugin to an app together with
`<secret:...>` tokens can do the same: expect one failed sync and a second restart.

## After the merge

1. Done 2026-12-21 19:49 (Synced and Healthy on `fd5ef76`, 2/2 ready, "daemon started", route Accepted with a real host name, no placeholder left). Agent, read-only: `kubectl -n argocd get application dev-workspace` is Synced and Healthy; the pod in the namespace `dev-workspace` has two ready containers;
   `kubectl -n dev-workspace logs deploy/ws-dev-workspace -c paseo` shows "daemon started" without a missing token; the HTTPRoute is accepted.
2. Done 2026-12-21: H02 (projects, profiles, I1 to I7, I10, I11).
3. In review: T02, dotfiles #46 and this branch's PR.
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
