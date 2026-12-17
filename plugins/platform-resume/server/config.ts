import { readFileSync } from "node:fs";
import { z } from "zod";

/** Environment variable naming the optional config file (an absolute path). */
export const CONFIG_ENV = "PLATFORM_RESUME_CONFIG";

const DEFAULT_CONTINUE_PROMPT =
  "Your last turn was stopped by a usage limit, which has now renewed. Continue the unfinished work from where it stopped.";

const DEFAULT_FRESH_PROMPT = [
  "You continue work that another agent started; it was stopped by a usage limit and its prompt cache has expired.",
  "Repository: {repository}. Branch: {branch}.",
  "Read the repository's instructions (AGENTS.md) first, then the state file they name for this branch, and continue",
  "from its next step. If there is no state file, say so and work from the git state below.",
  "",
  "The stopped agent: {oldAgentTitle} ({oldAgentId}). Its last request from the owner:",
  "{lastRequest}",
  "",
  "git status --short:",
  "{gitStatus}",
  "",
  "Last commits:",
  "{recentCommits}",
].join("\n");

const minutes = z.number().int().positive();

export const ConfigSchema = z
  .object({
    /** Which agents are resumed (spec item 9). Scheduled runs are only reported when off. */
    coverage: z
      .object({
        interactive: z.boolean().default(true),
        scheduled: z.boolean().default(false),
        background: z.boolean().default(false),
        subagents: z.boolean().default(false),
      })
      .strict()
      .prefault({}),
    /** Provider IDs the plugin acts on. */
    providers: z.array(z.enum(["claude", "codex"])).min(1).default(["claude", "codex"]),
    /** A stop younger than this is continued in the same session; older ones start a fresh agent. */
    cacheWindowMinutes: minutes.max(60).default(55),
    /** Wait after a reset time stated in the limit notice before checking usage. */
    graceMinutes: z.number().int().nonnegative().default(2),
    /** Retry interval when no reset time is known or a usage check fails; doubles up to the maximum. */
    backoff: z
      .object({
        initialMinutes: minutes.default(15),
        maxMinutes: minutes.default(120),
      })
      .strict()
      .prefault({})
      .refine((b) => b.maxMinutes >= b.initialMinutes, {
        message: "backoff.maxMinutes must be at least backoff.initialMinutes",
      }),
    caps: z
      .object({
        /** Resumes for one stop, counting each new limit stop right after a resume. */
        perStop: z.number().int().positive().default(3),
        /** Resumes per agent per day. */
        perAgentPerDay: z.number().int().positive().default(4),
      })
      .strict()
      .prefault({}),
    /** Failed usage checks in a row before one push says so. */
    usageFailuresBeforePush: z.number().int().positive().default(3),
    prompts: z
      .object({
        continue: z.string().min(1).default(DEFAULT_CONTINUE_PROMPT),
        fresh: z.string().min(1).default(DEFAULT_FRESH_PROMPT),
      })
      .strict()
      .prefault({}),
    ntfy: z
      .object({
        /** Topic URL; when absent, NTFY_URL from the daemon environment. The token is only read from NTFY_TOKEN. */
        url: z.url({ protocol: /^https?$/ }).optional(),
      })
      .strict()
      .prefault({}),
  })
  .strict();

export type Config = z.infer<typeof ConfigSchema>;

export class ConfigError extends Error {
  override name = "ConfigError";
}

/** Parses a config object; `{}` gives every default of the spec. */
export function parseConfig(input: unknown): Config {
  const result = ConfigSchema.safeParse(input);
  if (!result.success) {
    throw new ConfigError(`invalid platform-resume config: ${z.prettifyError(result.error)}`);
  }
  return result.data;
}

/**
 * Loads the config. Without `PLATFORM_RESUME_CONFIG` the defaults apply. When the variable is set, the file must exist
 * and be valid JSON matching the schema: an error stops the plugin, so a daemon that requires it fails visibly.
 */
export function loadConfig(
  env: Record<string, string | undefined> = process.env,
  read: (path: string) => string = (path) => readFileSync(path, "utf8"),
): Config {
  const path = env[CONFIG_ENV];
  if (path === undefined || path === "") return parseConfig({});
  let text: string;
  try {
    text = read(path);
  } catch (error) {
    throw new ConfigError(`cannot read ${CONFIG_ENV}=${path}: ${(error as Error).message}`);
  }
  let json: unknown;
  try {
    json = JSON.parse(text);
  } catch (error) {
    throw new ConfigError(`${CONFIG_ENV}=${path} is not valid JSON: ${(error as Error).message}`);
  }
  return parseConfig(json);
}
