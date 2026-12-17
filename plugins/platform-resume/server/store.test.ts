import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, stat, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createStore, defaultStorePath, type Job } from "./store";

async function tempPath(): Promise<{ path: string; cleanup: () => Promise<void> }> {
  const dir = await mkdtemp(join(tmpdir(), "platform-resume-"));
  return { path: join(dir, "nested", "state.json"), cleanup: () => rm(dir, { recursive: true, force: true }) };
}

function job(agentId: string, overrides: Partial<Job> = {}): Job {
  return {
    agentId,
    workspaceId: "w1",
    cwd: "/workspaces/repo/.worktrees/feat/x",
    title: "Agent",
    provider: "claude",
    model: "opus",
    modeId: "bypassPermissions",
    thinkingOptionId: null,
    stoppedAt: "2026-12-17T10:00:00.000Z",
    baselineUserMessageAt: "2026-12-17T09:59:00.000Z",
    resetAt: "2026-12-17T14:00:00.000Z",
    dueAt: "2026-12-17T14:02:00.000Z",
    attempts: 0,
    usageFailures: 0,
    backoffMinutes: null,
    state: "waiting",
    ...overrides,
  };
}

test("the default path is under PASEO_HOME or ~/.paseo", () => {
  assert.equal(defaultStorePath({ PASEO_HOME: "/data/paseo" }), "/data/paseo/plugin-data/platform-resume/state.json");
  assert.match(defaultStorePath({}), /\.paseo\/plugin-data\/platform-resume\/state\.json$/);
});

test("a missing file loads as an empty state", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  assert.deepEqual(await store.load(), { uncertain: [] });
  assert.deepEqual(store.jobs(), []);
  await cleanup();
});

test("jobs round-trip through the file, which only the daemon user can read", async () => {
  const { path, cleanup } = await tempPath();
  const first = createStore(path);
  await first.load();
  await first.put(job("a1"));
  await first.put(job("a2", { provider: "codex" }));
  assert.equal((await stat(path)).mode & 0o777, 0o600);
  const second = createStore(path);
  await second.load();
  assert.deepEqual(second.jobs().map((j) => j.agentId).sort(), ["a1", "a2"]);
  assert.equal(second.job("a2")?.provider, "codex");
  await cleanup();
});

test("one open job per agent: a new job replaces the old", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  await store.load();
  await store.put(job("a1", { attempts: 0 }));
  await store.put(job("a1", { attempts: 1 }));
  assert.equal(store.jobs().length, 1);
  assert.equal(store.job("a1")?.attempts, 1);
  await cleanup();
});

test("concurrent writes are serialized and none is lost", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  await store.load();
  await Promise.all(Array.from({ length: 20 }, (_, i) => store.put(job(`a${i}`))));
  const reread = createStore(path);
  await reread.load();
  assert.equal(reread.jobs().length, 20);
  await cleanup();
});

test("claim saves `sending` before returning and claims only once", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  await store.load();
  await store.put(job("a1"));
  const [one, two] = await Promise.all([store.claim("a1"), store.claim("a1")]);
  assert.equal(one?.state, "sending");
  assert.equal(two, null);
  const onDisk = JSON.parse(await readFile(path, "utf8"));
  assert.equal(onDisk.jobs[0].state, "sending");
  assert.equal(await store.claim("missing"), null);
  await cleanup();
});

test("after a crash, a job left in `sending` comes back as uncertain and is not resent", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  await store.load();
  await store.put(job("a1"));
  await store.put(job("a2"));
  await store.claim("a1");
  const restarted = createStore(path);
  const { uncertain } = await restarted.load();
  assert.deepEqual(uncertain.map((j) => j.agentId), ["a1"]);
  assert.deepEqual(restarted.jobs().map((j) => j.agentId), ["a2"]);
  const again = createStore(path);
  assert.deepEqual((await again.load()).uncertain, [], "reported once");
  await cleanup();
});

test("a corrupt row is dropped alone; an unreadable file starts empty", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  await store.load();
  await store.put(job("a1"));
  const file = JSON.parse(await readFile(path, "utf8"));
  file.jobs.push({ agentId: 42 });
  await writeFile(path, JSON.stringify(file));
  const logs: string[] = [];
  const reread = createStore(path, { log: (m) => logs.push(m) });
  await reread.load();
  assert.deepEqual(reread.jobs().map((j) => j.agentId), ["a1"]);
  assert.equal(logs.length, 1);
  await writeFile(path, "{not json");
  const broken = createStore(path, { log: (m) => logs.push(m) });
  assert.deepEqual(await broken.load(), { uncertain: [] });
  assert.equal(logs.length, 2);
  await cleanup();
});

test("resumes count for the daily cap and carry the stop chain to a fresh agent", async () => {
  const { path, cleanup } = await tempPath();
  let clock = new Date("2026-12-17T10:00:00.000Z");
  const store = createStore(path, { now: () => clock });
  await store.load();
  await store.put(job("old", { attempts: 1 }));
  await store.claim("old");
  const resume = await store.finishResume("old", 1, "fresh");
  assert.equal(resume.attempts, 2);
  assert.equal(store.job("old"), undefined);
  assert.equal(store.resumesInLastDay("old"), 1);
  assert.equal(store.lastResume("fresh")?.attempts, 2);
  clock = new Date("2026-12-18T10:00:01.000Z");
  assert.equal(store.resumesInLastDay("old"), 0, "older than a day");
  assert.equal(store.lastResume("nobody"), null);
  await cleanup();
});

test("a stop recorded while a resume is being sent is not deleted by it", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  await store.load();
  await store.put(job("a1"));
  const claimed = await store.claim("a1");
  await store.put(job("a1", { stoppedAt: "2026-12-17T10:05:00.000Z" }));
  await store.finishResume("a1", claimed!.attempts);
  assert.equal(store.job("a1")?.stoppedAt, "2026-12-17T10:05:00.000Z");
  await cleanup();
});

test("handovers survive a restart and are removed once done", async () => {
  const { path, cleanup } = await tempPath();
  const store = createStore(path);
  await store.load();
  await store.putHandover({ oldAgentId: "old", newAgentId: "fresh", createdAt: "2026-12-17T10:00:00.000Z" });
  const restarted = createStore(path);
  await restarted.load();
  assert.equal(restarted.handover("fresh")?.oldAgentId, "old");
  await restarted.removeHandover("fresh");
  assert.deepEqual(restarted.handovers(), []);
  await cleanup();
});
