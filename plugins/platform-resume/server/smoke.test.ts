import { test } from "node:test";
import assert from "node:assert/strict";
import contribute from "../index.server";

test("the entry point returns a cleanup function", () => {
  const cleanup = contribute({} as never);
  assert.equal(typeof cleanup, "function");
  cleanup();
});
