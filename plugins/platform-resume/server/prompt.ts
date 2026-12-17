import { execFile } from "node:child_process";

const GIT_TIMEOUT_MS = 5_000;
const MAX_REQUEST_CHARS = 2_000;
const MAX_STATUS_LINES = 40;

/** Runs `git <args>` in `cwd` without a shell; resolves to trimmed stdout, or `null` on any failure. */
export type GitRunner = (cwd: string, args: readonly string[]) => Promise<string | null>;

export const runGit: GitRunner = (cwd, args) =>
  new Promise((resolve) => {
    execFile(
      "git",
      ["-C", cwd, ...args],
      { timeout: GIT_TIMEOUT_MS, maxBuffer: 256 * 1024, env: { ...process.env, GIT_TERMINAL_PROMPT: "0", GIT_OPTIONAL_LOCKS: "0" } },
      (error, stdout) => resolve(error ? null : stdout.trim()),
    );
  });

/**
 * `owner/repo` from a remote URL, dropping any credentials or host details so nothing secret reaches a prompt.
 * Unknown shapes give `null`.
 */
export function repositoryName(remoteUrl: string | null): string | null {
  if (!remoteUrl) return null;
  const match = /[/:]([^/:@\s]+)\/([^/\s]+?)(?:\.git)?\/?$/.exec(remoteUrl.trim());
  return match ? `${match[1]}/${match[2]}` : null;
}

export function truncate(text: string, max: number): string {
  const trimmed = text.trim();
  return trimmed.length <= max ? trimmed : `${trimmed.slice(0, max)}… [truncated, ${trimmed.length - max} more characters]`;
}

export interface GitState {
  repository: string;
  branch: string;
  gitStatus: string;
  recentCommits: string;
}

/** The worktree's git state for the fresh-start prompt; every part degrades to a plain note instead of failing. */
export async function readGitState(cwd: string, git: GitRunner = runGit): Promise<GitState> {
  const [remote, branch, status, log] = await Promise.all([
    git(cwd, ["remote", "get-url", "origin"]),
    git(cwd, ["rev-parse", "--abbrev-ref", "HEAD"]),
    git(cwd, ["status", "--short"]),
    git(cwd, ["log", "--oneline", "-5"]),
  ]);
  const statusLines = status === null ? null : status.split("\n").filter((l) => l.trim() !== "");
  return {
    repository: repositoryName(remote) ?? (remote === null ? "(not a git repository or no origin)" : "(unrecognised remote)"),
    branch: branch ?? "(unknown)",
    gitStatus:
      statusLines === null
        ? "(git status failed)"
        : statusLines.length === 0
          ? "(clean)"
          : statusLines.slice(0, MAX_STATUS_LINES).join("\n") +
            (statusLines.length > MAX_STATUS_LINES ? `\n… ${statusLines.length - MAX_STATUS_LINES} more` : ""),
    recentCommits: log === null || log === "" ? "(none)" : log,
  };
}

/** Replaces `{name}` placeholders; unknown placeholders stay as they are. */
export function renderTemplate(template: string, values: Readonly<Record<string, string>>): string {
  return template.replace(/\{([a-zA-Z]+)\}/g, (whole, name: string) => (name in values ? values[name]! : whole));
}

export interface FreshPromptInput {
  template: string;
  git: GitState;
  lastRequest: string | null;
  oldAgentId: string;
  oldAgentTitle: string | null;
}

/** The fresh agent's first prompt, built without a model and without transcript excerpts (spec item 7). */
export function buildFreshPrompt(input: FreshPromptInput): string {
  return renderTemplate(input.template, {
    repository: input.git.repository,
    branch: input.git.branch,
    gitStatus: input.git.gitStatus,
    recentCommits: input.git.recentCommits,
    lastRequest: input.lastRequest ? truncate(input.lastRequest, MAX_REQUEST_CHARS) : "(not found)",
    oldAgentId: input.oldAgentId,
    oldAgentTitle: input.oldAgentTitle?.trim() || "untitled agent",
  });
}
