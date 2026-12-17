import { mkdir, readFile, rename, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { z } from "zod";

const DAY_MS = 24 * 60 * 60 * 1000;

const JobSchema = z.object({
  agentId: z.string().min(1),
  workspaceId: z.string().nullable(),
  cwd: z.string(),
  title: z.string().nullable(),
  provider: z.string().min(1),
  model: z.string().nullable(),
  modeId: z.string().nullable(),
  thinkingOptionId: z.string().nullable(),
  /** When the stopped turn ended (the hook fired), on the daemon host's clock. */
  stoppedAt: z.string(),
  baselineUserMessageAt: z.string().nullable(),
  /** Reset time stated in the limit notice, if any. */
  resetAt: z.string().nullable(),
  /** When the job is next looked at. */
  dueAt: z.string(),
  attempts: z.number().int().nonnegative(),
  usageFailures: z.number().int().nonnegative(),
  /** Current backoff step in minutes, when the job waits without a known reset time. */
  backoffMinutes: z.number().int().positive().nullable(),
  /** `sending` is saved before any prompt or agent creation, so a crash never sends twice. */
  state: z.enum(["waiting", "sending"]),
});
export type Job = z.infer<typeof JobSchema>;

const HandoverSchema = z.object({
  oldAgentId: z.string().min(1),
  newAgentId: z.string().min(1),
  createdAt: z.string(),
});
export type Handover = z.infer<typeof HandoverSchema>;

/** One resume. `attempts` counts resumes in the same stop chain, including this one; a fresh agent inherits it. */
const ResumeSchema = z.object({ agentId: z.string().min(1), at: z.string(), attempts: z.number().int().positive() });
export type Resume = z.infer<typeof ResumeSchema>;

const FileSchema = z.object({
  version: z.literal(1),
  jobs: z.array(z.unknown()),
  handovers: z.array(z.unknown()).default([]),
  resumes: z.array(z.unknown()).default([]),
});

interface State {
  jobs: Map<string, Job>;
  handovers: Map<string, Handover>;
  resumes: Array<z.infer<typeof ResumeSchema>>;
}

export function defaultStorePath(env: Record<string, string | undefined> = process.env): string {
  const home = env.PASEO_HOME || join(homedir(), ".paseo");
  return join(home, "plugin-data", "platform-resume", "state.json");
}

export interface StoreOptions {
  now?: () => Date;
  log?: (message: string) => void;
}

/**
 * The plugin's durable state in one file, readable only by the daemon user. Hooks and the timer share one process;
 * a promise chain serializes every read-modify-write.
 */
export function createStore(path = defaultStorePath(), options: StoreOptions = {}) {
  const now = options.now ?? (() => new Date());
  const log = options.log ?? (() => {});
  let state: State = { jobs: new Map(), handovers: new Map(), resumes: [] };
  let tail: Promise<unknown> = Promise.resolve();

  function serialize<T>(work: () => Promise<T>): Promise<T> {
    const result = tail.then(work, work);
    tail = result.catch(() => undefined);
    return result;
  }

  function parseRows<T>(rows: unknown[], schema: z.ZodType<T>, kind: string): T[] {
    const out: T[] = [];
    for (const row of rows) {
      const parsed = schema.safeParse(row);
      if (parsed.success) out.push(parsed.data);
      else log(`platform-resume: dropped an unreadable ${kind} row from ${path}`);
    }
    return out;
  }

  async function persist(): Promise<void> {
    const cutoff = now().getTime() - 2 * DAY_MS;
    state.resumes = state.resumes.filter((r) => Date.parse(r.at) >= cutoff);
    const body = JSON.stringify(
      { version: 1, jobs: [...state.jobs.values()], handovers: [...state.handovers.values()], resumes: state.resumes },
      null,
      2,
    );
    await mkdir(dirname(path), { recursive: true, mode: 0o700 });
    const temp = `${path}.${process.pid}.tmp`;
    await writeFile(temp, body + "\n", { mode: 0o600 });
    await rename(temp, path);
  }

  return {
    path,

    /**
     * Reads the file. Jobs left in `sending` by a crash are removed and returned as `uncertain`: the prompt may or may
     * not have gone out, so the plugin reports them and never resends.
     */
    load(): Promise<{ uncertain: Job[] }> {
      return serialize(async () => {
        let text: string;
        try {
          text = await readFile(path, "utf8");
        } catch (error) {
          if ((error as NodeJS.ErrnoException).code === "ENOENT") return { uncertain: [] };
          throw error;
        }
        let file: z.infer<typeof FileSchema>;
        try {
          file = FileSchema.parse(JSON.parse(text));
        } catch {
          log(`platform-resume: ${path} is unreadable; starting with an empty state`);
          return { uncertain: [] };
        }
        const jobs = parseRows(file.jobs, JobSchema, "job");
        const uncertain = jobs.filter((job) => job.state === "sending");
        state = {
          jobs: new Map(jobs.filter((job) => job.state === "waiting").map((job) => [job.agentId, job])),
          handovers: new Map(parseRows(file.handovers, HandoverSchema, "handover").map((h) => [h.newAgentId, h])),
          resumes: parseRows(file.resumes, ResumeSchema, "resume"),
        };
        if (uncertain.length > 0) await persist();
        return { uncertain };
      });
    },

    jobs(): Job[] {
      return [...state.jobs.values()];
    },

    job(agentId: string): Job | undefined {
      return state.jobs.get(agentId);
    },

    /** Saves a job; one open job per agent, so a new one replaces the old. */
    put(job: Job): Promise<void> {
      return serialize(async () => {
        state.jobs.set(job.agentId, JobSchema.parse(job));
        await persist();
      });
    },

    remove(agentId: string): Promise<void> {
      return serialize(async () => {
        if (state.jobs.delete(agentId)) await persist();
      });
    },

    /** Moves a waiting job to `sending` and saves it before returning; `null` if there is no waiting job. */
    claim(agentId: string): Promise<Job | null> {
      return serialize(async () => {
        const job = state.jobs.get(agentId);
        if (!job || job.state !== "waiting") return null;
        const claimed: Job = { ...job, state: "sending" };
        state.jobs.set(agentId, claimed);
        await persist();
        return claimed;
      });
    },

    /**
     * Ends a claimed job after a resume was sent and records it, for the daily cap and the per-stop chain. A fresh
     * agent gets the same record, so a new limit stop on it continues the old agent's chain instead of starting at 0.
     */
    finishResume(agentId: string, attemptsBefore: number, freshAgentId?: string): Promise<Resume> {
      return serialize(async () => {
        // Only the claimed job ends here: a new stop recorded while the resume was being sent stays.
        if (state.jobs.get(agentId)?.state === "sending") state.jobs.delete(agentId);
        const at = now().toISOString();
        const resume: Resume = { agentId, at, attempts: attemptsBefore + 1 };
        state.resumes.push(resume);
        if (freshAgentId) state.resumes.push({ ...resume, agentId: freshAgentId });
        await persist();
        return resume;
      });
    },

    resumesInLastDay(agentId: string): number {
      const cutoff = now().getTime() - DAY_MS;
      return state.resumes.filter((r) => r.agentId === agentId && Date.parse(r.at) > cutoff).length;
    },

    /** The agent's latest resume, so a new stop right after it continues the chain toward the per-stop cap. */
    lastResume(agentId: string): Resume | null {
      const mine = state.resumes.filter((r) => r.agentId === agentId);
      return mine.length > 0 ? mine.reduce((a, b) => (Date.parse(b.at) >= Date.parse(a.at) ? b : a)) : null;
    },

    putHandover(handover: Handover): Promise<void> {
      return serialize(async () => {
        state.handovers.set(handover.newAgentId, HandoverSchema.parse(handover));
        await persist();
      });
    },

    handover(newAgentId: string): Handover | undefined {
      return state.handovers.get(newAgentId);
    },

    handovers(): Handover[] {
      return [...state.handovers.values()];
    },

    removeHandover(newAgentId: string): Promise<void> {
      return serialize(async () => {
        if (state.handovers.delete(newAgentId)) await persist();
      });
    },
  };
}

export type Store = ReturnType<typeof createStore>;
