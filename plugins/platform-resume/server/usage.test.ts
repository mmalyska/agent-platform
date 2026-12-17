import { test } from "node:test";
import assert from "node:assert/strict";
import { parseConfig } from "./config";
import type { PaseoApi } from "./paseo-types";
import type { Job } from "./store";
import { checkUsage, initialDue, judgeUsage, reschedule, type UsageListing } from "./usage";

// Compile-time: the SDK's listUsage result must fit what the check reads (fails typecheck if Paseo changes it).
export const fitsSdk = (result: Awaited<ReturnType<PaseoApi["providers"]["listUsage"]>>): UsageListing => result;

const config = parseConfig({});
type Entry = UsageListing["providers"][number];
const entry = (providerId: string, windows: Entry["windows"], status: Entry["status"] = "available"): Entry => ({
  providerId,
  status,
  windows,
});
const listing = (...providers: Entry[]): UsageListing => ({ providers });

test("renewed when no window of the provider is used up", () => {
  const l = listing(
    entry("claude", [{ id: "five_hour", usedPct: 3, resetsAt: "2026-12-17T15:00:00Z" }, { id: "weekly", usedPct: 40 }]),
    entry("codex", [{ id: "primary", usedPct: 100 }]),
  );
  assert.deepEqual(judgeUsage(l, "claude"), { kind: "renewed" });
  assert.deepEqual(judgeUsage(l, "claude/opus"), { kind: "renewed" });
});

test("not yet while a window is used up; the latest reset of the used-up windows decides", () => {
  const l = listing(
    entry("codex", [
      { id: "primary", usedPct: 100, resetsAt: "2026-12-17T15:00:00Z" },
      { id: "secondary", remainingPct: 0, resetsAt: "2026-12-20T09:00:00Z" },
      { id: "other", usedPct: 20, resetsAt: "2026-12-30T00:00:00Z" },
    ]),
  );
  assert.deepEqual(judgeUsage(l, "codex"), {
    kind: "not-yet",
    resetsAt: "2026-12-20T09:00:00.000Z",
    windows: ["primary", "secondary"],
  });
  const noTime = listing(entry("codex", [{ id: "primary", usedPct: 100 }]));
  assert.deepEqual(judgeUsage(noTime, "codex"), { kind: "not-yet", resetsAt: null, windows: ["primary"] });
});

test("unknown when the listing cannot say", () => {
  assert.deepEqual(judgeUsage(listing(entry("codex", [])), "claude"), { kind: "unknown", reason: "no-report" });
  assert.equal(
    (judgeUsage(listing(entry("claude", [{ id: "a", usedPct: 1 }]), entry("claude", [{ id: "b", usedPct: 1 }])), "claude") as {
      reason: string;
    }).reason,
    "ambiguous",
  );
  assert.equal((judgeUsage(listing(entry("claude", [], "unavailable")), "claude") as { reason: string }).reason, "unavailable");
  assert.equal((judgeUsage(listing(entry("claude", [], "error")), "claude") as { reason: string }).reason, "error");
  assert.deepEqual(judgeUsage(listing(entry("claude", [{ id: "a", usedPct: null }])), "claude"), {
    kind: "unknown",
    reason: "no-windows",
  });
});

test("a throwing or hanging listUsage is unknown, never an exception", async () => {
  const failed = await checkUsage(() => Promise.reject(new Error("boom")), "claude");
  assert.deepEqual(failed, { kind: "unknown", reason: "call-failed", detail: "boom" });
  const hung = await checkUsage(() => new Promise<UsageListing>(() => {}), "claude", 20);
  assert.equal((hung as { reason: string }).reason, "call-failed");
  const ok = await checkUsage(async () => listing(entry("claude", [{ id: "a", usedPct: 1 }])), "claude");
  assert.deepEqual(ok, { kind: "renewed" });
});

test("the first due time: stated reset plus grace, else the first backoff step", () => {
  const stopped = new Date("2026-12-17T10:00:00Z");
  assert.deepEqual(initialDue(new Date("2026-12-17T14:00:00Z"), stopped, config), {
    dueAt: new Date("2026-12-17T14:02:00Z"),
    backoffMinutes: null,
  });
  assert.deepEqual(initialDue(null, stopped, config), { dueAt: new Date("2026-12-17T10:15:00Z"), backoffMinutes: 15 });
  assert.deepEqual(initialDue(new Date("2026-12-17T09:00:00Z"), stopped, config).backoffMinutes, 15, "a past reset");
});

const job: Job = {
  agentId: "a1",
  workspaceId: "w1",
  cwd: "/r",
  title: null,
  provider: "claude",
  model: null,
  modeId: null,
  thinkingOptionId: null,
  stoppedAt: "2026-12-17T10:00:00.000Z",
  baselineUserMessageAt: null,
  resetAt: null,
  dueAt: "2026-12-17T10:15:00.000Z",
  attempts: 0,
  usageFailures: 0,
  backoffMinutes: 15,
  state: "sending",
};
const now = new Date("2026-12-17T10:15:00Z");

test("not yet with a reported reset waits for it plus grace and clears failures", () => {
  const { job: next, pushFailure } = reschedule({ ...job, usageFailures: 2 }, { kind: "not-yet", resetsAt: "2026-12-17T14:00:00Z", windows: ["w"] }, now, config);
  assert.equal(next.dueAt, "2026-12-17T14:02:00.000Z");
  assert.equal(next.backoffMinutes, null);
  assert.equal(next.usageFailures, 0);
  assert.equal(next.state, "waiting");
  assert.equal(next.attempts, 0, "waiting is not an attempt");
  assert.equal(pushFailure, false);
});

test("not yet without a usable reset backs off, doubling to the maximum", () => {
  let current = { ...job, backoffMinutes: null as number | null };
  const steps: number[] = [];
  for (let i = 0; i < 6; i++) {
    current = reschedule(current, { kind: "not-yet", resetsAt: null, windows: ["w"] }, now, config).job;
    steps.push(current.backoffMinutes!);
  }
  assert.deepEqual(steps, [15, 30, 60, 120, 120, 120]);
  const past = reschedule(job, { kind: "not-yet", resetsAt: "2026-12-17T09:00:00Z", windows: ["w"] }, now, config).job;
  assert.equal(past.backoffMinutes, 30);
});

test("unknown backs off, counts failures and asks for one push when the threshold is reached", () => {
  let current = { ...job, backoffMinutes: null as number | null };
  const pushes: boolean[] = [];
  for (let i = 0; i < 5; i++) {
    const r = reschedule(current, { kind: "unknown", reason: "call-failed" }, now, config);
    current = r.job;
    pushes.push(r.pushFailure);
  }
  assert.deepEqual(pushes, [false, false, true, false, false]);
  assert.equal(current.usageFailures, 5);
  assert.equal(current.attempts, 0, "failures never use up the cap");
});
