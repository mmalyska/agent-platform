import type { Config } from "./config";
import { buildFreshPrompt, readGitState, type GitRunner } from "./prompt";
import type { Handover, Job } from "./store";

const MINUTE_MS = 60_000;
export const PREVIOUS_AGENT_LABEL = "platform-resume.previous-agent";
export const METADATA_PREVIOUS = "platform-resume.previous-agent";
export const METADATA_SUPERSEDED_BY = "platform-resume.superseded-by";

/** What the resume step needs from Paseo; the runtime (T10) adapts the SDK to it, tests use a fake. */
export interface ResumeDeps {
  send(agentId: string, text: string): Promise<void>;
  /** The text of the agent's latest user message, or `null`. */
  lastUserRequest(agentId: string): Promise<string | null>;
  /** The old agent's provider options, to copy to the fresh agent. */
  providerOptions(agentId: string): Promise<Record<string, unknown> | undefined>;
  createAgent(options: {
    workspaceId: string | null;
    cwd: string;
    idempotencyKey: string;
    provider: string;
    modeId: string | null;
    thinkingOptionId: string | null;
    options: Record<string, unknown> | undefined;
    title: string | null;
    prompt: string;
    labels: Record<string, string>;
    metadata: Record<string, string>;
  }): Promise<{ id: string }>;
  setMetadata(agentId: string, patch: Record<string, string>): Promise<void>;
  archive(agentId: string): Promise<void>;
  git: GitRunner;
}

export type ResumePath = "continue" | "fresh";

/** Within the cache window the same session continues; after it, a fresh agent starts (spec item 5). */
export function choosePath(job: Pick<Job, "stoppedAt">, now: Date, config: Pick<Config, "cacheWindowMinutes">): ResumePath {
  const age = now.getTime() - Date.parse(job.stoppedAt);
  return age < config.cacheWindowMinutes * MINUTE_MS ? "continue" : "fresh";
}

/** `provider/model` as Paseo's agent config expects it, from the provider ID and the model the job recorded. */
export function providerWithModel(provider: string, model: string | null): string {
  if (provider.includes("/") || !model) return provider;
  return `${provider}/${model}`;
}

export async function continueAgent(deps: ResumeDeps, job: Job, config: Pick<Config, "prompts">): Promise<void> {
  await deps.send(job.agentId, config.prompts.continue);
}

/**
 * Starts the fresh agent in the old agent's workspace with the same provider, model, mode, thinking option and provider
 * options. The idempotency key ties creation to this stop, so a retry after a lost response cannot create a second
 * agent. The old agent is archived later, once the fresh agent's first turn has started (`completeHandover`).
 */
export async function startFresh(
  deps: ResumeDeps,
  job: Job,
  config: Pick<Config, "prompts">,
): Promise<{ newAgentId: string }> {
  const [git, lastRequest, options] = await Promise.all([
    readGitState(job.cwd, deps.git),
    deps.lastUserRequest(job.agentId).catch(() => null),
    deps.providerOptions(job.agentId).catch(() => undefined),
  ]);
  const prompt = buildFreshPrompt({
    template: config.prompts.fresh,
    git,
    lastRequest,
    oldAgentId: job.agentId,
    oldAgentTitle: job.title,
  });
  const created = await deps.createAgent({
    workspaceId: job.workspaceId,
    cwd: job.cwd,
    idempotencyKey: `platform-resume:${job.agentId}:${job.stoppedAt}`,
    provider: providerWithModel(job.provider, job.model),
    modeId: job.modeId,
    thinkingOptionId: job.thinkingOptionId,
    options,
    title: job.title ? `${job.title} (continued)` : null,
    prompt,
    labels: { [PREVIOUS_AGENT_LABEL]: job.agentId },
    metadata: { [METADATA_PREVIOUS]: job.agentId },
  });
  return { newAgentId: created.id };
}

/** Links both agents in their metadata and archives the old one; called after the fresh agent's first turn starts. */
export async function completeHandover(deps: ResumeDeps, handover: Handover): Promise<void> {
  await deps.setMetadata(handover.oldAgentId, { [METADATA_SUPERSEDED_BY]: handover.newAgentId });
  await deps.archive(handover.oldAgentId);
}
