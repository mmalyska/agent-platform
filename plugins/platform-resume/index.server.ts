import type { PluginServerContext } from "@getpaseo/plugin/server";

// Wiring comes in T10 (docs/plans/resume-plugin/tasks.md). Until then the plugin loads and does nothing.
export default function contribute(_server: PluginServerContext) {
  return () => {};
}
