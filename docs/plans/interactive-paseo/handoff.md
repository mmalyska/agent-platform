# Handoff: interactive work in Paseo

Updated 2026-12-21. Replace outdated text here instead of adding to it.

## Where it stands

- The [plan](plan.md) is approved (agent-platform #54, D1 to D8). H01 is done.
- **T01 is home-ops #6849, merged 2026-12-21 19:45 UTC.** The pod came back with two ready containers and the daemon started, but the first sync failed: no HTTPRoute, and
  `<secret:private-domain>` stands unreplaced in the Paseo container's variables. See "The first sync".
- This branch, `docs/interactive-paseo-state`, carries the state and has no PR of its own. Its content goes into the PR of T02.

## The first sync

- Cause: Argo CD's automated sync started at 19:45:19 from a copy of the app without the `cluster-secrets` plugin (`.status.operationState.operation.sync.source` has no `plugin`);
  the merge changed the manifests and the plugin together, and the plugin arrived in the app's spec just after. Its retries (limit 5) use the same copy. The files on `main` are right.
- Fix: a new sync from the current spec. Argo CD may start it by itself when the retries are used up. If not, the owner runs `argocd app terminate-op dev-workspace`, then
  `argocd app sync dev-workspace --async`; this workspace may not sync its own app.
- **The new sync changes the Paseo container's variables, so the pod restarts once more and every session in it ends.**
- Fixed when `kubectl -n dev-workspace get httproute dev-workspace-paseo` shows the route with a real host name. Then go on below.

## After the merge

1. Agent, read-only: `kubectl -n argocd get application dev-workspace` is Synced and Healthy; the pod in the namespace `dev-workspace` has two ready containers;
   `kubectl -n dev-workspace logs deploy/ws-dev-workspace -c paseo` shows "daemon started" without a missing token; the HTTPRoute is accepted.
2. Owner, H02: open `paseo-dev` on the home network, log in, create the projects (D7) and profiles (D8), run I1 to I7, I10 and I11.
3. Agent: results into [tasks.md](tasks.md), then T02 (dotfiles, `docs/README.md`), with this branch's content.
4. Two weeks of use, then T03 and T04.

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
