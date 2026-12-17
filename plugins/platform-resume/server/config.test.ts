import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ConfigError, loadConfig, parseConfig } from "./config";

test("an empty object gives the spec's defaults", () => {
  const config = parseConfig({});
  assert.deepEqual(config.coverage, { interactive: true, scheduled: false, background: false, subagents: false });
  assert.deepEqual(config.providers, ["claude", "codex"]);
  assert.equal(config.cacheWindowMinutes, 55);
  assert.equal(config.graceMinutes, 2);
  assert.deepEqual(config.backoff, { initialMinutes: 15, maxMinutes: 120 });
  assert.deepEqual(config.caps, { perStop: 3, perAgentPerDay: 4 });
  assert.equal(config.usageFailuresBeforePush, 3);
  assert.match(config.prompts.continue, /usage limit/);
  assert.match(config.prompts.fresh, /\{lastRequest\}/);
  assert.equal(config.ntfy.url, undefined);
});

test("a partial override keeps the other defaults, also inside nested objects", () => {
  const config = parseConfig({ coverage: { scheduled: true }, caps: { perAgentPerDay: 2 } });
  assert.deepEqual(config.coverage, { interactive: true, scheduled: true, background: false, subagents: false });
  assert.deepEqual(config.caps, { perStop: 3, perAgentPerDay: 2 });
  assert.equal(config.cacheWindowMinutes, 55);
});

test("invalid values are rejected", () => {
  for (const bad of [
    { cacheWindowMinutes: 0 },
    { cacheWindowMinutes: 61 },
    { graceMinutes: -1 },
    { providers: [] },
    { providers: ["openrouter"] },
    { backoff: { initialMinutes: 30, maxMinutes: 10 } },
    { caps: { perStop: 1.5 } },
    { ntfy: { url: "ftp://example.org/agents" } },
    { prompts: { continue: "" } },
    { unknownKey: true },
    { coverage: { interactiv: true } },
  ]) {
    assert.throws(() => parseConfig(bad), ConfigError, JSON.stringify(bad));
  }
});

test("without PLATFORM_RESUME_CONFIG the defaults apply and no file is read", () => {
  const config = loadConfig({}, () => {
    throw new Error("must not read");
  });
  assert.deepEqual(config, parseConfig({}));
});

test("the file named by PLATFORM_RESUME_CONFIG is read and merged with the defaults", () => {
  const config = loadConfig({ PLATFORM_RESUME_CONFIG: "/etc/x.json" }, (path) => {
    assert.equal(path, "/etc/x.json");
    return JSON.stringify({ cacheWindowMinutes: 40 });
  });
  assert.equal(config.cacheWindowMinutes, 40);
  assert.equal(config.graceMinutes, 2);
});

test("a missing, unparsable or invalid file is an error", () => {
  const env = { PLATFORM_RESUME_CONFIG: "/nope.json" };
  assert.throws(
    () =>
      loadConfig(env, () => {
        throw new Error("ENOENT");
      }),
    /cannot read PLATFORM_RESUME_CONFIG=\/nope.json/,
  );
  assert.throws(() => loadConfig(env, () => "{"), /not valid JSON/);
  assert.throws(() => loadConfig(env, () => '{"cacheWindowMinutes": 0}'), ConfigError);
});

test("config/example.json lists exactly the defaults", () => {
  const example = JSON.parse(readFileSync(new URL("../config/example.json", import.meta.url), "utf8"));
  assert.deepEqual(example, JSON.parse(JSON.stringify(parseConfig({}))));
});
