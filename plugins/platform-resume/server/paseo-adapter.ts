import type { AgentTimelineItem, PaseoApi } from "./paseo-types";
import { runGit } from "./prompt";
import type { ResumeDeps } from "./resume";
import type { UsageListing } from "./usage";

/** The agent fields the runtime reads from a refreshed snapshot. */
export interface AgentSnapshot {
  id: string;
  provider: string;
  model: string | null;
  title: string | null;
  cwd: string;
  workspaceId: string | null;
  labels: Record<string, string>;
  metadata: Record<string, unknown> | null;
  archivedAt: string | null;
  lastUserMessageAt: string | null;
  pendingPermissions: readonly unknown[];
  attentionReason: string | null;
  modeId: string | null;
  thinkingOptionId: string | null;
  options: Record<string, unknown> | undefined;
  activeTurn: boolean;
  status: string;
  background: boolean;
}

/** Everything the runtime asks of Paseo. Tests give a fake; `fromPaseo` adapts the real SDK. */
export interface RuntimeApi extends Omit<ResumeDeps, "git"> {
  agent(agentId: string): Promise<AgentSnapshot | null>;
  latestTurnItems(agentId: string, turnId: string): Promise<AgentTimelineItem[]>;
  listUsage(): Promise<UsageListing>;
}

const USER_REQUEST_LOOKBACK = 50;

export function fromPaseo(api: PaseoApi): RuntimeApi & Pick<ResumeDeps, "git"> {
  const ref = (agentId: string) => api.agents.ref(agentId);
  return {
    async agent(agentId) {
      const result = await ref(agentId).refresh();
      if (!result) return null;
      const a = result.agent;
      return {
        id: a.id,
        provider: a.provider,
        model: a.runtimeInfo?.model ?? a.model ?? null,
        title: a.title ?? null,
        cwd: a.cwd,
        workspaceId: a.workspaceId ?? null,
        labels: a.labels ?? {},
        metadata: (a.metadata as Record<string, unknown> | undefined) ?? null,
        archivedAt: a.archivedAt ?? null,
        lastUserMessageAt: a.lastUserMessageAt ?? null,
        pendingPermissions: a.pendingPermissions ?? [],
        attentionReason: a.attentionReason ?? null,
        modeId: a.currentModeId ?? null,
        thinkingOptionId: a.thinkingOptionId ?? null,
        options: a.options,
        activeTurn: a.activeTurn != null,
        status: a.status,
        background: a.background === true,
      };
    },
    async latestTurnItems(agentId, turnId) {
      const page = await ref(agentId).timeline.refetch({ direction: "tail", limit: 1, wholeTurns: true });
      return page.entries.filter((entry) => entry.turnId === turnId).map((entry) => entry.item);
    },
    async lastUserRequest(agentId) {
      const page = await ref(agentId).timeline.refetch({ direction: "tail", limit: USER_REQUEST_LOOKBACK });
      for (let i = page.entries.length - 1; i >= 0; i--) {
        const item = page.entries[i]!.item;
        if (item.type === "user_message") return item.text;
      }
      return null;
    },
    async providerOptions(agentId) {
      const result = await ref(agentId).refresh();
      return result?.agent.options;
    },
    listUsage: () => api.providers.listUsage(),
    send: (agentId, text) => ref(agentId).send(text),
    async createAgent(o) {
      const options = {
        idempotencyKey: o.idempotencyKey,
        config: {
          provider: o.provider,
          ...(o.modeId ? { modeId: o.modeId } : {}),
          ...(o.thinkingOptionId ? { thinkingOptionId: o.thinkingOptionId } : {}),
          ...(o.options ? { options: o.options as never } : {}),
        },
        ...(o.title ? { title: o.title } : {}),
        prompt: o.prompt,
        labels: o.labels,
        metadata: o.metadata,
      };
      const handle = o.workspaceId
        ? await api.workspaces.ref(o.workspaceId).agents.create(options)
        : await api.agents.create({ ...options, cwd: o.cwd });
      return { id: handle.id };
    },
    setMetadata: (agentId, patch) => ref(agentId).setMetadata(patch),
    async archive(agentId) {
      await ref(agentId).archive();
    },
    git: runGit,
  };
}
