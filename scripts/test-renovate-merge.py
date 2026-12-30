#!/usr/bin/env python3
"""Tests for renovate-merge with GitHub, merge-pr, merge-watch, ntfy and the clock faked. Needs `yq`.
merge-watch's Renovate behaviour (T03, not merged yet) is faked here: only its --json verdict is read.
Run: python3 scripts/test-renovate-merge.py"""
import base64
import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from unittest import mock
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
loader = SourceFileLoader("renovate_merge", str(pathlib.Path(__file__).parent / "renovate-merge"))
rm = module_from_spec(spec_from_loader("renovate_merge", loader))
loader.exec_module(rm)

WARSAW = ZoneInfo("Europe/Warsaw")
LIST = """merging: on
repositories:
  mmalyska/agent-platform: { mode: report }
  mmalyska/app: { mode: off, renovate: merge }
  mmalyska/web: { mode: merge, renovate: merge }
  mmalyska/quiet: { mode: merge, renovate: report }
  mmalyska/old: { mode: merge }
"""
POLICY = """# Renovate policy

```yaml
%sdenylist:
  paths:
    "*": [".github/**"]
```
"""
LIMIT = "merges_per_repository_per_day: 10\n"


def at(text):
    """A time in Europe/Warsaw, as epoch seconds."""
    return datetime.fromisoformat(text).replace(tzinfo=WARSAW).timestamp()


class World:
    """GitHub, merge-pr and merge-watch as renovate-merge sees them."""

    def __init__(self):
        self.files = {"agent-rules/repositories.yaml": LIST, "agent-rules/renovate-policy.md": POLICY % ""}
        self.open = []          # open Renovate PRs: {repo, number, head, reviews: [(state, sha, time)]}
        self.merged = []        # merged Renovate PRs: {repo, number, by, at}
        self.comments = {}      # "repo#n" -> issue comments
        self.decisions = {}     # "repo#n" -> merge-pr's answer: a decision, or a whole dict
        self.verdicts = {}      # "repo#n" -> merge-watch's answer
        self.gates = {}         # "repo#n" -> an Event merge-watch waits for
        self.on_merge_pr = None # called with "repo#n" at each merge-pr call, e.g. to move the clock on
        self.github_down = False  # reads of a single PR fail
        self.calls = []
        self.searches = []
        self.lock = threading.Lock()

    def pr(self, repo, number, approved=True, head=None):
        head = head or f"h{number}"
        self.open.append({"repo": repo, "number": number, "head": head,
                          "reviews": [("APPROVED", head, "2026-12-30T05:00:00Z")] if approved else []})

    def run(self, args, data=None, timeout=None):
        if args[0] == "yq":
            p = subprocess.run(args, input=data, capture_output=True, text=True)
            return p.returncode, p.stdout, p.stderr
        with self.lock:
            self.calls.append(args)
        if args[0] == "merge-pr":
            return self.merge_pr(args[1], int(args[2]), "--dry-run" in args)
        if args[0] == "merge-watch":
            key = f"{args[1]}#{args[2]}"
            if key in self.gates:
                self.gates[key].wait(10)
            got = self.verdicts.get(key, {"verdict": "healthy"})
            return {"healthy": 0, "reverted": 1}.get(got["verdict"], 3), json.dumps(got), ""
        if args[:3] == ["gh", "api", "graphql"]:
            q = next(a[2:] for a in args if a.startswith("q="))
            self.searches.append(q)
            return 0, json.dumps({"data": {"search": {"pageInfo": {"hasNextPage": False, "endCursor": None},
                                                      "nodes": self.search(q)}}}), ""
        if args[:2] == ["gh", "api"]:
            return self.rest(args[2])
        raise AssertionError(f"unexpected call {args}")

    def search(self, q):
        repos = [w[5:] for w in q.split() if w.startswith("repo:")]
        assert "author:app/bendo-bot" in q, q
        if "is:open" in q:
            return [{"number": p["number"], "isDraft": False, "headRefOid": p["head"], "repository": {"nameWithOwner": p["repo"]},
                     "reviews": {"nodes": [{"state": s, "commit": {"oid": c}, "submittedAt": t} for s, c, t in p["reviews"]]}}
                    for p in self.open if p["repo"] in repos]
        return [{"number": m["number"], "mergedAt": m["at"], "mergedBy": {"login": m["by"]}, "repository": {"nameWithOwner": m["repo"]}}
                for m in self.merged if m["repo"] in repos]

    def rest(self, path):
        url, _, query = path.partition("?")
        parts = url.split("/")
        if parts[3] == "contents":
            assert "/".join(parts[1:3]) == "mmalyska/agent-platform" and "ref=HEAD" in query, path
            text = self.files.get("/".join(parts[4:]).replace("%2F", "/"))
            if text is None:
                return 1, "", "HTTP 404"
            return 0, json.dumps({"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}), ""
        if parts[3] == "pulls" and len(parts) == 5:
            if self.github_down:
                return 1, "", "HTTP 502"
            merged = any((m["repo"], m["number"]) == ("/".join(parts[1:3]), int(parts[4])) for m in self.merged)
            return 0, json.dumps({"number": int(parts[4]), "merged": merged}), ""
        if parts[3] == "issues" and parts[5] == "comments":
            return 0, json.dumps(self.comments.get(f"{parts[1]}/{parts[2]}#{parts[4]}", []) if "page=1" in query else []), ""
        raise AssertionError(f"unexpected path {path}")

    def merge_pr(self, repo, number, dry):
        key = f"{repo}#{number}"
        if self.on_merge_pr:
            self.on_merge_pr(key)
        got = self.decisions.get(key, "would merge" if dry else "merged")
        if got == "merged, answer lost":   # GitHub merged it; merge-pr's answer never came (a timeout, a kill)
            self.open = [p for p in self.open if (p["repo"], p["number"]) != (repo, number)]
            self.merged.append({"repo": repo, "number": number, "by": "agent-rosie", "at": "2026-12-30T08:00:00Z"})
            return 127, "", "merge-pr: timed out"
        if isinstance(got, str):
            got = {"decision": got, "checks": [], "merge_commit": "m" + str(number) if got == "merged" else None, "error": None}
        if got["decision"] == "merged":
            self.open = [p for p in self.open if (p["repo"], p["number"]) != (repo, number)]
            self.merged.append({"repo": repo, "number": number, "by": "agent-rosie", "at": "2026-12-30T08:00:00Z"})
        return {"merged": 0, "would merge": 0, "refused": 1}.get(got["decision"], 2), json.dumps(got), ""

    def merge_prs(self):
        return [f"{a[1]}#{a[2]}" for a in self.calls if a[0] == "merge-pr"]

    def watches(self):
        return [f"{a[1]}#{a[2]}" for a in self.calls if a[0] == "merge-watch"]


def refusal(*checks):
    return {"decision": "refused", "checks": [{"check": c, "ok": False, "detail": f"{c} says no"} for c in checks], "error": None}


def comment(login, body, when="2026-12-30T09:00:00Z"):
    return {"user": {"login": login}, "body": body, "created_at": when}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state_file = pathlib.Path(self.tmp.name) / "state.json"
        self.world = World()
        self.t = at("2026-12-30T10:00:00")
        self.pushes = []
        env = {k: v for k, v in os.environ.items() if k not in ("NTFY_URL", "NTFY_TOKEN", "MERGE_PR", "MERGE_WATCH")}
        env["RENOVATE_MERGE_STATE"] = str(self.state_file)
        for p in (mock.patch.dict(os.environ, env, clear=True), mock.patch.object(rm, "run", self.world.run),
                  mock.patch.object(rm.gate, "run", self.world.run), mock.patch.object(rm, "now", lambda: self.t),
                  mock.patch.object(rm, "push", lambda title, text, priority="high": self.pushes.append((title, text, priority))),
                  mock.patch.object(rm, "log", lambda text: None)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        self.rm = rm.RenovateMerge()

    def cycle(self, wait=True, new=False):
        """One cycle at self.t; with `new` a fresh process (a restart), which knows only the state file."""
        if new:
            self.rm = rm.RenovateMerge()
        self.rm.cycle()
        if wait:
            self.rm.join()

    def saved(self):
        return json.loads(self.state_file.read_text()) if self.state_file.exists() else {}


class OneAtATime(Base):
    def test_two_approved_prs_one_after_the_other(self):
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"])
        self.assertEqual(self.world.watches(), ["mmalyska/app#1"])
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1", "mmalyska/app#2"])
        self.assertEqual(self.world.watches(), ["mmalyska/app#1", "mmalyska/app#2"])
        self.assertEqual(self.saved().get("watching"), {})
        self.assertEqual(self.pushes, [])

    def test_the_next_waits_for_the_watch(self):
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.world.pr("mmalyska/web", 5)
        self.world.gates["mmalyska/app#1"] = release = threading.Event()
        self.cycle(wait=False)
        self.cycle(wait=False)
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1", "mmalyska/web#5"], "the other repository does not wait")
        self.assertEqual(self.saved()["watching"]["mmalyska/app"]["pull_request"], 1)
        release.set()
        self.rm.join()
        self.cycle()
        self.assertEqual(self.world.merge_prs()[-1], "mmalyska/app#2")

    def test_only_approvals_of_the_head_count(self):
        self.world.pr("mmalyska/app", 1, head="new")
        self.world.open[0]["reviews"] = [("APPROVED", "old", "2026-12-30T05:00:00Z")]
        self.world.pr("mmalyska/app", 2)
        self.world.open[1]["reviews"].append(("COMMENTED", "h2", "2026-12-30T06:00:00Z"))
        self.world.pr("mmalyska/app", 3, approved=False)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), [])

    def test_a_restart_during_a_watch(self):
        """The watch that a restart cut off runs again; nothing else merges there until it ended."""
        self.world.pr("mmalyska/app", 2)
        self.state_file.write_text(json.dumps({"watching": {"mmalyska/app": {"pull_request": 1, "since": 0}}}))
        self.world.gates["mmalyska/app#1"] = release = threading.Event()
        self.cycle(wait=False, new=True)
        self.assertEqual((self.world.watches(), self.world.merge_prs()), (["mmalyska/app#1"], []))
        release.set()
        self.rm.join()
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#2"])


class LostAnswers(Base):
    def test_a_lost_answer_after_a_merge(self):
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.world.decisions["mmalyska/app#1"] = "merged, answer lost"
        self.world.gates["mmalyska/app#1"] = release = threading.Event()
        self.cycle(wait=False)
        self.cycle(wait=False)
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"], "nothing more merges before the watch ended")
        self.assertEqual(self.world.watches(), ["mmalyska/app#1"], "GitHub says it merged: it is watched")
        release.set()
        self.rm.join()
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1", "mmalyska/app#2"])
        self.assertEqual(self.pushes, [])

    def test_a_restart_before_the_answer_was_recorded(self):
        """The attempt was written before merge-pr ran; GitHub merged it; the process died before it recorded the answer."""
        self.world.pr("mmalyska/app", 2)
        self.world.merged.append({"repo": "mmalyska/app", "number": 1, "by": "agent-rosie", "at": "2026-12-30T08:00:00Z"})
        self.state_file.write_text(json.dumps({"pending": {"mmalyska/app": {"pull_request": 1, "head": "h1", "since": 0}}}))
        self.world.gates["mmalyska/app#1"] = release = threading.Event()
        self.t = at("2026-12-30T23:00:00")   # outside the window: the merge is watched all the same
        self.cycle(wait=False, new=True)
        self.assertEqual((self.world.watches(), self.world.merge_prs()), (["mmalyska/app#1"], []))
        release.set()
        self.rm.join()
        self.t = at("2026-12-31T08:00:00")
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#2"])
        self.assertEqual(self.saved().get("pending"), {})

    def test_the_attempt_is_written_before_merge_pr_runs(self):
        self.world.pr("mmalyska/app", 1)
        seen = []
        self.world.on_merge_pr = lambda key: seen.append(self.saved().get("pending"))
        self.cycle()
        self.assertEqual(seen, [{"mmalyska/app": {"pull_request": 1, "head": "h1", "since": int(self.t)}}])

    def test_a_cut_off_attempt_that_did_not_merge(self):
        self.world.pr("mmalyska/app", 1)
        self.state_file.write_text(json.dumps({"pending": {"mmalyska/app": {"pull_request": 1, "head": "h1", "since": 0}}}))
        self.cycle(new=True)
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"], "not merged: the repository goes on")
        self.assertEqual(self.pushes, [])

    def test_github_cannot_tell(self):
        self.world.pr("mmalyska/app", 2)
        self.world.pr("mmalyska/web", 5)
        self.state_file.write_text(json.dumps({"pending": {"mmalyska/app": {"pull_request": 1, "head": "h1", "since": 0}}}))
        self.world.github_down = True
        self.cycle(new=True)
        self.assertEqual(self.world.merge_prs(), ["mmalyska/web#5"], "the repository waits until GitHub tells")
        self.assertIn("mmalyska/app", self.saved()["pending"])
        self.world.github_down = False
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/web#5", "mmalyska/app#2"])


class State(Base):
    def test_corrupt_state_merges_nothing_and_stays(self):
        for text in ("{not json", '{"watching": []}', '{"held": {"mmalyska/app": {"resume_on": "x"}}}', "[]", '{"other": {}}'):
            with self.subTest(text):
                self.world.calls.clear()
                self.pushes.clear()
                self.world.open.clear()
                self.world.pr("mmalyska/app", 1)
                self.state_file.write_text(text)
                code = DryRun.main(self, "--once")[0]
                self.assertEqual(code, 2)
                self.assertEqual(self.world.calls, [], "no call at all, so no merge")
                self.assertEqual(self.state_file.read_text(), text, "the file stays as it is")
                self.assertEqual([p[0] for p in self.pushes], ["Renovate merges stopped: needs you"])

    def test_unreadable_state(self):
        self.state_file.mkdir()
        self.world.pr("mmalyska/app", 1)
        self.assertEqual(DryRun.main(self, "--once")[0], 2)
        self.assertEqual(self.world.merge_prs(), [])
        self.assertTrue(self.state_file.is_dir())

    def test_no_file_yet(self):
        self.world.pr("mmalyska/app", 1)
        self.assertEqual(DryRun.main(self, "--once")[0], 0)
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"])
        self.assertTrue(rm.valid(self.saved()))

    def test_the_loop_stops_on_a_corrupt_state(self):
        self.state_file.write_text("{not json")
        with mock.patch.object(rm, "sleep", lambda s: self.fail("the loop went on")):
            self.assertEqual(DryRun.main(self)[0], 2)
        self.assertEqual(self.state_file.read_text(), "{not json")


class Window(Base):
    def test_06_to_22_europe_warsaw(self):
        for when, merges in (("2026-12-30T05:59:59", False), ("2026-12-30T06:00:00", True), ("2026-12-30T21:59:59", True),
                             ("2026-12-30T22:00:00", False), ("2026-12-31T02:00:00", False),
                             ("2027-07-01T06:00:00", True), ("2027-07-01T05:30:00", False)):   # summer time too
            with self.subTest(when):
                self.world = World()
                self.world.pr("mmalyska/app", 1)
                with mock.patch.object(rm, "run", self.world.run), mock.patch.object(rm.gate, "run", self.world.run):
                    self.t = at(when)
                    self.cycle(new=True)
                self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"] if merges else [])

    def test_the_clock_moves_during_a_cycle(self):
        """Each attempt looks at the clock again, across repositories too: nothing is tried at or after 22:00."""
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.world.pr("mmalyska/web", 5)
        self.world.decisions["mmalyska/app#1"] = refusal("hold_paths")
        self.t = at("2026-12-30T21:58:30")

        def slow(key):
            self.t += 90   # each merge-pr takes a minute and a half
        self.world.on_merge_pr = slow
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"], "app#2 would start at 22:00:00, web#5 after it")
        self.world.calls.clear()
        self.world.decisions.clear()
        self.world.verdicts["mmalyska/app#1"] = {"verdict": "healthy"}
        self.world.gates["mmalyska/web#5"] = release = threading.Event()
        self.t = at("2026-12-30T21:59:00")
        self.cycle(wait=False)
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"], "web#5 would start at 22:00:30")
        self.assertEqual(self.world.watches(), ["mmalyska/app#1"], "the watch that started before 22:00 goes on")
        release.set()
        self.rm.join()

    def test_merge_pr_may_not_run_past_22(self):
        self.world.pr("mmalyska/app", 1)
        timeouts = []
        real = self.world.run
        self.world.run = lambda args, data=None, timeout=None: (timeouts.append(timeout) if args[0] == "merge-pr" else None,
                                                                real(args, data, timeout))[1]
        self.t = at("2026-12-30T21:57:00")
        with mock.patch.object(rm, "run", self.world.run):
            self.cycle()
        self.assertEqual(timeouts, [180])

    def test_a_watch_goes_on_after_22(self):
        self.state_file.write_text(json.dumps({"watching": {"mmalyska/app": {"pull_request": 1, "since": 0}}}))
        self.t = at("2026-12-30T23:00:00")
        self.cycle(new=True)
        self.assertEqual(self.world.watches(), ["mmalyska/app#1"])


class DailyLimit(Base):
    def merged(self, n, by="agent-rosie", when="2026-12-30T07:00:00Z", repo="mmalyska/app"):
        for i in range(n):
            self.world.merged.append({"repo": repo, "number": 100 + len(self.world.merged), "by": by, "at": when})

    def test_no_key_no_limit(self):
        """The owner's decision of 2026-12-30: without the key nothing is counted."""
        self.merged(25)
        self.world.pr("mmalyska/app", 1)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"])
        self.assertFalse([q for q in self.world.searches if "is:merged" in q], "no count without a limit")

    def test_the_eleventh_waits(self):
        self.world.files["agent-rules/renovate-policy.md"] = POLICY % LIMIT
        self.merged(10)
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/web", 5)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/web#5"], "the limit is per repository")
        q = [q for q in self.world.searches if "is:merged" in q and "repo:mmalyska/app" in q][0]
        self.assertIn("merged:>=2026-12-29T23:00:00+00:00", q, "since 00:00 Europe/Warsaw")
        self.cycle(new=True)
        self.state_file.unlink()
        self.cycle(new=True)
        self.assertNotIn("mmalyska/app#1", self.world.merge_prs(), "the count survives a restart, also without the state")
        self.t = at("2026-12-31T06:00:00")
        self.cycle()
        self.assertIn("mmalyska/app#1", self.world.merge_prs(), "the next day")

    def test_what_counts(self):
        self.world.files["agent-rules/renovate-policy.md"] = POLICY % LIMIT
        self.merged(9)
        self.merged(5, by="mmalyska")                                  # the owner's merges
        self.merged(5, when="2026-12-29T22:59:59Z")                    # yesterday, 23:59:59 in Warsaw
        self.merged(5, repo="mmalyska/web")                            # another repository
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"], "with nine, the tenth merges")
        self.world.merged = [m for m in self.world.merged if m["number"] != 1]  # GitHub's search lags behind the merge
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"], "its own merge counts while the search lags")

    def test_a_bad_key(self):
        self.world.files["agent-rules/renovate-policy.md"] = POLICY % "merges_per_repository_per_day: lots\n"
        self.world.pr("mmalyska/app", 1)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), [])


class Refusals(Base):
    def test_a_refusal_tries_the_next(self):
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.world.decisions["mmalyska/app#1"] = refusal("hold_paths")
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1", "mmalyska/app#2"])
        self.assertEqual(self.world.watches(), ["mmalyska/app#2"])

    def test_a_refusal_for_the_whole_repository(self):
        for check in rm.REPO_WIDE:
            with self.subTest(check):
                self.world.calls.clear()
                self.world.open.clear()
                self.world.pr("mmalyska/app", 1)
                self.world.pr("mmalyska/app", 2)
                self.world.decisions["mmalyska/app#1"] = refusal("gate", check)
                self.cycle()
                self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"])

    def test_merge_pr_fails(self):
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.world.decisions["mmalyska/app#1"] = {"decision": "error", "checks": [], "error": "GitHub did not answer"}
        for _ in range(4):
            self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"] * 4, "an error ends the repository's cycle")
        self.assertEqual([p[0] for p in self.pushes], ["Renovate: mmalyska/app#1 needs you"], "one push after three")


class Breaks(Base):
    def test_a_break_holds_the_repository(self):
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.world.pr("mmalyska/web", 5)
        self.world.pr("mmalyska/web", 6)
        self.world.verdicts["mmalyska/app#1"] = {"verdict": "reverted", "push": "sent",
                                                 "recovery": {"pull_request": 9, "url": "https://github.com/mmalyska/app/pull/9"}}
        self.cycle()
        self.cycle()
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1", "mmalyska/web#5", "mmalyska/web#6"])
        self.assertEqual(self.saved()["held"]["mmalyska/app"]["resume_on"], "mmalyska/app#9")
        self.assertEqual(self.pushes, [], "merge-watch sent the push")
        self.world.comments["mmalyska/app#9"] = [comment("agent-rosie", "Resume"), comment("mmalyska", "Resume", "2020-01-01T00:00:00Z")]
        self.cycle()
        self.assertNotIn("mmalyska/app#2", self.world.merge_prs(), "only the owner's Resume, after the break")
        self.world.comments["mmalyska/app#9"].append(comment("mmalyska", "Resume."))
        self.cycle()
        self.assertEqual(self.world.merge_prs()[-1], "mmalyska/app#2")

    def test_reverted_push_when_merge_watch_could_not(self):
        self.world.pr("mmalyska/app", 1)
        self.world.verdicts["mmalyska/app#1"] = {"verdict": "reverted", "push": "failed", "recovery": {"pull_request": 9}}
        self.cycle()
        self.assertEqual([p[0] for p in self.pushes], ["Renovate: mmalyska/app#1 reverted"])

    def test_stopped_or_unknown_needs_you(self):
        for verdict, priority in (("stopped", "urgent"), ("stop-failed", "urgent"), ("error", "high")):
            with self.subTest(verdict):
                self.pushes.clear()
                self.state_file.unlink(missing_ok=True)
                self.world.open.clear()
                self.world.pr("mmalyska/app", 1)
                self.world.pr("mmalyska/app", 2)
                self.world.verdicts["mmalyska/app#1"] = {"verdict": verdict, "stop_issue": "https://github.com/x/y/issues/1",
                                                         "recovery": None}
                self.world.calls.clear()
                self.cycle(new=True)
                self.cycle()
                self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"])
                self.assertEqual([(p[0], p[2]) for p in self.pushes], [("Renovate: mmalyska/app#1 needs you", priority)])
                self.assertEqual(self.saved()["held"]["mmalyska/app"]["resume_on"], "mmalyska/app#1", "Resume on the merged PR")

    def test_merge_watch_gives_no_answer(self):
        self.world.pr("mmalyska/app", 1)
        self.world.verdicts["mmalyska/app#1"] = {"nothing": True}
        self.cycle()
        self.assertEqual(self.saved()["held"]["mmalyska/app"]["verdict"], "error")


class Switches(Base):
    def test_merging_off(self):
        self.world.files["agent-rules/repositories.yaml"] = LIST.replace("merging: on", "merging: off")
        self.world.pr("mmalyska/app", 1)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), [])

    def test_renovate_not_merge(self):
        for repo in ("mmalyska/quiet", "mmalyska/old", "mmalyska/agent-platform", "mmalyska/unlisted"):
            self.world.pr(repo, 1)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), [])
        q = [q for q in self.world.searches if "is:open" in q][0]
        self.assertEqual(sorted(w for w in q.split() if w.startswith("repo:")), ["repo:mmalyska/app", "repo:mmalyska/web"])

    def test_renovate_off_read_at_every_cycle(self):
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.cycle()
        self.world.files["agent-rules/repositories.yaml"] = LIST.replace("mmalyska/app: { mode: off, renovate: merge }",
                                                                         "mmalyska/app: { mode: off, renovate: off }")
        self.cycle()
        self.assertEqual(self.world.merge_prs(), ["mmalyska/app#1"])

    def test_the_list_cannot_be_read(self):
        del self.world.files["agent-rules/repositories.yaml"]
        self.world.pr("mmalyska/app", 1)
        self.cycle()
        self.assertEqual(self.world.merge_prs(), [])


class DryRun(Base):
    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["renovate-merge", *args]), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err), mock.patch.object(rm, "now", rm.now):
            try:
                return rm.main(), err.getvalue()
            except SystemExit as e:
                return e.code, err.getvalue()

    def test_dry_run_with_a_faked_time(self):
        self.world.files["agent-rules/renovate-policy.md"] = POLICY % LIMIT
        self.world.pr("mmalyska/app", 1)
        self.world.pr("mmalyska/app", 2)
        self.assertEqual(self.main("--dry-run", "--now", "2026-12-30T21:30:00")[0], 0)
        self.assertEqual([a for a in self.world.calls if a[0] == "merge-pr"],
                         [["merge-pr", "mmalyska/app", "1", "--json", "--dry-run"]], "would merge #1; #2 waits for its watch")
        self.assertEqual(self.world.watches(), [])
        self.assertFalse(self.state_file.exists(), "a dry run records nothing")
        self.world.calls.clear()
        self.assertEqual(self.main("--dry-run", "--now", "2026-12-30T22:30:00+01:00")[0], 0)
        self.assertEqual(self.world.merge_prs(), [], "outside the window")

    def test_now_needs_dry_run(self):
        self.assertEqual(self.main("--now", "2026-12-30T10:00:00")[0], 2)
        self.assertEqual(self.main("--dry-run", "--now", "tomorrow")[0], 2)
        self.assertEqual(self.world.calls, [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
