import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import contribute from "../index.server";
import { parseConfig } from "./config";
import type { NotifyEvent } from "./notify";
import type { AgentSnapshot, RuntimeApi } from "./paseo-adapter";
import type { AgentTimelineItem } from "./paseo-types";
import { createRuntime, type TurnAfterEvent } from "./runtime";
import { createStore } from "./store";
import type { UsageListing } from "./usage";

const LIMIT = "You've hit your session limit · resets 2pm (UTC)";

function agentSnapshot(overrides: Partial<AgentSnapshot> = {}): AgentSnapshot {
  return {
    id: "a1",
    provider: "claude",
    model: "opus",
    title: "Fix the parser",
    cwd: "/nonexistent",
    workspaceId: "w1",
    labels: {},
    metadata: null,
    archivedAt: null,
    lastUserMessageAt: "2026-12-17T09:59:00.000Z",
    pendingPermissions: [],
    attentionReason: null,
    modeId: "bypassPermissions",
    thinkingOptionId: null,
    options: undefined,
    activeTurn: false,
    status: "idle",
    background: false,
    ...overrides,
  };
}

/** A fake Paseo with mutable agents and usage; records what the plugin does. */
function fakePaseo() {
  const agents = new Map<string, AgentSnapshot>([["a1", agentSnapshot()]]);
  let usage: UsageListing = { providers: [{ providerId: "claude", status: "available", windows: [{ id: "five_hour", usedPct: 100, resetsAt: "2026-12-17T14:00:00Z" }] }] };
  const calls: Array<[string, ...unknown[]]> = [];
  const api: RuntimeApi = {
    agent: async (id) => agents.get(id) ?? null,
    latestTurnItems: async (): Promise<AgentTimelineItem[]> => [],
    listUsage: async () => usage,
    send: async (id, text) => {
      calls.push(["send", id, text]);
      const a = agents.get(id)!;
      agents.set(id, { ...a, lastUserMessageAt: new Date(clock.now.getTime() - 1000).toISOString() });
    },
    lastUserRequest: async () => "Fix the parser please",
    providerOptions: async () => undefined,
    createAgent: async (o) => {
      calls.push(["create", o]);
      agents.set("fresh-1", agentSnapshot({ id: "fresh-1", title: o.title, status: "initializing", activeTurn: false, lastUserMessageAt: null }));
      return { id: "fresh-1" };
    },
    setMetadata: async (id, patch) => void calls.push(["setMetadata", id, patch]),
    archive: async (id) => {
      calls.push(["archive", id]);
      agents.set(id, { ...agents.get(id)!, archivedAt: clock.now.toISOString() });
    },
  };
  const clock = { now: new Date("2026-12-17T10:00:00.000Z") };
  return { api, agents, calls, clock, setUsage: (u: UsageListing) => void (usage = u) };
}

async function setup(configInput: unknown = {}) {
  const dir = await mkdtemp(join(tmpdir(), "platform-resume-rt-"));
  const paseo = fakePaseo();
  const pushes: Array<[string, NotifyEvent]> = [];
  const logs: string[] = [];
  const store = createStore(join(dir, "state.json"), { now: () => paseo.clock.now });
  const runtime = createRuntime({
    store,
    config: parseConfig(configInput),
    notify: async (subject, event) => void pushes.push([subject, event]),
    git: async () => null,
    envFor: () => ({}),
    now: () => paseo.clock.now,
    log: (message) => logs.push(message),
  });
  await runtime.recover();
  runtime.attach(paseo.api);
  return { runtime, store, paseo, pushes, logs, cleanup: () => rm(dir, { recursive: true, force: true }) };
}

const stopEvent = (agentId = "a1", extra: Partial<TurnAfterEvent["agent"]> = {}): TurnAfterEvent => ({
  agent: { id: agentId, provider: "claude", workspaceId: "w1", cwd: "/nonexistent", title: "Fix the parser", parentAgentId: null, background: false, metadata: {}, ...extra },
  turnId: "t1",
  outcome: { kind: "failed", error: { message: LIMIT } },
});

const renewed: UsageListing = { providers: [{ providerId: "claude", status: "available", windows: [{ id: "five_hour", usedPct: 2 }] }] };

test("a limit stop becomes a job and a push; nothing happens before it is due", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  await runtime.onTurnAfter(stopEvent());
  const job = store.job("a1")!;
  assert.equal(job.resetAt, "2026-12-17T14:00:00.000Z");
  assert.equal(job.dueAt, "2026-12-17T14:02:00.000Z");
  assert.deepEqual(pushes.map(([s, e]) => [s, e.kind]), [["Fix the parser", "limit-seen"]]);
  await runtime.tick();
  assert.equal(paseo.calls.length, 0);
  await cleanup();
});

test("every decision leaves a log line (the trial's empty log was a gap)", async () => {
  const { runtime, paseo, logs, cleanup } = await setup();
  assert.match(logs[0]!, /^started: 0 waiting jobs, 0 handovers, 0 uncertain$/);
  await runtime.onTurnAfter(stopEvent());
  assert.match(logs.at(-1)!, /^a1 stopped on a limit \(claude\); reset 2026-12-17T14:00:00\.000Z, next check 2026-12-17T14:02:00\.000Z, attempt 1$/);
  paseo.clock.now = new Date("2026-12-17T14:03:00.000Z");
  await runtime.tick();
  assert.match(logs.at(-1)!, /^a1: usage not renewed \(five_hour\); next check /);
  paseo.setUsage(renewed);
  paseo.clock.now = new Date("2026-12-17T16:10:00.000Z");
  await runtime.tick();
  assert.ok(logs.some((l) => /^a1: window renewed after the cache window; fresh agent fresh-1 started$/.test(l)));
  await runtime.onTurnBefore("fresh-1");
  assert.match(logs.at(-1)!, /^archived a1, continued by fresh-1$/);
  assert.ok(logs.every((l) => !l.startsWith("platform-resume:")), "no duplicate prefix");
  await cleanup();
});

test("a continue and a cancel are logged too", async () => {
  const { runtime, paseo, logs, cleanup } = await setup();
  paseo.setUsage(renewed);
  await runtime.onTurnAfter({ ...stopEvent(), outcome: { kind: "failed", error: { message: "You've hit your session limit." } } });
  paseo.clock.now = new Date("2026-12-17T10:16:00.000Z");
  await runtime.tick();
  assert.match(logs.at(-1)!, /^a1: window renewed; continued the same session$/);
  await runtime.onTurnAfter(stopEvent());
  paseo.agents.set("a1", { ...paseo.agents.get("a1")!, lastUserMessageAt: "2026-12-17T13:00:00.000Z" });
  paseo.clock.now = new Date("2026-12-17T14:03:00.000Z");
  await runtime.tick();
  assert.match(logs.at(-1)!, /^a1 not resumed \(owner-wrote\)$/);
  await cleanup();
});

test("ordinary failures and canceled turns record nothing", async () => {
  const { runtime, store, cleanup } = await setup();
  await runtime.onTurnAfter({ ...stopEvent(), outcome: { kind: "failed", error: { message: "Claude run failed" } } });
  await runtime.onTurnAfter({ ...stopEvent(), outcome: { kind: "canceled", reason: "user" } });
  assert.deepEqual(store.jobs(), []);
  await cleanup();
});

test("after the cache hour, a renewed window starts a fresh agent; its first turn archives the old one", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  await runtime.onTurnAfter(stopEvent());
  paseo.clock.now = new Date("2026-12-17T14:03:00.000Z");
  await runtime.tick();
  assert.deepEqual(store.job("a1")?.state, "waiting", "still used up: waits");
  assert.equal(paseo.calls.length, 0);
  paseo.setUsage(renewed);
  paseo.clock.now = new Date("2026-12-17T16:10:00.000Z");
  // The not-yet verdict had no future reset, so the job backed off; move past it.
  await runtime.tick();
  const create = paseo.calls.find(([n]) => n === "create");
  assert.ok(create, "fresh agent created");
  assert.equal(store.job("a1"), undefined);
  assert.equal(store.handover("fresh-1")?.oldAgentId, "a1");
  assert.ok(pushes.some(([, e]) => e.kind === "fresh-started"));
  await runtime.onTurnBefore("fresh-1");
  assert.deepEqual(paseo.calls.filter(([n]) => n !== "create").map(([n, id]) => [n, id]), [["setMetadata", "a1"], ["archive", "a1"]]);
  assert.deepEqual(store.handovers(), []);
  assert.equal(store.resumesInLastDay("a1"), 1);
  await cleanup();
});

test("within the cache hour the same session continues", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  paseo.setUsage({ providers: [{ providerId: "claude", status: "available", windows: [{ id: "five_hour", usedPct: 100 }] }] });
  await runtime.onTurnAfter({ ...stopEvent(), outcome: { kind: "failed", error: { message: "You've hit your session limit." } } });
  assert.equal(store.job("a1")?.backoffMinutes, 15, "no reset stated: first backoff step");
  paseo.setUsage(renewed);
  paseo.clock.now = new Date("2026-12-17T10:16:00.000Z");
  await runtime.tick();
  assert.deepEqual(paseo.calls.map(([n, id]) => [n, id]), [["send", "a1"]]);
  assert.ok(pushes.some(([, e]) => e.kind === "continued"));
  assert.equal(store.job("a1"), undefined);
  await cleanup();
});

test("a gate cancels the job with its reason", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  await runtime.onTurnAfter(stopEvent());
  paseo.agents.set("a1", { ...paseo.agents.get("a1")!, lastUserMessageAt: "2026-12-17T11:00:00.000Z" });
  paseo.setUsage(renewed);
  paseo.clock.now = new Date("2026-12-17T14:03:00.000Z");
  await runtime.tick();
  assert.equal(store.job("a1"), undefined);
  assert.deepEqual(pushes.at(-1)?.[1], { kind: "cancelled", reason: "owner-wrote" });
  assert.equal(paseo.calls.length, 0);
  await cleanup();
});

test("schedule runs are reported, background agents ignored, by default", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  paseo.agents.set("s1", agentSnapshot({ id: "s1", labels: { "paseo.schedule-id": "daily" } }));
  paseo.agents.set("b1", agentSnapshot({ id: "b1", background: true }));
  await runtime.onTurnAfter(stopEvent("s1"));
  await runtime.onTurnAfter(stopEvent("b1", { background: true }));
  assert.deepEqual(store.jobs(), []);
  assert.deepEqual(pushes.map(([, e]) => e), [{ kind: "scheduled-cut", scheduleId: "daily" }]);
  await cleanup();
});

test("a stop right after our resume continues the chain until the per-stop cap", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup({ caps: { perStop: 2 } });
  paseo.setUsage(renewed);
  const noReset = { ...stopEvent(), outcome: { kind: "failed" as const, error: { message: "You've hit your session limit." } } };
  for (let round = 0; round < 2; round++) {
    await runtime.onTurnAfter(noReset);
    paseo.clock.now = new Date(paseo.clock.now.getTime() + 16 * 60_000);
    await runtime.tick();
  }
  assert.equal(paseo.calls.filter(([n]) => n === "send").length, 2);
  await runtime.onTurnAfter(noReset);
  assert.equal(store.job("a1"), undefined);
  assert.deepEqual(pushes.at(-1)?.[1], { kind: "cancelled", reason: "cap-per-stop" });
  await cleanup();
});

test("failing usage checks wait, push once, and never resume", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  await runtime.onTurnAfter(stopEvent());
  paseo.api.listUsage = async () => {
    throw new Error("endpoint changed");
  };
  for (let i = 0; i < 4; i++) {
    paseo.clock.now = new Date(Date.parse(store.job("a1")!.dueAt) + 1000);
    await runtime.tick();
  }
  assert.equal(store.job("a1")?.usageFailures, 4);
  assert.equal(pushes.filter(([, e]) => e.kind === "usage-failing").length, 1);
  assert.equal(paseo.calls.length, 0);
  await cleanup();
});

test("a failed fresh start keeps the old agent and says so", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  paseo.api.createAgent = async () => {
    throw new Error("provider unavailable");
  };
  await runtime.onTurnAfter(stopEvent());
  paseo.setUsage(renewed);
  paseo.clock.now = new Date("2026-12-17T14:03:00.000Z");
  await runtime.tick();
  assert.equal(store.job("a1"), undefined);
  assert.equal(pushes.at(-1)?.[1].kind, "fresh-failed");
  assert.equal(paseo.calls.some(([n]) => n === "archive"), false);
  await cleanup();
});

test("a missed turn.before is caught by the sweep; a fresh agent that never starts is reported", async () => {
  const { runtime, store, paseo, pushes, cleanup } = await setup();
  await store.putHandover({ oldAgentId: "a1", newAgentId: "fresh-1", createdAt: "2026-12-17T10:00:00.000Z" });
  paseo.agents.set("fresh-1", agentSnapshot({ id: "fresh-1", activeTurn: true, status: "running" }));
  await runtime.tick();
  assert.ok(paseo.calls.some(([n, id]) => n === "archive" && id === "a1"));
  await store.putHandover({ oldAgentId: "a2", newAgentId: "fresh-2", createdAt: "2026-12-17T10:00:00.000Z" });
  paseo.agents.set("fresh-2", agentSnapshot({ id: "fresh-2", status: "initializing", lastUserMessageAt: null }));
  paseo.clock.now = new Date("2026-12-17T10:31:00.000Z");
  await runtime.tick();
  assert.deepEqual(store.handovers(), []);
  assert.equal(pushes.at(-1)?.[1].kind, "fresh-failed");
  await cleanup();
});

test("without an attached client the tick does nothing", async () => {
  const dir = await mkdtemp(join(tmpdir(), "platform-resume-rt-"));
  const runtime = createRuntime({
    store: createStore(join(dir, "s.json")),
    config: parseConfig({}),
    notify: async () => {},
    git: async () => null,
    envFor: () => ({}),
  });
  await runtime.tick();
  await runtime.onTurnAfter(stopEvent());
  await rm(dir, { recursive: true, force: true });
});

test("the entry point registers its hooks and removes them, with the timer, on cleanup", () => {
  const added: string[] = [];
  let removed = 0;
  const server = {
    addHook: (name: string) => {
      added.push(name);
      return () => void removed++;
    },
  };
  const previous = process.env.PASEO_HOME;
  process.env.PASEO_HOME = join(tmpdir(), "platform-resume-entry");
  const cleanup = contribute(server as never);
  assert.deepEqual(added.sort(), [
    "agent.archive.after",
    "agent.create.after",
    "agent.open.before",
    "agent.permission.before",
    "agent.turn.after",
    "agent.turn.before",
  ]);
  cleanup();
  assert.equal(removed, added.length);
  if (previous === undefined) delete process.env.PASEO_HOME;
  else process.env.PASEO_HOME = previous;
});
