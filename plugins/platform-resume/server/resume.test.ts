import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { parseConfig } from "./config";
import { buildFreshPrompt, readGitState, renderTemplate, repositoryName, runGit, truncate } from "./prompt";
import { choosePath, completeHandover, continueAgent, providerWithModel, startFresh, type ResumeDeps } from "./resume";
import type { Job } from "./store";

const config = parseConfig({});

const job: Job = {
  agentId: "old-1",
  workspaceId: "ws-1",
  cwd: "/nonexistent",
  title: "Fix the parser",
  provider: "claude",
  model: "opus",
  modeId: "bypassPermissions",
  thinkingOptionId: "high",
  stoppedAt: "2026-12-17T10:00:00.000Z",
  baselineUserMessageAt: null,
  resetAt: null,
  dueAt: "2026-12-17T10:15:00.000Z",
  attempts: 0,
  usageFailures: 0,
  backoffMinutes: 15,
  state: "sending",
};

function fakeDeps(overrides: Partial<ResumeDeps> = {}) {
  const calls: Array<[string, ...unknown[]]> = [];
  const deps: ResumeDeps = {
    send: async (id, text) => void calls.push(["send", id, text]),
    lastUserRequest: async () => "Please fix the parser and add tests.",
    providerOptions: async () => ({ fast_mode: true }),
    createAgent: async (options) => {
      calls.push(["create", options]);
      return { id: "fresh-1" };
    },
    setMetadata: async (id, patch) => void calls.push(["setMetadata", id, patch]),
    archive: async (id) => void calls.push(["archive", id]),
    git: async (_cwd, args) => {
      const key = args.join(" ");
      if (key === "remote get-url origin") return "https://x-access-token:secret@github.com/mmalyska/agent-platform.git";
      if (key === "rev-parse --abbrev-ref HEAD") return "feat/resume-plugin-behaviour";
      if (key === "status --short") return " M server/limit.ts";
      if (key === "log --oneline -5") return "abc123 feat: something";
      return null;
    },
    ...overrides,
  };
  return { deps, calls };
}

test("within the cache window the session continues; after it a fresh agent starts", () => {
  assert.equal(choosePath(job, new Date("2026-12-17T10:54:59Z"), config), "continue");
  assert.equal(choosePath(job, new Date("2026-12-17T10:55:00Z"), config), "fresh");
  assert.equal(choosePath(job, new Date("2026-12-17T15:00:00Z"), config), "fresh");
});

test("provider and model become Paseo's provider/model form", () => {
  assert.equal(providerWithModel("claude", "opus"), "claude/opus");
  assert.equal(providerWithModel("codex", null), "codex");
  assert.equal(providerWithModel("codex/gpt-5.5", "gpt-5.5"), "codex/gpt-5.5");
});

test("continue sends the configured prompt to the same agent", async () => {
  const { deps, calls } = fakeDeps();
  await continueAgent(deps, job, config);
  assert.deepEqual(calls, [["send", "old-1", config.prompts.continue]]);
});

test("a fresh agent gets the same settings, an idempotency key and a prompt without secrets", async () => {
  const { deps, calls } = fakeDeps();
  const { newAgentId } = await startFresh(deps, job, config);
  assert.equal(newAgentId, "fresh-1");
  const [, options] = calls.find(([name]) => name === "create") as [string, Parameters<ResumeDeps["createAgent"]>[0]];
  assert.equal(options.workspaceId, "ws-1");
  assert.equal(options.provider, "claude/opus");
  assert.equal(options.modeId, "bypassPermissions");
  assert.equal(options.thinkingOptionId, "high");
  assert.deepEqual(options.options, { fast_mode: true });
  assert.equal(options.idempotencyKey, "platform-resume:old-1:2026-12-17T10:00:00.000Z");
  assert.equal(options.title, "Fix the parser (continued)");
  assert.deepEqual(options.labels, { "platform-resume.previous-agent": "old-1" });
  assert.match(options.prompt, /Repository: mmalyska\/agent-platform\. Branch: feat\/resume-plugin-behaviour\./);
  assert.match(options.prompt, /Please fix the parser and add tests\./);
  assert.match(options.prompt, / M server\/limit\.ts/);
  assert.match(options.prompt, /abc123 feat: something/);
  assert.match(options.prompt, /Fix the parser \(old-1\)/);
  assert.doesNotMatch(options.prompt, /secret|x-access-token/);
  assert.equal(calls.some(([name]) => name === "archive"), false, "the old agent is not archived at creation");
});

test("a fresh start survives missing details and fails when creation fails", async () => {
  const { deps } = fakeDeps({
    lastUserRequest: async () => {
      throw new Error("timeline unavailable");
    },
    providerOptions: async () => {
      throw new Error("x");
    },
    git: async () => null,
  });
  await startFresh(deps, job, config);
  const failing = fakeDeps({
    createAgent: async () => {
      throw new Error("provider unavailable");
    },
  });
  await assert.rejects(startFresh(failing.deps, job, config), /provider unavailable/);
  assert.equal(failing.calls.some(([name]) => name === "archive"), false);
});

test("completing a handover links the old agent, then archives it", async () => {
  const { deps, calls } = fakeDeps();
  await completeHandover(deps, { oldAgentId: "old-1", newAgentId: "fresh-1", createdAt: "x" });
  assert.deepEqual(calls, [
    ["setMetadata", "old-1", { "platform-resume.superseded-by": "fresh-1" }],
    ["archive", "old-1"],
  ]);
});

test("repository names drop credentials and hosts", () => {
  assert.equal(repositoryName("https://user:tok@github.com/mmalyska/home-ops.git"), "mmalyska/home-ops");
  assert.equal(repositoryName("git@github.com:mmalyska/home-ops.git"), "mmalyska/home-ops");
  assert.equal(repositoryName("https://github.com/mmalyska/home-ops/"), "mmalyska/home-ops");
  assert.equal(repositoryName(null), null);
  assert.equal(repositoryName("not a url"), null);
});

test("templates and truncation", () => {
  assert.equal(renderTemplate("{a} and {b} and {unknown}", { a: "1", b: "2" }), "1 and 2 and {unknown}");
  assert.equal(truncate("short", 10), "short");
  assert.match(truncate("x".repeat(30), 10), /^x{10}… \[truncated, 20 more characters\]$/);
  const prompt = buildFreshPrompt({
    template: config.prompts.fresh,
    git: { repository: "r", branch: "b", gitStatus: "(clean)", recentCommits: "(none)" },
    lastRequest: null,
    oldAgentId: "id",
    oldAgentTitle: null,
  });
  assert.match(prompt, /\(not found\)/);
  assert.match(prompt, /untitled agent \(id\)/);
});

test("git state from a real repository, and from a directory that is not one", async () => {
  const dir = await mkdtemp(join(tmpdir(), "platform-resume-git-"));
  const run = (...args: string[]) => execFileSync("git", ["-C", dir, ...args], { stdio: "ignore" });
  run("init", "-q", "-b", "feat/test");
  run("-c", "user.email=t@example.org", "-c", "user.name=t", "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "first commit");
  run("remote", "add", "origin", "https://github.com/example/repo.git");
  await writeFile(join(dir, "new.txt"), "x");
  const state = await readGitState(dir, runGit);
  assert.equal(state.repository, "example/repo");
  assert.equal(state.branch, "feat/test");
  assert.match(state.gitStatus, /\?\? new\.txt/);
  assert.match(state.recentCommits, /first commit/);
  const plain = await mkdtemp(join(tmpdir(), "platform-resume-plain-"));
  const none = await readGitState(plain, runGit);
  assert.equal(none.repository, "(not a git repository or no origin)");
  assert.equal(none.gitStatus, "(git status failed)");
  await rm(dir, { recursive: true, force: true });
  await rm(plain, { recursive: true, force: true });
});
