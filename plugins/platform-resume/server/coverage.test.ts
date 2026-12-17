import { test } from "node:test";
import assert from "node:assert/strict";
import { parseConfig } from "./config";
import { baseProvider, classify, decideCoverage, isApiBilled } from "./coverage";
import { checkGates, type AgentAtDelivery, type JobFacts } from "./gates";

const config = parseConfig({});

test("classes: subagent, background, scheduled, interactive", () => {
  assert.equal(classify({ provider: "claude", parentAgentId: "a1" }), "subagent");
  assert.equal(classify({ provider: "claude", labels: { "paseo.parent-agent-id": "a1" } }), "subagent");
  assert.equal(classify({ provider: "claude", parentAgentId: "a1", background: true }), "subagent");
  assert.equal(classify({ provider: "claude", background: true }), "background");
  assert.equal(classify({ provider: "claude", labels: { "paseo.schedule-id": "s1" } }), "scheduled");
  assert.equal(classify({ provider: "claude", parentAgentId: " ", labels: { "paseo.schedule-id": "" } }), "interactive");
  assert.equal(classify({ provider: "claude" }), "interactive");
});

test("provider IDs lose their model suffix", () => {
  assert.equal(baseProvider("codex/gpt-5.5"), "codex");
  assert.equal(baseProvider("Claude"), "claude");
});

test("API-billed routes are recognised per provider", () => {
  assert.equal(isApiBilled("claude", { ANTHROPIC_BASE_URL: "https://openrouter.ai/api" }), true);
  assert.equal(isApiBilled("claude", { ANTHROPIC_API_KEY: "x" }), true);
  assert.equal(isApiBilled("claude", { OPENAI_API_KEY: "x" }), false);
  assert.equal(isApiBilled("codex/gpt-5.5", { OPENAI_BASE_URL: "https://example.org" }), true);
  assert.equal(isApiBilled("codex", { ANTHROPIC_API_KEY: "x", OPENAI_API_KEY: "" }), false);
});

test("default coverage: interactive resumes, schedule runs are reported, the rest is ignored", () => {
  assert.deepEqual(decideCoverage({ provider: "claude" }, config, {}), { action: "resume", agentClass: "interactive" });
  assert.deepEqual(decideCoverage({ provider: "codex", labels: { "paseo.schedule-id": "s" } }, config, {}), {
    action: "report",
    agentClass: "scheduled",
    reason: "scheduled-run",
  });
  assert.deepEqual(decideCoverage({ provider: "claude", background: true }, config, {}), {
    action: "ignore",
    agentClass: "background",
    reason: "class-off",
  });
  assert.deepEqual(decideCoverage({ provider: "claude", parentAgentId: "p" }, config, {}), {
    action: "ignore",
    agentClass: "subagent",
    reason: "class-off",
  });
});

test("class switches in the config", () => {
  const all = parseConfig({ coverage: { interactive: false, scheduled: true, background: true, subagents: true } });
  assert.equal(decideCoverage({ provider: "claude" }, all, {}).action, "ignore");
  assert.equal(decideCoverage({ provider: "claude", labels: { "paseo.schedule-id": "s" } }, all, {}).action, "resume");
  assert.equal(decideCoverage({ provider: "claude", background: true }, all, {}).action, "resume");
  assert.equal(decideCoverage({ provider: "claude", parentAgentId: "p" }, all, {}).action, "resume");
});

test("the metadata switch wins over the class, but never over provider or API route", () => {
  const on = { "platform-resume.enabled": true };
  const off = { "platform-resume.enabled": false };
  assert.equal(decideCoverage({ provider: "claude", background: true, metadata: on }, config, {}).action, "resume");
  assert.deepEqual(decideCoverage({ provider: "claude", metadata: off }, config, {}), {
    action: "ignore",
    agentClass: "interactive",
    reason: "switched-off",
  });
  assert.equal(decideCoverage({ provider: "claude", metadata: { "platform-resume.enabled": "yes" } }, config, {}).action, "resume");
  assert.deepEqual(decideCoverage({ provider: "opencode", metadata: on }, config, {}), {
    action: "ignore",
    agentClass: null,
    reason: "provider-not-covered",
  });
  assert.deepEqual(decideCoverage({ provider: "claude", metadata: on }, config, { ANTHROPIC_BASE_URL: "x" }), {
    action: "ignore",
    agentClass: "interactive",
    reason: "api-billed",
  });
});

test("a provider left out of the config is not covered", () => {
  const claudeOnly = parseConfig({ providers: ["claude"] });
  assert.equal(decideCoverage({ provider: "codex" }, claudeOnly, {}).action, "ignore");
});

const job: JobFacts = { provider: "claude", model: "opus", baselineUserMessageAt: "2026-12-17T10:00:00Z", attempts: 0 };
const agent: AgentAtDelivery = {
  provider: "claude",
  model: "opus",
  archivedAt: null,
  lastUserMessageAt: "2026-12-17T10:00:00Z",
  pendingPermissions: [],
  attentionReason: null,
};
const ctx = { config, env: {}, resumesInLastDay: 0 };

test("all gates pass for an untouched covered agent", () => {
  assert.deepEqual(checkGates(job, agent, ctx), { pass: true });
});

test("each gate cancels with its reason", () => {
  const cases: Array<[string, JobFacts, AgentAtDelivery | null, typeof ctx]> = [
    ["agent-gone", job, null, ctx],
    ["archived", job, { ...agent, archivedAt: "2026-12-17T11:00:00Z" }, ctx],
    ["owner-wrote", job, { ...agent, lastUserMessageAt: "2026-12-17T10:30:00Z" }, ctx],
    ["owner-wrote", { ...job, baselineUserMessageAt: null }, { ...agent, lastUserMessageAt: "2026-12-17T10:30:00Z" }, ctx],
    ["permission-pending", job, { ...agent, pendingPermissions: [{ id: "p" }] }, ctx],
    ["permission-pending", job, { ...agent, attentionReason: "permission" }, ctx],
    ["provider-changed", job, { ...agent, provider: "codex" }, ctx],
    ["model-changed", job, { ...agent, model: "sonnet" }, ctx],
    ["api-billed", job, agent, { ...ctx, env: { ANTHROPIC_AUTH_TOKEN: "x" } }],
    ["switched-off", job, { ...agent, metadata: { "platform-resume.enabled": false } }, ctx],
    ["class-off", job, { ...agent, background: true }, ctx],
    ["scheduled-run", job, { ...agent, labels: { "paseo.schedule-id": "s" } }, ctx],
    ["cap-per-stop", { ...job, attempts: 3 }, agent, ctx],
    ["cap-per-day", job, agent, { ...ctx, resumesInLastDay: 4 }],
  ];
  for (const [reason, j, a, c] of cases) {
    assert.deepEqual(checkGates(j, a, c), { pass: false, reason }, reason);
  }
});

test("an earlier message and an unknown model do not cancel", () => {
  assert.deepEqual(checkGates(job, { ...agent, lastUserMessageAt: "2026-12-17T09:00:00Z" }, ctx), { pass: true });
  assert.deepEqual(checkGates({ ...job, model: null }, { ...agent, model: "sonnet" }, ctx), { pass: true });
  assert.deepEqual(checkGates(job, { ...agent, model: null }, ctx), { pass: true });
  assert.deepEqual(checkGates(job, { ...agent, provider: "claude/opus" }, ctx), { pass: true });
});
