import type { Config } from "./config";
import { type AgentView, baseProvider, decideCoverage } from "./coverage";

/** What the job recorded when the limit stopped the agent. */
export interface JobFacts {
  provider: string;
  model: string | null;
  /** The agent's `lastUserMessageAt` when the stopped turn ended; any later message cancels the job. */
  baselineUserMessageAt: string | null;
  /** Resumes already made for this stop (a new limit stop right after a resume counts toward it). */
  attempts: number;
}

/** The agent as a refreshed snapshot shows it at delivery time; `null` when the agent is gone. */
export interface AgentAtDelivery extends AgentView {
  model: string | null;
  archivedAt?: string | null;
  lastUserMessageAt: string | null;
  pendingPermissions: readonly unknown[];
  attentionReason?: string | null;
}

export type GateReason =
  | "agent-gone"
  | "archived"
  | "owner-wrote"
  | "permission-pending"
  | "provider-changed"
  | "model-changed"
  | "api-billed"
  | "provider-not-covered"
  | "class-off"
  | "switched-off"
  | "scheduled-run"
  | "cap-per-stop"
  | "cap-per-day";

export type GateResult = { pass: true } | { pass: false; reason: GateReason };

const later = (value: string | null, than: string | null): boolean => {
  if (value === null) return false;
  if (than === null) return true;
  return Date.parse(value) > Date.parse(than);
};

/**
 * The spec's gates, in a fixed order so the reason in a push is stable. A login change is not visible here: with one
 * login per provider in a pod, the usage check (one report per provider) covers it.
 */
export function checkGates(
  job: JobFacts,
  agent: AgentAtDelivery | null,
  context: {
    config: Pick<Config, "coverage" | "providers" | "caps">;
    env: Readonly<Record<string, string | undefined>>;
    resumesInLastDay: number;
  },
): GateResult {
  if (agent === null) return { pass: false, reason: "agent-gone" };
  if (agent.archivedAt) return { pass: false, reason: "archived" };
  if (later(agent.lastUserMessageAt, job.baselineUserMessageAt)) return { pass: false, reason: "owner-wrote" };
  if (agent.pendingPermissions.length > 0 || agent.attentionReason === "permission") {
    return { pass: false, reason: "permission-pending" };
  }
  if (baseProvider(agent.provider) !== baseProvider(job.provider)) return { pass: false, reason: "provider-changed" };
  if (job.model !== null && agent.model !== null && agent.model !== job.model) return { pass: false, reason: "model-changed" };
  const coverage = decideCoverage(agent, context.config, context.env);
  if (coverage.action !== "resume") return { pass: false, reason: coverage.reason };
  if (job.attempts >= context.config.caps.perStop) return { pass: false, reason: "cap-per-stop" };
  if (context.resumesInLastDay >= context.config.caps.perAgentPerDay) return { pass: false, reason: "cap-per-day" };
  return { pass: true };
}
