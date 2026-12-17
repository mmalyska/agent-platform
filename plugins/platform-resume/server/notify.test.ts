import { test } from "node:test";
import assert from "node:assert/strict";
import { createNotifier, headerValue, type NotifyEvent } from "./notify";

type Call = { url: string; init: RequestInit };

function fakeFetch(status = 200, fail?: Error) {
  const calls: Call[] = [];
  const impl = (async (url: string, init: RequestInit) => {
    calls.push({ url, init });
    if (fail) throw fail;
    return new Response(null, { status });
  }) as unknown as typeof fetch;
  return { impl, calls };
}

const events: NotifyEvent[] = [
  { kind: "limit-seen", dueAt: "2026-12-17T14:02:00Z", resetStated: true },
  { kind: "continued" },
  { kind: "fresh-started", newAgentId: "fresh-1" },
  { kind: "fresh-failed", error: "provider unavailable" },
  { kind: "archived-old", newAgentId: "fresh-1" },
  { kind: "cancelled", reason: "owner-wrote" },
  { kind: "scheduled-cut", scheduleId: "s1" },
  { kind: "usage-failing", failures: 3, detail: "listUsage timed out" },
  { kind: "uncertain" },
];

test("each event is one POST with bearer token, title, priority and tags", async () => {
  const { impl, calls } = fakeFetch();
  const notify = createNotifier({ url: "https://ntfy.example.org/agents", token: "tok", fetch: impl });
  for (const event of events) await notify("Fix the parser", event);
  assert.equal(calls.length, events.length);
  for (const { url, init } of calls) {
    const headers = init.headers as Record<string, string>;
    assert.equal(url, "https://ntfy.example.org/agents");
    assert.equal(init.method, "POST");
    assert.equal(init.redirect, "error");
    assert.ok(init.signal, "has a timeout signal");
    assert.equal(headers.Authorization, "Bearer tok");
    assert.match(headers.Title!, /^platform-resume - Fix the parser: /);
    assert.match(headers.Priority!, /^(default|high)$/);
    assert.ok(headers.Tags);
    assert.ok(String(init.body).length > 0 && String(init.body).length <= 300);
  }
  const titles = calls.map((c) => (c.init.headers as Record<string, string>).Title);
  assert.ok(titles.includes("platform-resume - Fix the parser: usage limit"));
  assert.ok(titles.includes("platform-resume - Fix the parser: not resumed"));
  assert.match(String(calls[5]!.init.body), /owner-wrote/);
});

test("problems get high priority", async () => {
  const { impl, calls } = fakeFetch();
  const notify = createNotifier({ url: "https://n/a", token: "t", fetch: impl });
  await notify("x", { kind: "usage-failing", failures: 3, detail: "d" });
  await notify("x", { kind: "continued" });
  assert.deepEqual(calls.map((c) => (c.init.headers as Record<string, string>).Priority), ["high", "default"]);
});

test("without URL or token nothing is sent, and the log never holds the token", async () => {
  const logs: string[] = [];
  const { impl, calls } = fakeFetch();
  await createNotifier({ url: undefined, token: "tok-secret", fetch: impl, log: (m) => logs.push(m) })("s", { kind: "continued" });
  await createNotifier({ url: "https://n/a", token: undefined, fetch: impl, log: (m) => logs.push(m) })("s", { kind: "continued" });
  assert.equal(calls.length, 0);
  assert.equal(logs.length, 2);
  assert.ok(logs.every((l) => !l.includes("tok-secret")));
});

test("a failing or refusing ntfy is logged, never thrown, and never logs the token", async () => {
  const logs: string[] = [];
  const refused = fakeFetch(403);
  await createNotifier({ url: "https://n/a", token: "tok-secret", fetch: refused.impl, log: (m) => logs.push(m) })("s", { kind: "continued" });
  const broken = fakeFetch(200, new Error("connect ECONNREFUSED with tok-secret"));
  await createNotifier({ url: "https://n/a", token: "tok-secret", fetch: broken.impl, log: (m) => logs.push(m) })("s", { kind: "continued" });
  assert.equal(logs.length, 2);
  assert.match(logs[0]!, /403/);
  assert.ok(logs.every((l) => !l.includes("tok-secret")), "error messages are not logged verbatim");
});

test("non-ASCII titles are RFC 2047 encoded", () => {
  assert.equal(headerValue("plain title"), "plain title");
  const encoded = headerValue("Poprawić parser");
  assert.match(encoded, /^=\?UTF-8\?B\?.+\?=$/);
  assert.equal(Buffer.from(encoded.slice(10, -2), "base64").toString("utf8"), "Poprawić parser");
});
