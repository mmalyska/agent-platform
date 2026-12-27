# Documents

| Where | What | Status |
|---|---|---|
| [idea.md](idea.md) | **Main document.** Goal, principles, scenarios, scope, the Decisions table, open questions | Source of truth: a decision counts only once it is here |
| [handoff.md](handoff.md) | **Main document.** Where the whole initiative stands, what waits for the owner, how the next session starts | Current state |
| [research/](research/) | Research, evaluations and audits done to answer the idea's questions | Finished; they propose, `idea.md` decides. Kept as evidence, not updated |
| [plans/](plans/) | One folder per piece of work: `spec.md`, then `plan.md` and `tasks.md`, and a `handoff.md` while it is in progress | Active work |

## Research

| Document | Answers |
|---|---|
| [q1-q2-q4-usage-codex-platforms.md](research/q1-q2-q4-usage-codex-platforms.md) | Q1 usage limits readable by programs; Q2 Codex on a ChatGPT login; Q4 survey of existing platforms |
| [q6-q7-sandbox-approvals.md](research/q6-q7-sandbox-approvals.md) | Q6 sandboxing on Kubernetes and Talos; Q7 approvals and merge policy |
| [evaluation.md](research/evaluation.md) | Q4 hands-on: Paseo with Hub, Sillage, Agent Canvas; the cluster trial of Paseo |
| [q3-q5-q8-fallback-resume-push.md](research/q3-q5-q8-fallback-resume-push.md) | Q3 API fallback; Q5 resume costs and state files; Q8 notifications and the phone |
| [validation-paseo.md](research/validation-paseo.md) | The idea checked against Paseo |
| [paseo-security.md](research/paseo-security.md) | Paseo and Hub security from source and advisories |
| [audit-paseo-plugins.md](research/audit-paseo-plugins.md) | Source audit of the Continuity Plus and Usage Auto Resume plugins |
| [hub-trial.md](research/hub-trial.md) | Stage 1 of the merge policy: the trial of Paseo Hub and the orchestrator, with a recommendation |

## Plans

| Folder | Work | Status |
|---|---|---|
| [merge-policy/](plans/merge-policy/) | The owner approves specs and plans; agent-rosie carries them out, rudi-the-brain reviews | [Spec](plans/merge-policy/spec.md) accepted 2026-12-18; [plan](plans/merge-policy/plan.md) and [tasks](plans/merge-policy/tasks.md) for stage 1, the trial of the orchestrator and Hub, approved 2026-12-18 and complete; [stage 2](plans/merge-policy/stage-2/plan.md), paths and instructions, approved 2026-12-20 and complete; [stage 3](plans/merge-policy/stage-3/plan.md), real repositories with merging switched off, approved 2026-12-21 and complete 2026-12-27; [stage 4](plans/merge-policy/stage-4/plan.md), merging, proposed; state in [handoff](plans/merge-policy/handoff.md) |
| [interactive-paseo/](plans/interactive-paseo/) | The owner's interactive work moves to Paseo | [Plan](plans/interactive-paseo/plan.md) approved 2026-12-21 (#54). Paseo runs in dev-workspace since home-ops #6849 (2026-12-21); the owner's tests passed; two weeks of use, then the memory and the decision about SSH. State in [handoff](plans/interactive-paseo/handoff.md) and [tasks](plans/interactive-paseo/tasks.md) |
| [hardening/](plans/hardening/) | The fence around the agent pods: egress, user namespaces, priority and quotas, drift check, rudi's comment filter, tokens | [Spec](plans/hardening/spec.md) accepted 2026-12-26 (#63); [plan](plans/hardening/plan.md) and [tasks](plans/hardening/tasks.md) proposed |
| [resume-plugin/](plans/resume-plugin/) | Our own Paseo plugin for auto resume and continuity | v1 complete (2026-12-18): plugin in [plugins/platform-resume](../plugins/platform-resume/README.md); state in [handoff](plans/resume-plugin/handoff.md) and [tasks](plans/resume-plugin/tasks.md) |

## Code and rules

| Where | What |
|---|---|
| [agent-rules/](../agent-rules/README.md) | Rules of the orchestrator, its sub-agents and the reviewer, in every repository |
| [scripts/review-watch.md](../scripts/review-watch.md) | The watch over the reviewer, and the trigger `review-missing` |
| [scripts/hooks.md](../scripts/hooks.md) | Hooks for `agent-ntfy`, and the attribution setting |
| [plugins/platform-resume](../plugins/platform-resume/README.md) | Our Paseo plugin for auto resume and continuity |
