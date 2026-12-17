import type { PluginTurnOutcome } from "@getpaseo/plugin/server";
import type { Config } from "./config";
import { decideCoverage, SCHEDULE_LABEL, type AgentView } from "./coverage";
import { checkGates } from "./gates";
import { detectLimitStop } from "./limit";
import type { Notify } from "./notify";
import type { AgentSnapshot, RuntimeApi } from "./paseo-adapter";
import type { GitRunner } from "./prompt";
import { choosePath, completeHandover, continueAgent, startFresh, type ResumeDeps } from "./resume";
import type { Store, Job } from "./store";
import { checkUsage, initialDue, reschedule } from "./usage";

/** A resume's own prompt sets `lastUserMessageAt` a moment before the resume is recorded; this covers the gap. */
const CHAIN_TOLERANCE_MS = 60_000;
/** A fresh agent whose first turn has not started by then is reported and its old agent kept. */
const HANDOVER_TIMEOUT_MS = 30 * 60_000;

export interface TurnAfterEvent {
  agent: AgentView & { id: string; workspaceId: string | null; cwd: string; title: string | null };
  turnId: string | null;
  outcome: PluginTurnOutcome;
}

export interface RuntimeOptions {
  store: Store;
  config: Config;
  notify: Notify;
  git: GitRunner;
  /** Effective environment for an agent: the daemon's, plus launch overrides seen in `agent.open.before`. */
  envFor: (agentId: string) => Readonly<Record<string, string | undefined>>;
  now?: () => Date;
  log?: (message: string) => void;
}

const subject = (title: string | null | undefined, agentId: string) => title?.trim() || agentId;

/**
 * The plugin's behaviour, independent of how Paseo delivers hooks. `attach` hands over a Paseo client from any hook
 * context; until one arrives the tick does nothing (a plugin has no client outside hooks).
 */
export function createRuntime(options: RuntimeOptions) {
  const { store, config, notify, git } = options;
  const now = options.now ?? (() => new Date());
  const log = options.log ?? (() => {});
  let api: RuntimeApi | null = null;
  let ticking = false;

  const deps = (): ResumeDeps => ({ ...api!, git });

  function attach(next: RuntimeApi): void {
    api = next;
  }

  async function snapshot(agentId: string): Promise<AgentSnapshot | null> {
    try {
      return await api!.agent(agentId);
    } catch (error) {
      log(`refresh of ${agentId} failed: ${(error as Error).message}`);
      throw error;
    }
  }

  /** `agent.turn.after`: detect a limit stop, apply coverage, record a job (spec items 1, 2, 9, 10). */
  async function onTurnAfter(event: TurnAfterEvent): Promise<void> {
    if (!api || event.outcome.kind === "canceled") return;
    const stoppedAt = now();
    const items = event.turnId ? await api.latestTurnItems(event.agent.id, event.turnId).catch(() => []) : [];
    const stop = detectLimitStop(event.outcome, items, stoppedAt);
    if (!stop) return;
    const snap = await snapshot(event.agent.id);
    if (!snap) return;
    const view: AgentView = {
      provider: snap.provider,
      parentAgentId: event.agent.parentAgentId,
      background: event.agent.background,
      labels: snap.labels,
      metadata: snap.metadata ?? event.agent.metadata,
    };
    const coverage = decideCoverage(view, config, options.envFor(snap.id));
    const name = subject(snap.title, snap.id);
    if (coverage.action === "report") {
      log(`${snap.id} stopped on a limit; schedule run, reported only`);
      await notify(name, { kind: "scheduled-cut", scheduleId: snap.labels[SCHEDULE_LABEL] ?? null });
      return;
    }
    if (coverage.action === "ignore") {
      log(`${snap.id} stopped on a limit, not covered (${coverage.reason})`);
      return;
    }
    // A stop right after one of our resumes, with no message from the owner since, continues that chain.
    const last = store.lastResume(snap.id);
    const chained =
      last !== null &&
      (snap.lastUserMessageAt === null || Date.parse(snap.lastUserMessageAt) <= Date.parse(last.at) + CHAIN_TOLERANCE_MS);
    const attempts = chained ? last!.attempts : 0;
    if (attempts >= config.caps.perStop) {
      log(`${snap.id} stopped on a limit; not resumed (cap-per-stop, ${attempts} attempts)`);
      await notify(name, { kind: "cancelled", reason: "cap-per-stop" });
      return;
    }
    const due = initialDue(stop.resetAt, stoppedAt, config);
    const job: Job = {
      agentId: snap.id,
      workspaceId: snap.workspaceId ?? event.agent.workspaceId,
      cwd: snap.cwd || event.agent.cwd,
      title: snap.title,
      provider: snap.provider,
      model: snap.model,
      modeId: snap.modeId,
      thinkingOptionId: snap.thinkingOptionId,
      stoppedAt: stoppedAt.toISOString(),
      baselineUserMessageAt: snap.lastUserMessageAt,
      resetAt: stop.resetAt ? stop.resetAt.toISOString() : null,
      dueAt: due.dueAt.toISOString(),
      attempts,
      usageFailures: 0,
      backoffMinutes: due.backoffMinutes,
      state: "waiting",
    };
    await store.put(job);
    log(`${snap.id} stopped on a limit (${snap.provider}); reset ${job.resetAt ?? "not stated"}, next check ${job.dueAt}, attempt ${attempts + 1}`);
    await notify(name, { kind: "limit-seen", dueAt: job.dueAt, resetStated: stop.resetAt !== null });
  }

  /** `agent.turn.before`: the fresh agent's first turn started, so the old agent can be archived (spec item 14). */
  async function onTurnBefore(agentId: string): Promise<void> {
    if (!api) return;
    const handover = store.handover(agentId);
    if (!handover) return;
    await finishHandover(handover);
  }

  async function finishHandover(handover: NonNullable<ReturnType<Store["handover"]>>): Promise<void> {
    try {
      await completeHandover(deps(), handover);
      log(`archived ${handover.oldAgentId}, continued by ${handover.newAgentId}`);
    } catch (error) {
      log(`archiving ${handover.oldAgentId} failed: ${(error as Error).message}`);
    }
    await store.removeHandover(handover.newAgentId);
  }

  async function deliver(job: Job): Promise<void> {
    const at = now();
    const snap = await snapshot(job.agentId);
    const name = subject(snap?.title ?? job.title, job.agentId);
    const gate = checkGates(
      job,
      snap === null
        ? null
        : { ...snap, parentAgentId: snap.labels["paseo.parent-agent-id"] ?? null },
      { config, env: options.envFor(job.agentId), resumesInLastDay: store.resumesInLastDay(job.agentId) },
    );
    if (!gate.pass) {
      log(`${job.agentId} not resumed (${gate.reason})`);
      await store.remove(job.agentId);
      await notify(name, { kind: "cancelled", reason: gate.reason });
      return;
    }
    const verdict = await checkUsage(() => api!.listUsage(), job.provider);
    if (verdict.kind !== "renewed") {
      const { job: next, pushFailure } = reschedule(job, verdict, at, config);
      await store.put(next);
      log(
        `${job.agentId}: usage ${verdict.kind === "unknown" ? `unknown (${verdict.reason}${verdict.detail ? `: ${verdict.detail}` : ""})` : `not renewed (${verdict.windows.join(", ")})`}; next check ${next.dueAt}`,
      );
      if (pushFailure) {
        await notify(name, {
          kind: "usage-failing",
          failures: next.usageFailures,
          detail: verdict.kind === "unknown" ? `${verdict.reason}${verdict.detail ? `: ${verdict.detail}` : ""}` : "",
        });
      }
      return;
    }
    const claimed = await store.claim(job.agentId);
    if (!claimed) return;
    if (choosePath(claimed, at, config) === "continue") {
      try {
        await continueAgent(deps(), claimed, config);
      } catch (error) {
        const { job: next } = reschedule(claimed, { kind: "unknown", reason: "call-failed", detail: (error as Error).message }, at, config);
        await store.put(next);
        log(`sending to ${claimed.agentId} failed: ${(error as Error).message}`);
        return;
      }
      await store.finishResume(claimed.agentId, claimed.attempts);
      log(`${claimed.agentId}: window renewed; continued the same session`);
      await notify(name, { kind: "continued" });
      return;
    }
    let newAgentId: string;
    try {
      ({ newAgentId } = await startFresh(deps(), claimed, config));
    } catch (error) {
      log(`${claimed.agentId}: fresh agent failed to start: ${(error as Error).message}`);
      await store.remove(claimed.agentId);
      await notify(name, { kind: "fresh-failed", error: (error as Error).message.slice(0, 200) });
      return;
    }
    await store.putHandover({ oldAgentId: claimed.agentId, newAgentId, createdAt: at.toISOString() });
    await store.finishResume(claimed.agentId, claimed.attempts, newAgentId);
    log(`${claimed.agentId}: window renewed after the cache window; fresh agent ${newAgentId} started`);
    await notify(name, { kind: "fresh-started", newAgentId });
  }

  /** Handovers whose `agent.turn.before` was missed (for example it fired before the handover was saved). */
  async function sweepHandovers(): Promise<void> {
    for (const handover of store.handovers()) {
      const fresh = await snapshot(handover.newAgentId).catch(() => null);
      const age = now().getTime() - Date.parse(handover.createdAt);
      const started = fresh !== null && (fresh.activeTurn || fresh.status === "running" || (fresh.status === "idle" && fresh.lastUserMessageAt !== null));
      if (fresh && !fresh.archivedAt && started) {
        await finishHandover(handover);
      } else if (!fresh || fresh.archivedAt || age > HANDOVER_TIMEOUT_MS) {
        await store.removeHandover(handover.newAgentId);
        log(`fresh agent ${handover.newAgentId} did not start; ${handover.oldAgentId} stays open`);
        await notify(subject(null, handover.oldAgentId), {
          kind: "fresh-failed",
          error: `the fresh agent ${handover.newAgentId} did not start its first turn; the old agent stays open`,
        });
      }
    }
  }

  /** Every minute: due jobs, then missed handovers. One tick at a time. */
  async function tick(): Promise<void> {
    if (!api || ticking) return;
    ticking = true;
    try {
      const due = store.jobs().filter((job) => job.state === "waiting" && Date.parse(job.dueAt) <= now().getTime());
      for (const job of due) {
        try {
          await deliver(job);
        } catch (error) {
          log(`delivery for ${job.agentId} failed: ${(error as Error).message}`);
        }
      }
      await sweepHandovers();
    } finally {
      ticking = false;
    }
  }

  /** At plugin start: load the store and report jobs a crash left uncertain (never resent). */
  async function recover(): Promise<void> {
    const { uncertain } = await store.load();
    log(`started: ${store.jobs().length} waiting jobs, ${store.handovers().length} handovers, ${uncertain.length} uncertain`);
    for (const job of uncertain) await notify(subject(job.title, job.agentId), { kind: "uncertain" });
  }

  return { attach, onTurnAfter, onTurnBefore, tick, recover };
}

export type Runtime = ReturnType<typeof createRuntime>;
