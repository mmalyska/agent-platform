#!/usr/bin/env python3
"""Tests for merge-watch with GitHub, Argo CD, ntfy, merge-pr and the clock faked. Needs `yq` and `git`.
Run: python3 scripts/test-merge-watch.py"""
import base64
import contextlib
import copy
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from unittest import mock

sys.dont_write_bytecode = True
path = pathlib.Path(__file__).parent / "merge-watch"
loader = SourceFileLoader("merge_watch", str(path))
mw = module_from_spec(spec_from_loader("merge_watch", loader))
loader.exec_module(mw)

T0 = mw.stamp("2026-12-27T10:00:00Z")
MIN = 60
LIST = """merging: on
repositories:
  mmalyska/app:
    mode: merge
  mmalyska/slow:
    mode: merge
    watch: { minutes: 25, ignore: [Codespaces], argocd: false }
"""
BODY = "What it does.\r\n\r\nPlan: mmalyska/agent-platform:docs/plans/p/plan.md\r\nTask: T03\r\n"
REPO_URL = "https://github.com/mmalyska/app"


def run_(name, conclusion="success", status="completed", suite=1, branch="main"):
    return {"name": name, "status": status, "conclusion": conclusion if status == "completed" else None,
            "head_branch": branch, "check_suite_id": suite}


def app(name, path="deploy/web", repo=REPO_URL, health="Healthy", sync_rev="m1", op_phase="Succeeded", op_rev="m1",
        automated=True, resources=(), sources=None):
    spec = {"syncPolicy": {"automated": {"prune": False}} if automated else {}}
    if sources:
        spec["sources"] = sources
    else:
        spec["source"] = {"repoURL": repo, "path": path, "targetRevision": "main"}
    return {"metadata": {"name": name}, "spec": spec,
            "status": {"health": {"status": health}, "sync": {"revision": sync_rev, "status": "Synced"},
                       "operationState": {"phase": op_phase, "syncResult": {"revision": op_rev}},
                       "resources": list(resources)}}


class World:
    """GitHub, Argo CD and the clock. Lists may be functions of the minutes since the merge."""

    def __init__(self, test):
        self.test, self.t = test, T0 + 30
        self.repo = "mmalyska/app"
        self.prs = {7: {"number": 7, "title": "T03: add the web app", "body": BODY, "merged_at": "2026-12-27T10:00:00Z",
                        "merge_commit_sha": "m1", "base": {"ref": "main"}, "state": "closed", "user": {"login": "agent-rosie"},
                        "html_url": "https://github.com/mmalyska/app/pull/7"}}
        self.files = {7: [{"filename": "deploy/web/values.yaml"}, {"filename": "README.md"}]}
        self.runs = {"m1": [run_("Lint")]}
        self.checks = {"m1": [{"id": 1, "name": "lint", "status": "completed", "conclusion": "success", "app": {"slug": "github-actions"},
                               "check_suite": {"id": 1}}]}
        self.statuses = {}
        self.apps = []
        self.later = {}           # (base, head) -> compare status
        self.issues = []
        self.posted = []
        self.pushes = []
        self.reverts = []
        self.merge_pr_calls = 0
        self.approve_at = None    # minutes after the merge at which merge-pr merges the recovery PR
        self.recovery = {"runs": [run_("Lint")], "apps": None}

    def minutes(self):
        return (self.t - T0) / MIN

    def value(self, x):
        return x(self.minutes()) if callable(x) else x

    def gh(self, p, missing_ok=False):
        url, _, query = p.partition("?")
        q = dict(kv.split("=") for kv in query.split("&") if kv)
        page = int(q.get("page", 1))
        part = slice((page - 1) * 100, page * 100)
        parts = url.split("/")
        repo, rest = "/".join(parts[1:3]), "/".join(parts[3:])
        if rest.startswith("contents/"):
            self.test.assertEqual((repo, q.get("ref")), ("mmalyska/agent-platform", "HEAD"))
            return {"encoding": "base64", "content": base64.b64encode(LIST.encode()).decode()}
        if rest == "":
            return {"default_branch": "main"}
        if rest.startswith("pulls/") and rest.count("/") == 1:
            return copy.deepcopy(self.prs[int(rest.split("/")[1])])
        if rest == "pulls":
            return [copy.deepcopy(p) for p in self.prs.values() if p["state"] == "open"][part]
        if rest.startswith("pulls/") and rest.endswith("/files"):
            return self.files[int(rest.split("/")[1])][part]
        if rest == "actions/runs":
            return {"workflow_runs": self.value(self.runs.get(q["head_sha"], []))[part]}
        if rest.endswith("/check-runs"):
            return {"check_runs": self.value(self.checks.get(rest.split("/")[1], []))[part]}
        if rest.endswith("/status"):
            return {"statuses": self.value(self.statuses.get(rest.split("/")[1], []))}
        if rest.startswith("compare/"):
            base, head = rest[len("compare/"):].split("...")
            status = self.later.get((base, head))
            if status is None:
                self.test.assertTrue(missing_ok)
                return None
            return {"status": status}
        if rest == "issues":
            return [i for i in self.issues if i["state"] == "open" and i["user"]["login"] == q.get("creator")][part]
        raise AssertionError(f"unexpected GitHub call {p}")

    def gh_post(self, p, payload):
        self.posted.append((p, payload))
        if p == f"repos/{self.repo}/pulls":
            pr = {"number": 8, "title": payload["title"], "body": payload["body"], "merged_at": None, "merge_commit_sha": None,
                  "base": {"ref": payload["base"]}, "head": {"ref": payload["head"]}, "state": "open",
                  "user": {"login": "agent-rosie"}, "html_url": "https://github.com/mmalyska/app/pull/8"}
            self.prs[8] = pr
            self.files[8] = copy.deepcopy(self.files[7])
            return copy.deepcopy(pr)
        if p == "repos/mmalyska/agent-platform/issues":
            issue = {"number": 99, "title": payload["title"], "body": payload["body"], "state": "open",
                     "user": {"login": "agent-rosie"}, "html_url": "https://github.com/mmalyska/agent-platform/issues/99"}
            self.issues.append(issue)
            return issue
        if p.startswith("repos/mmalyska/agent-platform/issues/") and p.endswith("/comments"):
            return {}
        raise AssertionError(f"unexpected POST {p}")

    def kubectl(self, args):
        if args[:2] == ["get", "applications.argoproj.io"] and len(args) == 4:
            lines = []
            for a in self.value(self.apps):
                src = a["spec"].get("source") or {}
                multi = "".join(f"{s.get('repoURL', '')} {s.get('path', '')};" for s in a["spec"].get("sources") or [])
                lines.append(f"{a['metadata']['name']}\t{src.get('repoURL', '')}\t{src.get('path', '')}\t{multi}")
            return "\n".join(lines) + "\n"
        if args[:2] == ["get", "applications.argoproj.io"] and args[3:] == ["-o", "json"]:
            self.full.append(args[2])
            return json.dumps(next(a for a in self.value(self.apps) if a["metadata"]["name"] == args[2]))
        raise AssertionError(f"unexpected kubectl {args}")

    def run(self, args, data=None, cwd=None, timeout=120):
        if args[0] == "fake-merge-pr":
            self.merge_pr_calls += 1
            self.test.assertEqual(args[1:], [self.repo, "8"])
            if self.approve_at is not None and self.minutes() >= self.approve_at:
                self.prs[8].update(merged_at=f"2026-12-27T10:{int(self.minutes()):02d}:00Z", merge_commit_sha="r1", state="closed")
                self.runs["r1"] = self.recovery["runs"]
                if self.recovery["apps"] is not None:
                    self.apps = self.recovery["apps"]
                return 0, "merge-pr: merged\n", ""
            return 1, "merge-pr: refused\n- FAIL approval: no review by rudi-the-brain yet\n", ""
        return real_run(args, data, cwd, timeout)

    def make_revert(self, repo, sha, default, branch):
        self.reverts.append((repo, sha, default, branch))

    def notify(self, title, text, priority="high", link=None):
        self.pushes.append((title, text, priority))

    def sleep(self, s):
        self.test.assertGreater(s, 0)
        self.t += s


real_run = mw.run


class MergeWatchTest(unittest.TestCase):
    def setUp(self):
        self.w = World(self)
        self.w.full = []

    def go(self, *extra, repo="mmalyska/app", number=7):
        w, out = self.w, io.StringIO()
        with mock.patch.object(mw, "gh", w.gh), mock.patch.object(mw, "gh_post", w.gh_post), \
                mock.patch.object(mw, "kubectl", w.kubectl), mock.patch.object(mw, "run", w.run), \
                mock.patch.object(mw, "make_revert", w.make_revert), mock.patch.object(mw, "notify", w.notify), \
                mock.patch.object(mw, "now", lambda: w.t), mock.patch.object(mw, "sleep", w.sleep), \
                mock.patch.dict(os.environ, {"MERGE_PR": "fake-merge-pr"}), \
                mock.patch.object(sys, "argv", ["merge-watch", repo, str(number), "--json", *extra]), contextlib.redirect_stdout(out):
            code = mw.main()
        result = json.loads(out.getvalue())
        self.assertEqual(code, {"healthy": 0, "broken": 1, "reverted": 1, "error": 2, "stopped": 3}[result["verdict"]])
        return result

    def check(self, result, name):
        return next(c for c in result["checks"] if c["check"] == name)

    def assert_healthy(self, *extra, **kw):
        result = self.go(*extra, **kw)
        self.assertEqual(result["verdict"], "healthy", result)
        self.assertEqual(self.w.posted, [])
        self.assertEqual(self.w.pushes, [])
        return result

    def assert_broken(self, name, text):
        """--watch-only: broken, by this check, and nothing done."""
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken", result)
        self.assertEqual([c["check"] for c in result["checks"] if c["state"] == "fail"], [name], result)
        self.assertIn(text, self.check(result, name)["detail"])
        self.assertEqual((self.w.posted, self.w.reverts), ([], []))
        return result

    # The first check: workflow runs on the default branch.
    def test_healthy(self):
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "workflows"), {"check": "workflows", "state": "ok", "detail": "2 runs and checks passed"})
        self.assertEqual(self.check(result, "argocd")["state"], "ok")
        self.assertLess(self.w.minutes(), 1, "a healthy merge needs no waiting")

    def test_failed_workflow_on_default_branch(self):
        self.w.runs["m1"] = [run_("Lint"), run_("Image: Rebuild", "failure", suite=2)]
        self.assert_broken("workflows", "workflow Image: Rebuild: failure")

    def test_failed_status(self):
        self.w.statuses["m1"] = [{"context": "deploy", "state": "error"}]
        self.assert_broken("workflows", "status deploy: error")

    def test_runs_of_other_branches_do_not_count(self):
        self.w.runs["m1"] = [run_("Lint"), run_("Image: Rebuild", "failure", suite=2, branch="feature")]
        self.assert_healthy()

    def test_no_workflow_for_three_minutes(self):
        self.w.runs["m1"], self.w.checks["m1"] = [], []
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "workflows")["detail"], "nothing runs on the default branch")
        self.assertGreaterEqual(self.w.minutes(), 3)
        self.assertLess(self.w.minutes(), 4)

    def test_empty_first_then_a_run_that_fails(self):
        self.w.runs["m1"] = lambda m: [] if m < 1.5 else [run_("Image: Rebuild", "running" if m < 2.5 else "failure",
                                                               status="in_progress" if m < 2.5 else "completed")]
        self.w.checks["m1"] = []
        self.assert_broken("workflows", "Image: Rebuild: failure")
        self.assertGreaterEqual(self.w.minutes(), 2.5)

    def test_run_still_going_after_fifteen_minutes(self):
        self.w.runs["m1"] = [run_("Image: Rebuild", status="in_progress")]
        self.assert_broken("workflows", "not done within 15 minutes")
        self.assertAlmostEqual(self.w.minutes(), 15, delta=0.1)

    def test_watch_key_ignores_a_workflow_and_its_checks(self):
        self.w.repo = "mmalyska/slow"
        self.w.prs[7]["html_url"] = "x"
        self.w.runs["m1"] = [run_("Lint"), run_("Codespaces", status="in_progress", suite=5)]
        self.w.checks["m1"] = [{"id": 2, "name": "prebuild", "status": "in_progress", "app": {"slug": "github-actions"},
                                "check_suite": {"id": 5}}]
        self.w.apps = [app("web", repo="https://github.com/mmalyska/slow", health="Degraded")]
        result = self.assert_healthy(repo="mmalyska/slow")
        self.assertEqual(self.check(result, "workflows")["detail"], "1 runs and checks passed")
        self.assertEqual([c["check"] for c in result["checks"]], ["workflows"], "argocd: false skips Argo CD")

    def test_watch_key_minutes(self):
        self.w.repo = "mmalyska/slow"
        self.w.runs["m1"] = [run_("Image: Rebuild", status="in_progress")]
        self.assertEqual(self.go("--watch-only", repo="mmalyska/slow")["verdict"], "broken")
        self.assertAlmostEqual(self.w.minutes(), 25, delta=0.1)

    # The second check: Argo CD.
    def test_sync_of_the_merge_commit_succeeded(self):
        self.w.apps = [app("web")]
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "app web")["detail"], "synced; Healthy")

    def test_a_later_sync_counts(self):
        self.w.apps = [app("web", sync_rev="m2", op_rev="m2")]
        self.w.later[("m1", "m2")] = "ahead"
        self.assert_healthy()

    def test_reconciled_without_operation(self):
        self.w.apps = [app("web", op_rev="old")]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "app web")["detail"], "reconciled, nothing to change; Healthy")

    def test_revision_not_observed_yet_is_waited_for(self):
        self.w.apps = lambda m: [app("web", sync_rev="old" if m < 4 else "m1", op_rev="old" if m < 5 else "m1",
                                     resources=[] if m >= 5 else [{"kind": "Deployment", "name": "web", "status": "OutOfSync"}])]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertGreaterEqual(self.w.minutes(), 5)
        self.assertEqual(self.check(result, "app web")["detail"], "synced; Healthy")

    def test_sync_failed(self):
        self.w.apps = [app("web", op_phase="Failed")]
        self.assert_broken("app web", "sync Failed")

    def test_sync_never_came(self):
        self.w.apps = [app("web", sync_rev="old", op_rev="old")]
        self.w.later[("m1", "old")] = "behind"
        self.assert_broken("app web", "not done within 15 minutes: merge not observed by Argo CD yet")

    def test_out_of_sync_only_through_pruning(self):
        self.w.apps = [app("web", op_rev="old", resources=[
            {"kind": "ConfigMap", "name": "old", "status": "OutOfSync", "requiresPruning": True}])]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertIn("app web: needs prune, the owner's step: ConfigMap/old", result["notes"])

    def test_degraded_before_and_still(self):
        self.w.apps = [app("web", health="Degraded")]
        path_ = self.baseline({"web": "Degraded"})
        result = self.assert_healthy("--baseline", path_)
        self.assertIn("app web: was Degraded before the merge", result["notes"])

    def test_healthy_to_degraded(self):
        self.w.apps = [app("web", health="Degraded")]
        path_ = self.baseline({"apps": {"web": {"health": "Healthy"}}})
        result = self.go("--watch-only", "--baseline", path_)
        self.assertEqual(result["verdict"], "broken")
        self.assertEqual(self.check(result, "app web")["detail"], "synced; Healthy -> Degraded")

    def test_progressing_is_waited_for(self):
        self.w.apps = lambda m: [app("web", health="Progressing" if m < 6 else "Healthy")]
        path_ = self.baseline({"web": "Healthy"})
        self.assert_healthy("--baseline", path_)
        self.assertGreaterEqual(self.w.minutes(), 6)

    def test_without_baseline_the_first_look_counts(self):
        self.w.apps = lambda m: [app("web", health="Healthy" if m < 2 else "Degraded",
                                     sync_rev="old" if m < 2 else "m1", op_rev="old" if m < 2 else "m1")]
        self.w.later[("m1", "old")] = "behind"
        self.assertEqual(self.go("--watch-only")["verdict"], "broken")

    def test_without_automated_sync(self):
        self.w.apps = [app("web", automated=False, sync_rev="old", op_rev="old",
                           resources=[{"kind": "Deployment", "name": "web", "status": "OutOfSync"}])]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "app web")["detail"], "deploy waits for a manual sync")

    def test_other_repository_or_path_is_ignored(self):
        self.w.apps = [app("other-repo", repo="https://github.com/mmalyska/other", path="deploy/web", health="Degraded"),
                       app("other-path", path="deploy/api", health="Degraded"),
                       app("web", repo="git@github.com:mmalyska/App.git")]
        result = self.assert_healthy()
        self.assertEqual([c["check"] for c in result["checks"]], ["workflows", "app web"])
        self.assertEqual(self.w.full, ["web"], "full status only for the matching app")

    def test_multi_source_application(self):
        self.w.apps = [app("root", sources=[{"repoURL": "https://github.com/mmalyska/other", "path": "x"},
                                            {"repoURL": REPO_URL, "path": "deploy"}])]
        self.w.apps[0]["status"]["sync"] = {"revisions": ["o1", "m1"]}
        self.w.apps[0]["status"]["operationState"] = {"phase": "Succeeded", "syncResult": {"revisions": ["o1", "m1"]}}
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "app root")["detail"], "synced; Healthy")

    def test_no_application(self):
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "argocd")["detail"], "no Application deploys from the changed paths")

    def test_short_verdict_is_capped(self):
        self.w.apps = [app(f"web{i:02d}") for i in range(15)]
        out = io.StringIO()
        result = self.go()
        with contextlib.redirect_stdout(out):
            print(mw.short(result))
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "merge-watch: healthy (mmalyska/app#7, commit m1)")
        self.assertLessEqual(len(lines), mw.CAP + 2)
        self.assertIn("... and 6 more (--json)", lines[-1])

    def test_not_merged(self):
        self.w.prs[7].update(merged_at=None)
        result = self.go()
        self.assertEqual(result["verdict"], "error")
        self.assertIn("is not merged", result["error"])

    def test_cluster_unreadable_is_an_error_not_a_revert(self):
        self.w.apps = lambda m: (_ for _ in ()).throw(mw.WatchError("kubectl get: forbidden"))
        result = self.go()
        self.assertEqual(result["verdict"], "error")
        self.assertEqual((self.w.posted, self.w.reverts), ([], []))
        self.assertIn("cannot tell", self.w.pushes[0][0])

    # The recovery.
    def break_it(self):
        self.w.runs["m1"] = [run_("Image: Rebuild", "failure")]

    def test_recovery_pr_lines_and_text(self):
        self.break_it()
        self.w.approve_at = 3
        self.go()
        self.assertEqual(self.w.reverts, [("mmalyska/app", "m1", "main", "revert/pr-7-m1")])
        p, pr = self.w.posted[0]
        self.assertEqual(p, "repos/mmalyska/app/pulls")
        self.assertEqual(pr["title"], "T03: revert #7")
        self.assertFalse(pr["draft"])
        body = pr["body"].splitlines()
        self.assertEqual(body[-3:], ["Plan: mmalyska/agent-platform:docs/plans/p/plan.md", "Task: T03", "Revert-of: mmalyska/app#7"])
        self.assertIn("- workflows: workflow Image: Rebuild: failure", body)
        self.assertIn("Resume", pr["body"])
        self.assertEqual(self.w.pushes[0][:1], ("mmalyska/app#7 broke, reverting",))

    def test_recovery_merges_and_is_healthy(self):
        self.break_it()
        self.w.approve_at = 4
        result = self.go()
        self.assertEqual(result["verdict"], "reverted", result)
        self.assertEqual(result["recovery"]["pull_request"], 8)
        self.assertTrue(result["recovery"]["merged"])
        self.assertEqual(result["recovery"]["checks"][0]["state"], "ok")
        self.assertEqual([t for t, _, _ in self.w.pushes], ["mmalyska/app#7 broke, reverting", "mmalyska/app#7 broke and was reverted"])
        self.assertEqual(self.w.issues, [])
        self.assertGreater(self.w.merge_pr_calls, 1, "merge-pr is asked again until rudi approved")
        self.assertLess(self.w.minutes(), 30)

    def test_revert_is_judged_against_the_health_before_the_merge(self):
        self.w.apps = [app("web", health="Degraded")]
        self.w.approve_at = 2
        self.w.recovery["apps"] = [app("web", health="Degraded", sync_rev="r1", op_rev="r1")]
        self.w.later.update({("m1", "r1"): "ahead"})
        path_ = self.baseline({"web": "Healthy"})
        result = self.go("--baseline", path_)
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertIn("merged but is not healthy", result["notes"][-1])

    def test_existing_recovery_pr_is_reused(self):
        self.break_it()
        self.w.prs[8] = {"number": 8, "title": "T03: revert #7", "body": "x\nRevert-of: mmalyska/app#7\n", "merged_at": None,
                         "merge_commit_sha": None, "base": {"ref": "main"}, "state": "open", "user": {"login": "agent-rosie"},
                         "html_url": "https://github.com/mmalyska/app/pull/8"}
        self.w.files[8] = self.w.files[7]
        self.w.approve_at = 1
        self.assertEqual(self.go()["verdict"], "reverted")
        self.assertEqual((self.w.reverts, [p for p, _ in self.w.posted]), ([], []))

    def test_recovery_not_in_time(self):
        self.break_it()
        result = self.go()
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertAlmostEqual(self.w.minutes(), 30, delta=0.1)
        self.assertEqual(len(self.w.reverts), 1, "no second revert")
        issue = self.w.issues[0]
        self.assertEqual((issue["title"], issue["user"]["login"]), ("STOP: agent merges", "agent-rosie"))
        self.assertIn("was not merged within 30 minutes", issue["body"])
        self.assertIn("no review by rudi-the-brain", issue["body"])
        self.assertEqual(result["stop_issue"], issue["html_url"])
        self.assertEqual(self.w.pushes[-1][2], "urgent")
        self.assertEqual([p for p, _ in self.w.posted], ["repos/mmalyska/app/pulls", "repos/mmalyska/agent-platform/issues"])

    def test_recovery_that_breaks_is_not_reverted(self):
        self.break_it()
        self.w.approve_at = 2
        self.w.recovery["runs"] = [run_("Image: Rebuild", "failure")]
        result = self.go()
        self.assertEqual(result["verdict"], "stopped")
        self.assertEqual(len(self.w.reverts), 1)
        self.assertEqual(self.w.pushes[-1][2], "urgent")

    def test_watching_a_recovery_pr_never_reverts_it(self):
        self.break_it()
        self.w.prs[7]["body"] += "Revert-of: mmalyska/app#6\n"
        result = self.go()
        self.assertEqual(result["verdict"], "stopped")
        self.assertEqual(self.w.reverts, [])
        self.assertIn("a revert is never reverted", self.w.issues[0]["body"])

    def test_an_open_stop_issue_gets_a_comment(self):
        self.break_it()
        self.w.issues.append({"number": 98, "title": "STOP: agent merges", "state": "open", "user": {"login": "agent-rosie"},
                              "html_url": "https://github.com/mmalyska/agent-platform/issues/98"})
        result = self.go()
        self.assertEqual(result["stop_issue"], "https://github.com/mmalyska/agent-platform/issues/98")
        self.assertEqual(self.w.posted[-1][0], "repos/mmalyska/agent-platform/issues/98/comments")

    def test_revert_that_cannot_be_made_stops_at_once(self):
        self.break_it()
        with mock.patch.object(World, "make_revert", side_effect=mw.WatchError("git revert: conflict")):
            result = self.go()
        self.assertEqual(result["verdict"], "stopped")
        self.assertLess(self.w.minutes(), 1)
        self.assertIn("could not be opened: git revert: conflict", self.w.issues[0]["body"])

    # Helpers.
    def baseline(self, data):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(data, f)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name


class RevertTest(unittest.TestCase):
    """make_revert with a real git and a local remote."""

    def test_revert_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "GIT_CONFIG_GLOBAL": os.path.join(tmp, "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1"}
            with open(env["GIT_CONFIG_GLOBAL"], "w") as f:
                f.write("[user]\n\tname = agent-rosie\n\temail = rosie@example.org\n[init]\n\tdefaultBranch = main\n")
            remote, work = os.path.join(tmp, "remote.git"), os.path.join(tmp, "work")

            def git(*args, cwd=work):
                return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout

            git("init", "--quiet", "--bare", remote, cwd=tmp)
            git("clone", "--quiet", remote, work, cwd=tmp)
            pathlib.Path(work, "a.txt").write_text("one\n")
            git("add", ".")
            git("commit", "--quiet", "-m", "first")
            pathlib.Path(work, "a.txt").write_text("two\n")
            git("commit", "--quiet", "-am", "T03: change a (#7)")
            sha = git("rev-parse", "HEAD").strip()
            git("push", "--quiet", "origin", "main")
            with mock.patch.dict(os.environ, env), mock.patch.object(mw, "clone_url", lambda repo: remote):
                mw.make_revert("mmalyska/app", sha, "main", "revert/pr-7-abc")
            log = git("log", "-1", "--format=%s%n%b", "revert/pr-7-abc", cwd=remote)
            self.assertEqual(log.splitlines()[0], 'Revert "T03: change a (#7)"')
            self.assertIn(f"This reverts commit {sha}.", log)
            self.assertEqual(git("show", "revert/pr-7-abc:a.txt", cwd=remote), "one\n")
            self.assertEqual(git("rev-parse", "main", cwd=remote).strip(), sha, "the default branch is untouched")


if __name__ == "__main__":
    unittest.main(verbosity=1)
