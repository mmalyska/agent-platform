import type { PluginServerContext } from "@getpaseo/plugin/server";
import { loadConfig } from "./server/config";
import { createNotifier } from "./server/notify";
import { fromPaseo } from "./server/paseo-adapter";
import type { PaseoApi } from "./server/paseo-types";
import { runGit } from "./server/prompt";
import { createRuntime } from "./server/runtime";
import { createStore } from "./server/store";

const TICK_MS = 60_000;
const log = (message: string) => console.error(`[platform-resume] ${message}`);

/**
 * Auto resume and continuity after subscription usage limits (docs/plans/resume-plugin/spec.md). Hooks return at once
 * and leave the work to the runtime, so they never hold up the daemon.
 */
export default function contribute(server: PluginServerContext) {
  // An invalid config throws here: the plugin fails to start, and a daemon that requires it stops visibly.
  const config = loadConfig();
  const launchEnv = new Map<string, Record<string, string>>();
  const runtime = createRuntime({
    store: createStore(undefined, { log }),
    config,
    notify: createNotifier({ url: config.ntfy.url ?? process.env.NTFY_URL, token: process.env.NTFY_TOKEN, log }),
    git: runGit,
    envFor: (agentId) => ({ ...process.env, ...launchEnv.get(agentId) }),
    log,
  });
  const attach = (paseo: PaseoApi) => runtime.attach(fromPaseo(paseo));
  const report = (what: string) => (error: unknown) => log(`${what} failed: ${String(error)}`);

  void runtime.recover().catch(report("recovery"));

  const removers = [
    server.addHook("agent.open.before", async ({ request }, { paseo }) => {
      attach(paseo);
      launchEnv.set(request.agentId, { ...request.env });
      return undefined;
    }),
    server.addHook("agent.turn.after", async (event, { paseo }) => {
      attach(paseo);
      void runtime.onTurnAfter(event).catch(report("turn.after"));
    }),
    server.addHook("agent.turn.before", async ({ agent }, { paseo }) => {
      attach(paseo);
      void runtime.onTurnBefore(agent.id).catch(report("turn.before"));
    }),
    server.addHook("agent.create.after", async (_event, { paseo }) => attach(paseo)),
    server.addHook("agent.permission.before", async (_event, { paseo }) => attach(paseo)),
    server.addHook("agent.archive.after", async ({ agent }, { paseo }) => {
      attach(paseo);
      launchEnv.delete(agent.id);
    }),
  ];

  const timer = setInterval(() => void runtime.tick().catch(report("tick")), TICK_MS);
  timer.unref?.();

  return () => {
    clearInterval(timer);
    for (const remove of removers) remove();
  };
}
