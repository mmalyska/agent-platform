import type { Config } from "./config";

/** Metadata key that switches the plugin on (`true`) or off (`false`) for one agent; it wins over the class switches. */
export const ENABLED_METADATA_KEY = "platform-resume.enabled";
/** Label Paseo sets on a schedule run (`schedule/service.ts`). */
export const SCHEDULE_LABEL = "paseo.schedule-id";
/** Label Paseo sets on a subagent, naming its parent. */
export const PARENT_LABEL = "paseo.parent-agent-id";

/** Environment variables that send a CLI to an API-billed route instead of the subscription login. */
const API_ROUTE_ENV: Record<string, readonly string[]> = {
  claude: ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"],
  codex: ["OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"],
};

/** What coverage needs to know about an agent: the hook payload plus the labels of a refreshed snapshot. */
export interface AgentView {
  provider: string;
  parentAgentId?: string | null;
  background?: boolean;
  labels?: Readonly<Record<string, string>> | null;
  metadata?: Readonly<Record<string, unknown>> | null;
}

export type AgentClass = "interactive" | "scheduled" | "background" | "subagent";

export type CoverageDecision =
  | { action: "resume"; agentClass: AgentClass }
  | { action: "report"; agentClass: "scheduled"; reason: "scheduled-run" }
  | { action: "ignore"; agentClass: AgentClass | null; reason: IgnoreReason };

export type IgnoreReason = "provider-not-covered" | "api-billed" | "class-off" | "switched-off";

/** The config switch for each class (the config names the subagent class in the plural). */
const COVERAGE_KEY: Record<AgentClass, keyof Config["coverage"]> = {
  interactive: "interactive",
  scheduled: "scheduled",
  background: "background",
  subagent: "subagents",
};

const nonBlank =(value: string | null | undefined): boolean => typeof value === "string" && value.trim() !== "";

/** Subagent first (it may also be background), then background, then schedule run, else interactive. */
export function classify(agent: AgentView): AgentClass {
  if (nonBlank(agent.parentAgentId) || nonBlank(agent.labels?.[PARENT_LABEL])) return "subagent";
  if (agent.background === true) return "background";
  if (nonBlank(agent.labels?.[SCHEDULE_LABEL])) return "scheduled";
  return "interactive";
}

/** The provider ID without a model suffix, as Paseo writes `claude/opus` or `codex/gpt-5.5`. */
export function baseProvider(provider: string): string {
  return provider.split("/")[0]!.trim().toLowerCase();
}

/** Whether the agent's effective environment routes its CLI to an API-billed endpoint. */
export function isApiBilled(provider: string, env: Readonly<Record<string, string | undefined>>): boolean {
  return (API_ROUTE_ENV[baseProvider(provider)] ?? []).some((key) => nonBlank(env[key]));
}

function metadataSwitch(agent: AgentView): boolean | null {
  const value = agent.metadata?.[ENABLED_METADATA_KEY];
  return typeof value === "boolean" ? value : null;
}

/**
 * Decides what the plugin does with an agent stopped by a usage limit (spec items 9 and 10). The provider and the
 * API-billed route are checked first: no switch makes the plugin act on those. Then a metadata switch wins over the
 * class switches. A schedule run whose class is off is reported, not resumed.
 */
export function decideCoverage(
  agent: AgentView,
  config: Pick<Config, "coverage" | "providers">,
  env: Readonly<Record<string, string | undefined>>,
): CoverageDecision {
  const provider = baseProvider(agent.provider);
  if (!(config.providers as readonly string[]).includes(provider)) {
    return { action: "ignore", agentClass: null, reason: "provider-not-covered" };
  }
  const agentClass = classify(agent);
  if (isApiBilled(provider, env)) return { action: "ignore", agentClass, reason: "api-billed" };
  const override = metadataSwitch(agent);
  if (override === true) return { action: "resume", agentClass };
  if (override === false) return { action: "ignore", agentClass, reason: "switched-off" };
  if (config.coverage[COVERAGE_KEY[agentClass]]) return { action: "resume", agentClass };
  if (agentClass === "scheduled") return { action: "report", agentClass, reason: "scheduled-run" };
  return { action: "ignore", agentClass, reason: "class-off" };
}
