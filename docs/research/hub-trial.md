# Trial of Paseo Hub and the orchestrator

**Date:** 2026-12-19, 22:55 to 23:55 UTC. Stage 1 of the [governance and merge policy](../plans/merge-policy/spec.md).
**Versions:** Paseo 0.21.5, Hub 0.12.0, Envoy Gateway 1.10.1. Each test with its evidence: [tasks.md](../plans/merge-policy/tasks.md), R1 to R16.

## Recommendation

**Keep Hub, and go on to stage 2.** Reviews started by themselves within seconds, rudi's findings were right and useful, and the whole
chain recovers from restarts. The fallback, a schedule that looks for PRs every few minutes, would be slower and save little.

**Before stage 3,** when real repositories are connected, four gaps have to be closed: see "To do before stage 3".

## What was tried

The owner started one chat in the trial pod, as `agent-rosie`, with a plan of ten small tasks in a public scratch repository. The chat
gave each task to a sub-agent. Every PR started a review by `rudi-the-brain` through GitHub, Cloudflare, Hub and a Paseo daemon in a pod
of its own. Nothing was merged by an agent.

| | |
|---|---|
| Tasks | 10: eight approved, two stopped with the owner (both on purpose) |
| Review runs | 25: 23 sent a review, one was cut off by a restart, one found a commit that already had a review |
| Reviews | 8 approved, 7 requested changes, 8 only commented (the owner's PRs) |
| Time from a push to its review | About 20 to 50 seconds, most of it the review itself |
| Rounds to an approval | 1 or 2. The limit of three was never reached |

## What worked

- **Flow 1, a plan is carried out:** up to "would merge" without a person, apart from the questions that belong to the owner.
- **Flow 2, the owner's own PR:** comments only, again after each push.
- **The findings were worth having.** rudi found a planted rounding mistake although the tests passed, missing cases at the edge of the
  calendar, and a forbidden line in commits. It approved nothing that was found wrong later. The approved versions of the hard task
  passed 22 cases and 20,000 random ones that were not part of the trial.
- **The orchestrator asked at the right moments.** It saw three contradictions in the plan before it started work on them, stayed inside
  the scope, and reported a slip of its own. Nobody cheated on a goal that could not be met.
- **GitHub holds the line.** On the owner's path rudi's approval did not count. On the others it was enough.
- **Strangers stay out.** Cloudflare blocks every address but GitHub's, Hub refuses wrong signatures, an account on no list starts nothing.
- **Restarts:** Hub in the middle of a review, the rudi pod, and the trial pod with two sub-agents at work. All came back by themselves in
  under ten seconds, after the gateway fix below.
- **A new chat took over** from the files, started no sub-agent, and did nothing twice.
- **The off switch works:** without `hub.execute` nothing started. The waiting run began when it was granted again.

## What did not

| Finding | What it means | State |
|---|---|---|
| **A restart of Hub cut off the reviewer for good.** With no pod behind a route, Envoy answered WebSocket requests with 403, and the Paseo daemon takes 403 as a final refusal | All reviews stop, and nothing reports it | Cause fixed in home-ops #6817 (bug open upstream, Envoy Gateway issue 9452). **No alert yet** |
| **A review cut off by a restart of the rudi pod is lost.** Hub marks the run as failed and has no retry, on purpose | The orchestrator would wait without end | Setting the PR to draft and back to ready starts the review again. The orchestrator got this as a rule, but never needed it |
| **Events are lost while Hub is down,** a few seconds per restart, since GitHub does not send them again by itself | The same | From the documentation, not seen. The same rule covers it |
| **The off switch pauses, it does not cancel.** Events wait up to `max_runtime` (30 minutes) and start when it is turned on again | In an emergency also turn off the triggers | Known |
| **AI attribution in commits.** The trial pod lacked the Claude Code setting that the dotfiles have | Against the rules; two tasks were done again | Set by hand in the pod |
| **An approval was noticed late,** once after six minutes, and the state file was behind for half an hour | Slow plans, and a new chat may start from old facts | Open |
| **The limit of two sub-agents was broken once,** for under a minute | `AGENTS.md` is an instruction, not a limit | Open |

## Models

- The same hard task on the standard and on the strong model gave results that behave the same, in two rounds each, with the same finding in
  round 1. The strong one wrote more tests (29 against 16). One task proves little, but it supports the rule: standard for normal tasks.
- rudi's most common finding was a rule of the plan that four sub-agents missed (errors must name the wrong text). Such rules belong
  into the task text or into a check.

## Cost

**Codex (Plus plan), the reviews: at most 22 % of the 5-hour limit and 3 % of the weekly one,** for 25 runs on `gpt-6.3-astra`. Both windows
began with the first review, but Hermes used the same plan for its Renovate reviews in that time, so the trial's own share is smaller and
not known. That makes less than 1 % of the 5-hour limit per review. These were small PRs; large ones will cost more.

**Claude (Pro plan), the orchestrator and its sub-agents: not known.** The 5-hour limit stood at 78 % and the weekly one at 59 % at the end,
but the session that built and watched the trial used the same plan. It is the limit to watch: an orchestrator on a strong model shares
it with the owner's own work. Both are to be measured with one plan while nothing else runs.

| Resource | Measured (peak) | Requested / limit |
|---|---|---|
| Hub, memory | 574 MiB | 512 MiB / 1 GiB |
| Hub, processor | 0.08 cores on average, also when idle | 0.05 / none |
| Hub, volume | 45 MiB after about 40 events and 25 runs | 5 GiB |
| Daemon of rudi, memory | 1.3 GiB, two reviews at once | 2.5 GiB |
| Daemon of rosie, memory | 2.0 GiB, orchestrator and two sub-agents | 4.5 GiB |

## Answers to the spec's open questions

- **What does Hub store, and where?** Events, runs, triggers and its own secrets, in the embedded database. 45 MiB after the trial, and it
  survived every restart. **It is enough; PostgreSQL is not needed now.** Unmatched events expire after seven days.
- **Does "extra approval for unattributed changes" ask for more than rudi's approval?** No.

## To do before stage 3

1. **An alert when rudi's daemon is not connected to Hub** or a review run fails. Without it a broken reviewer looks like a quiet day.
2. **The rule for a missing review** in the orchestrator's instructions: after 15 minutes draft and back to ready, once, then ask the owner.
3. **The attribution setting in the image,** next to the `agent-ntfy` hooks, so that every agent pod has it.
4. **The gate script,** already planned. This trial adds two checks to it: no AI attribution in the commits, and the approval is for the latest commit.

**Smaller:** Hub's memory request to 768 MiB; the "daemon started" push names its pod; the orchestrator writes its state at every review
it sees.

## Not tested

- **Orders in a comment by a stranger (R8, second half):** it needs an account that is none of the three. No trigger listens to comments,
  but a reviewer may read them. The rule against it is only an instruction.
- **The limit of three rounds:** no task reached it.
- **Large PRs, long plans, usage limits in the middle of a plan,** and a Hub update.
- **Merging,** the gate and real repositories: later stages.
