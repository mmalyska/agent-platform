import type { Config } from "./config";
import { baseProvider } from "./coverage";
import type { Job } from "./store";

const MINUTE_MS = 60_000;
/** Paseo gives each login fetch 20 s; a little more covers the round trip. */
export const USAGE_TIMEOUT_MS = 25_000;

/** The part of `paseo.providers.listUsage()` the check reads (Paseo 0.21.5). */
export interface UsageListing {
  providers: ReadonlyArray<{
    providerId: string;
    status: "available" | "unavailable" | "error";
    windows: ReadonlyArray<{ id: string; usedPct?: number | null; remainingPct?: number | null; resetsAt?: string | null }>;
    error?: string | null;
  }>;
}

export type UsageVerdict =
  | { kind: "renewed" }
  | { kind: "not-yet"; resetsAt: string | null; windows: string[] }
  | { kind: "unknown"; reason: "no-report" | "ambiguous" | "unavailable" | "error" | "no-windows" | "call-failed"; detail?: string };

const exhausted = (w: UsageListing["providers"][number]["windows"][number]): boolean =>
  (typeof w.usedPct === "number" && w.usedPct >= 100) || (typeof w.remainingPct === "number" && w.remainingPct <= 0);

const known = (w: UsageListing["providers"][number]["windows"][number]): boolean =>
  typeof w.usedPct === "number" || typeof w.remainingPct === "number";

/**
 * Reads the usage listing for one provider. `listUsage` is not scoped to an agent: it lists every login the daemon
 * found. With one login per provider in a pod (decision 2026-12-16) exactly one entry must match; anything else is
 * unknown, and unknown never resumes.
 */
export function judgeUsage(listing: UsageListing, provider: string): UsageVerdict {
  const base = baseProvider(provider);
  const entries = listing.providers.filter((p) => baseProvider(p.providerId) === base);
  if (entries.length === 0) return { kind: "unknown", reason: "no-report" };
  if (entries.length > 1) return { kind: "unknown", reason: "ambiguous", detail: `${entries.length} reports for ${base}` };
  const entry = entries[0]!;
  if (entry.status === "unavailable") return { kind: "unknown", reason: "unavailable", detail: entry.error ?? undefined };
  if (entry.status === "error") return { kind: "unknown", reason: "error", detail: entry.error ?? undefined };
  const windows = entry.windows.filter(known);
  if (windows.length === 0) return { kind: "unknown", reason: "no-windows" };
  const used = windows.filter(exhausted);
  if (used.length === 0) return { kind: "renewed" };
  // Every used-up window must renew; the latest reset decides.
  const resets = used.map((w) => (w.resetsAt ? Date.parse(w.resetsAt) : NaN));
  const latest = resets.every((t) => Number.isFinite(t)) ? new Date(Math.max(...resets)).toISOString() : null;
  return { kind: "not-yet", resetsAt: latest, windows: used.map((w) => w.id) };
}

/** Calls `listUsage` with a deadline; a throw or a timeout is an unknown verdict, not an error. */
export async function checkUsage(
  listUsage: () => Promise<UsageListing>,
  provider: string,
  timeoutMs = USAGE_TIMEOUT_MS,
): Promise<UsageVerdict> {
  let timer: NodeJS.Timeout | undefined;
  try {
    const listing = await Promise.race([
      listUsage(),
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new Error(`listUsage timed out after ${timeoutMs} ms`)), timeoutMs);
      }),
    ]);
    return judgeUsage(listing, provider);
  } catch (error) {
    return { kind: "unknown", reason: "call-failed", detail: (error as Error).message };
  } finally {
    clearTimeout(timer);
  }
}

/** When a new job is first looked at: the stated reset plus grace, or the first backoff step. */
export function initialDue(resetAt: Date | null, stoppedAt: Date, config: Pick<Config, "graceMinutes" | "backoff">) {
  if (resetAt && resetAt.getTime() > stoppedAt.getTime()) {
    return { dueAt: new Date(resetAt.getTime() + config.graceMinutes * MINUTE_MS), backoffMinutes: null };
  }
  const step = config.backoff.initialMinutes;
  return { dueAt: new Date(stoppedAt.getTime() + step * MINUTE_MS), backoffMinutes: step };
}

const nextStep = (current: number | null, config: Pick<Config, "backoff">): number =>
  current === null ? config.backoff.initialMinutes : Math.min(current * 2, config.backoff.maxMinutes);

/**
 * The job after a verdict that does not resume. `not-yet` waits for the reported reset (plus grace), else backs off,
 * and resets the failure count. `unknown` backs off and counts a failure; `pushFailure` is true exactly when the count
 * reaches the configured threshold, so the owner gets one push per run of failures. Neither counts as an attempt.
 */
export function reschedule(
  job: Job,
  verdict: Exclude<UsageVerdict, { kind: "renewed" }>,
  now: Date,
  config: Pick<Config, "graceMinutes" | "backoff" | "usageFailuresBeforePush">,
): { job: Job; pushFailure: boolean } {
  if (verdict.kind === "not-yet") {
    const reset = verdict.resetsAt ? Date.parse(verdict.resetsAt) : NaN;
    if (Number.isFinite(reset) && reset > now.getTime()) {
      const dueAt = new Date(reset + config.graceMinutes * MINUTE_MS).toISOString();
      return { job: { ...job, dueAt, backoffMinutes: null, usageFailures: 0, state: "waiting" }, pushFailure: false };
    }
    const step = nextStep(job.backoffMinutes, config);
    const dueAt = new Date(now.getTime() + step * MINUTE_MS).toISOString();
    return { job: { ...job, dueAt, backoffMinutes: step, usageFailures: 0, state: "waiting" }, pushFailure: false };
  }
  const step = nextStep(job.backoffMinutes, config);
  const usageFailures = job.usageFailures + 1;
  const dueAt = new Date(now.getTime() + step * MINUTE_MS).toISOString();
  return {
    job: { ...job, dueAt, backoffMinutes: step, usageFailures, state: "waiting" },
    pushFailure: usageFailures === config.usageFailuresBeforePush,
  };
}
