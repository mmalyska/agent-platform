const TIMEOUT_MS = 5_000;

/** Header values must be ASCII for fetch; ntfy decodes RFC 2047 encoded words, so other text is base64-encoded. */
export function headerValue(text: string): string {
  return /^[\x20-\x7e]*$/.test(text) ? text : `=?UTF-8?B?${Buffer.from(text, "utf8").toString("base64")}?=`;
}
const MAX_BODY_CHARS = 300;

export type NotifyEvent =
  | { kind: "limit-seen"; dueAt: string; resetStated: boolean }
  | { kind: "continued" }
  | { kind: "fresh-started"; newAgentId: string }
  | { kind: "fresh-failed"; error: string }
  | { kind: "archived-old"; newAgentId: string }
  | { kind: "cancelled"; reason: string }
  | { kind: "scheduled-cut"; scheduleId: string | null }
  | { kind: "usage-failing"; failures: number; detail: string }
  | { kind: "uncertain" };

interface Rendered {
  what: string;
  priority: "default" | "high";
  tags: string;
  body: string;
}

function render(event: NotifyEvent): Rendered {
  switch (event.kind) {
    case "limit-seen":
      return {
        what: "usage limit",
        priority: "default",
        tags: "hourglass",
        body: `Stopped by a usage limit. Next check ${event.dueAt}${event.resetStated ? " (reset time from the notice)" : " (no reset time stated)"}.`,
      };
    case "continued":
      return { what: "continued", priority: "default", tags: "arrow_forward", body: "The window renewed; the same session continues." };
    case "fresh-started":
      return {
        what: "fresh agent",
        priority: "default",
        tags: "sparkles",
        body: `The window renewed after the cache hour; a fresh agent (${event.newAgentId}) continues from the branch's state file.`,
      };
    case "fresh-failed":
      return { what: "fresh agent failed", priority: "high", tags: "x", body: `Could not start a fresh agent; the old one stays open. ${event.error}` };
    case "archived-old":
      return { what: "archived", priority: "default", tags: "file_cabinet", body: `Archived; continued by ${event.newAgentId}.` };
    case "cancelled":
      return { what: "not resumed", priority: "default", tags: "no_entry", body: `Not resumed: ${event.reason}.` };
    case "scheduled-cut":
      return {
        what: "schedule run cut",
        priority: "default",
        tags: "warning",
        body: `A schedule run${event.scheduleId ? ` (${event.scheduleId})` : ""} stopped on a usage limit; the next run retries.`,
      };
    case "usage-failing":
      return {
        what: "usage checks failing",
        priority: "high",
        tags: "warning",
        body: `${event.failures} usage checks in a row failed; nothing resumes until one succeeds. ${event.detail}`,
      };
    case "uncertain":
      return {
        what: "resume uncertain",
        priority: "high",
        tags: "warning",
        body: "The daemon stopped while a resume was being sent; check the agent. It is not resent.",
      };
  }
}

export interface NotifierOptions {
  /** Topic URL; the config's `ntfy.url`, else `NTFY_URL`. */
  url: string | undefined;
  token: string | undefined;
  fetch?: typeof fetch;
  log?: (message: string) => void;
}

export type Notify = (subject: string, event: NotifyEvent) => Promise<void>;

/**
 * Pushes plugin events to ntfy, in the title form of `scripts/agent-ntfy` (`<sender> - <subject>: <event>`). Without a
 * URL or token it only logs. A failed push is logged and never thrown, so it cannot block a resume.
 */
export function createNotifier(options: NotifierOptions): Notify {
  const doFetch = options.fetch ?? fetch;
  const log = options.log ?? (() => {});
  return async (subject, event) => {
    const r = render(event);
    const title = `platform-resume - ${subject}: ${r.what}`;
    if (!options.url || !options.token) {
      log(`platform-resume: no ntfy URL or token; would push "${title}"`);
      return;
    }
    try {
      const response = await doFetch(options.url, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${options.token}`,
          Title: headerValue(title),
          Priority: r.priority,
          Tags: r.tags,
        },
        body: r.body.slice(0, MAX_BODY_CHARS),
        redirect: "error",
        signal: AbortSignal.timeout(TIMEOUT_MS),
      });
      if (!response.ok) log(`platform-resume: ntfy answered ${response.status} for "${title}"`);
    } catch (error) {
      log(`platform-resume: ntfy push failed for "${title}": ${(error as Error).name}`);
    }
  };
}
