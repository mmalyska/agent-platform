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
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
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


RENOVATE_REF = "mmalyska/github-workflows/.github/workflows/run-renovate.yaml@main"


def renovate_run(conclusion="failure", status="completed", suite=6, ref=RENOVATE_REF):
    """The scheduled Renovate workflow of the owner's repositories, started on the merge commit (stage 5's test N5)."""
    r = run_("Renovate", conclusion, status, suite)
    r["referenced_workflows"] = [{"path": ref, "ref": "refs/heads/main", "sha": "b5cb213"}]
    return r


def renovate_check(conclusion="failure", status="completed", suite=6):
    return {"id": 9, "name": "Renovate / renovate", "status": status, "conclusion": conclusion if status == "completed" else None,
            "app": {"slug": "github-actions"}, "check_suite": {"id": suite}}


def app(name, path="deploy/web", repo=REPO_URL, health="Healthy", sync_rev="m1", op_phase="Succeeded", op_rev="m1",
        automated=True, resources=(), sources=None, paths=None):
    """paths: the argocd.argoproj.io/manifest-generate-paths annotation, None for none."""
    spec = {"syncPolicy": {"automated": {"prune": False}} if automated else {}}
    if sources:
        spec["sources"] = sources
    else:
        spec["source"] = {"repoURL": repo, "path": path, "targetRevision": "main"}
    meta = {"name": name, "namespace": "argocd"}
    if paths is not None:
        meta["annotations"] = {mw.ANNOTATION: paths}
    return {"metadata": meta, "spec": spec,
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
        self.suites = {}          # sha -> check suites; without an entry they follow from runs and checks
        self.merge_pr_cost = 0    # minutes each merge-pr call takes
        self.kubectl_cost = 0     # minutes each read of an Application takes once the recovery merged
        self.merge_pr_error = None
        self.merge_pr_timeouts = []
        self.merge_pr_output = ""
        self.stall = {}           # predicate on a GitHub path -> minutes each such read hangs
        self.calls = []
        self.stopped_at = None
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
        if rest.endswith("/check-suites"):
            sha = rest.split("/")[1]
            if sha in self.suites:
                return {"check_suites": self.value(self.suites[sha])[part]}
            found = {}
            for r in self.value(self.runs.get(sha, [])):
                found[r["check_suite_id"]] = {"id": r["check_suite_id"], "head_branch": r["head_branch"], "status": r["status"],
                                              "conclusion": r["conclusion"], "app": {"slug": "github-actions"}}
            for c in self.value(self.checks.get(sha, [])):
                found.setdefault(c["check_suite"]["id"], {"id": c["check_suite"]["id"], "head_branch": "main", "status": "completed",
                                                          "conclusion": "success", "app": {"slug": "github-actions"}})
            return {"check_suites": list(found.values())[part]}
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
            self.stopped_at = self.minutes()
            issue = {"number": 99, "title": payload["title"], "body": payload["body"], "state": "open",
                     "user": {"login": "agent-rosie"}, "html_url": "https://github.com/mmalyska/agent-platform/issues/99"}
            self.issues.append(issue)
            return issue
        if p.startswith("repos/mmalyska/agent-platform/issues/") and p.endswith("/comments"):
            return {}
        raise AssertionError(f"unexpected POST {p}")

    def kubectl(self, args):
        if args[:3] == ["get", "applications.argoproj.io", "--all-namespaces"] and len(args) == 5:
            lines = []
            for a in self.value(self.apps):
                src = a["spec"].get("source") or {}
                multi = "".join(f"{s.get('repoURL', '')} {s.get('path', '')};" for s in a["spec"].get("sources") or [])
                meta = a["metadata"]
                paths = (meta.get("annotations") or {}).get(mw.ANNOTATION, "")
                lines.append(f"{meta['namespace']}\t{meta['name']}\t{src.get('repoURL', '')}\t{src.get('path', '')}\t{multi}"
                             f"\t{paths}{mw.END}")
            return "".join(lines)
        if args[0] == "-n" and args[2:4] == ["get", "applications.argoproj.io"] and args[5:] == ["-o", "json"]:
            self.full.append(f"{args[1]}/{args[4]}")
            return json.dumps(next(a for a in self.value(self.apps)
                                   if (a["metadata"]["namespace"], a["metadata"]["name"]) == (args[1], args[4])))
        raise AssertionError(f"unexpected kubectl {args}")

    def run(self, args, data=None, cwd=None, timeout=120):
        if args[0] == "fake-merge-pr":
            self.merge_pr_calls += 1
            self.test.assertEqual(args[1:], [self.repo, "8"])
            self.merge_pr_timeouts.append((timeout, T0 + 30 * MIN - self.t))
            cost = min(self.merge_pr_cost * MIN, timeout)
            self.t += cost
            if cost < self.merge_pr_cost * MIN:
                raise mw.WatchError("fake-merge-pr: timed out")
            if self.merge_pr_error:
                raise mw.WatchError(self.merge_pr_error)
            if self.approve_at is not None and self.minutes() >= self.approve_at:
                self.prs[8].update(merged_at=datetime.fromtimestamp(self.t, timezone.utc).isoformat(), merge_commit_sha="r1",
                                  state="closed")
                self.runs["r1"] = self.recovery["runs"]
                if self.recovery["apps"] is not None:
                    self.apps = self.recovery["apps"]
                return 0, "merge-pr: merged\n", ""
            return 1, "merge-pr: refused\n- FAIL approval: no review by rudi-the-brain yet\n" + self.merge_pr_output, ""
        return real_exec(args, data, cwd, timeout)

    def exec(self, args, data=None, cwd=None, timeout=120):
        """The one fake below merge-watch's run(): gh, kubectl and merge-pr. Checks that no call may outlast the 30 minutes."""
        if mw.LIMIT is not None:
            self.test.assertLessEqual(timeout, mw.LIMIT - self.t + 1e-6, f"{args[:3]} may run past the 30 minutes")
        self.calls.append((args[0], self.minutes()))
        if args[:2] == ["gh", "api"] and args[2] == "-X":
            return 0, json.dumps(self.gh_post(args[4], json.loads(data))), ""
        if args[:2] == ["gh", "api"]:
            for key, minutes in self.stall.items():
                if key(args[2]):
                    self.t += min(minutes * MIN, timeout)
                    if minutes * MIN > timeout:
                        raise mw.WatchError("gh: timed out")
            got = self.gh(args[2], missing_ok=True)
            return (1, "", "HTTP 404") if got is None else (0, json.dumps(got), "")
        if args[0] == "kubectl":
            if self.kubectl_cost and "-o" in args and args[-1] == "json" and (self.prs.get(8) or {}).get("merged_at"):
                self.t += min(self.kubectl_cost * MIN, timeout)
                if self.kubectl_cost * MIN > timeout:
                    raise mw.WatchError("kubectl: timed out")
            return 0, self.kubectl(args[1:]), ""
        return self.run(args, data, cwd, timeout)

    def make_revert(self, repo, sha, default, branch, deadline):
        self.test.assertEqual(deadline, T0 + 30 * MIN)
        self.reverts.append((repo, sha, default, branch))

    def notify(self, title, text, priority="high", link=None):
        self.pushes.append((title, text, priority))
        return "sent"

    def sleep(self, s):
        self.test.assertGreater(s, 0)
        self.t += s


real_exec = mw._exec


class MergeWatchTest(unittest.TestCase):
    def setUp(self):
        self.w = World(self)
        self.w.full = []
        self.state = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.state)

    def go(self, *extra, repo="mmalyska/app", number=7):
        w, out = self.w, io.StringIO()
        with mock.patch.object(mw, "_exec", lambda *a, **kw: w.exec(*a, **kw)), \
                mock.patch.object(mw, "make_revert", w.make_revert), mock.patch.object(mw, "notify", w.notify), \
                mock.patch.object(mw, "now", lambda: w.t), mock.patch.object(mw, "sleep", w.sleep), \
                mock.patch.dict(os.environ, {"MERGE_PR": "fake-merge-pr", "MERGE_PR_STATE": self.state}), \
                mock.patch.object(sys, "argv", ["merge-watch", repo, str(number), "--json", *extra]), contextlib.redirect_stdout(out):
            code = mw.main()
        result = json.loads(out.getvalue())
        self.assertEqual(code, {"healthy": 0, "broken": 1, "reverted": 1, "error": 2, "stopped": 3,
                                "stop-failed": 4}[result["verdict"]])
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

    # A Renovate run on the default branch (T12): neither a failure nor a wait.
    def test_failed_renovate_run_is_no_failure(self):
        """N5: the scheduled Renovate workflow started on the merge commit; its failure must not revert a good merge."""
        self.w.runs["m1"] = [run_("Lint"), renovate_run()]
        self.w.checks["m1"].append(renovate_check())
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "workflows")["detail"], "2 runs and checks passed")
        self.assertEqual(self.w.reverts, [])

    def test_running_renovate_run_does_not_hold_the_watch(self):
        self.w.runs["m1"] = [run_("Lint"), renovate_run(status="in_progress")]
        self.w.checks["m1"].append(renovate_check(status="in_progress"))
        self.assert_healthy()
        self.assertLess(self.w.minutes(), 1, "a running Renovate run is not waited for")

    def test_renovate_run_at_another_ref_is_skipped_too(self):
        self.w.runs["m1"] = [run_("Lint"), renovate_run(ref="MMalyska/github-workflows/.github/workflows/run-renovate.yaml@v2")]
        self.w.checks["m1"].append(renovate_check())
        self.assert_healthy()

    def test_test_workflows_still_count_beside_a_renovate_run(self):
        self.w.runs["m1"] = [run_("Lint"), renovate_run("success"), run_("test", "failure", suite=2)]
        self.assert_broken("workflows", "workflow test: failure")

    def test_other_reusable_workflows_still_count(self):
        """Only the owner's run-renovate workflow is skipped: a test that calls another reusable workflow, or a workflow of
        the same name from elsewhere, still counts."""
        for ref in ("mmalyska/github-workflows/.github/workflows/test.yaml@main",
                    "someone/github-workflows/.github/workflows/run-renovate.yaml@main",
                    "mmalyska/app/.github/workflows/run-renovate.yaml@main"):
            with self.subTest(ref=ref):
                self.setUp()
                self.w.runs["m1"] = [run_("Lint"), renovate_run(ref=ref)]
                self.w.checks["m1"].append(renovate_check())
                self.assert_broken("workflows", "workflow Renovate: failure")

    def test_actions_suites_unknown_while_runs_cannot_be_read(self):
        """Without the runs a failing GitHub Actions suite may be Renovate's: unknown, never a revert. A status still counts."""
        self.w.checks["m1"].append(renovate_check())
        real = self.w.gh
        self.w.gh = lambda p, missing_ok=False: (_ for _ in ()).throw(mw.WatchError("HTTP 502")) if "/actions/" in p else real(p, missing_ok)
        result = self.go()
        self.assertEqual((result["verdict"], self.check(result, "workflows")["state"]), ("error", "unknown"), result)
        self.assertEqual((self.w.reverts, self.w.posted), ([], []))
        self.setUp()
        self.w.checks["m1"].append(renovate_check())
        self.w.statuses["m1"] = [{"context": "deploy", "state": "failure"}]
        self.w.gh = lambda p, missing_ok=False: (_ for _ in ()).throw(mw.WatchError("HTTP 502")) if "/actions/" in p else World.gh(self.w, p, missing_ok)
        self.assertEqual(self.go("--watch-only")["verdict"], "broken")

    # The second check: Argo CD.
    def test_sync_of_the_merge_commit_succeeded(self):
        self.w.apps = [app("web")]
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "synced; Healthy")

    def test_a_later_sync_counts(self):
        self.w.apps = [app("web", sync_rev="m2", op_rev="m2")]
        self.w.later[("m1", "m2")] = "ahead"
        self.assert_healthy()

    def test_reconciled_without_operation(self):
        self.w.apps = [app("web", op_rev="old")]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "reconciled, nothing to change; Healthy")

    def test_revision_not_observed_yet_is_waited_for(self):
        self.w.apps = lambda m: [app("web", sync_rev="old" if m < 4 else "m1", op_rev="old" if m < 5 else "m1",
                                     resources=[] if m >= 5 else [{"kind": "Deployment", "name": "web", "status": "OutOfSync"}])]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertGreaterEqual(self.w.minutes(), 5)
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "synced; Healthy")

    def test_sync_failed(self):
        self.w.apps = [app("web", op_phase="Failed")]
        self.assert_broken("app argocd/web", "sync Failed")

    def test_sync_never_came(self):
        self.w.apps = [app("web", sync_rev="old", op_rev="old")]
        self.w.later[("m1", "old")] = "behind"
        self.assert_broken("app argocd/web", "not done within 15 minutes: merge not observed by Argo CD yet")

    def test_out_of_sync_only_through_pruning(self):
        self.w.apps = [app("web", op_rev="old", resources=[
            {"kind": "ConfigMap", "name": "old", "status": "OutOfSync", "requiresPruning": True}])]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertIn("app argocd/web: needs prune, the owner's step: ConfigMap/old", result["notes"])

    def test_degraded_before_and_still(self):
        self.w.apps = [app("web", health="Degraded")]
        path_ = self.baseline({"web": "Degraded"})
        result = self.assert_healthy("--baseline", path_)
        self.assertIn("app argocd/web: was Degraded before the merge", result["notes"])

    def test_healthy_to_degraded(self):
        self.w.apps = [app("web", health="Degraded")]
        path_ = self.baseline({"web": "Healthy"})
        result = self.go("--watch-only", "--baseline", path_)
        self.assertEqual(result["verdict"], "broken")
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "synced; Healthy -> Degraded")

    def test_annotation_app_degraded_by_the_first_poll(self):
        """#94 review 1: source `cluster/a`, annotation `.;/shared`, a change in `shared/config.yaml`. merge-pr recorded it
        Healthy; synced and Degraded at the first look, it fails instead of taking Degraded as its baseline."""
        self.w.files[7] = [{"filename": "shared/config.yaml"}]
        self.w.apps = [app("a", path="cluster/a", paths=".;/shared", health="Degraded")]
        path_ = self.baseline({"a": "Healthy"})
        result = self.go("--watch-only", "--baseline", path_)
        self.assertEqual(result["verdict"], "broken")
        self.assertEqual(self.check(result, "app argocd/a")["detail"], "synced; Healthy -> Degraded")

    def test_annotation_app_degraded_before_passes_with_a_note(self):
        self.w.files[7] = [{"filename": "shared/config.yaml"}]
        self.w.apps = [app("a", path="cluster/a", paths=".;/shared", health="Degraded")]
        result = self.assert_healthy("--baseline", self.baseline({"a": "Degraded"}))
        self.assertIn("app argocd/a: was Degraded before the merge", result["notes"])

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
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "deploy waits for a manual sync")

    def test_other_repository_or_path_is_ignored(self):
        self.w.apps = [app("other-repo", repo="https://github.com/mmalyska/other", path="deploy/web", health="Degraded"),
                       app("other-path", path="deploy/api", health="Degraded"),
                       app("web", repo="git@github.com:mmalyska/App.git")]
        result = self.assert_healthy()
        self.assertEqual([c["check"] for c in result["checks"]], ["workflows", "app argocd/web"])
        self.assertEqual(self.w.full, ["argocd/web"], "full status only for the matching app")

    def test_multi_source_application(self):
        self.w.apps = [app("root", sources=[{"repoURL": "https://github.com/mmalyska/other", "path": "x"},
                                            {"repoURL": REPO_URL, "path": "deploy"}])]
        self.w.apps[0]["status"]["sync"] = {"revisions": ["o1", "m1"]}
        self.w.apps[0]["status"]["operationState"] = {"phase": "Succeeded", "syncResult": {"revisions": ["o1", "m1"]}}
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "app argocd/root")["detail"], "synced; Healthy")

    def test_home_ops_6917_root_app_not_refreshed(self):
        """home-ops #6917: files under cluster/apps/games/wow/. root-app's source `cluster` holds them, but its annotation
        does not cover them, so Argo CD never refreshes it for this push: only wow counts."""
        home = "https://github.com/mmalyska/app"
        self.w.files[7] = [{"filename": "cluster/apps/games/wow/values.yaml"}]
        self.w.apps = [app("root-app", sync_rev="old", op_rev="old",
                           sources=[{"repoURL": home, "path": "cluster/projects"}, {"repoURL": home, "path": "cluster/appsets"},
                                    {"repoURL": home, "path": "cluster"}],
                           paths="/cluster/projects;/cluster/appsets;/cluster/bootstrap-application.yaml"),
                       app("wow", path="cluster/apps/games/wow", paths=".")]
        self.w.later[("m1", "old")] = "behind"
        result = self.assert_healthy()
        self.assertEqual([c["check"] for c in result["checks"]], ["workflows", "app argocd/wow"])
        self.assertEqual(self.w.full, ["argocd/wow"])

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
        self.assertLessEqual(len(lines), mw.CAP + 3)
        self.assertIn("- ... and 6 more (--json)", lines)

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

    def renovate_pr(self):
        self.w.prs[7].update(user={"login": "bendo-bot[bot]"}, title="Update dependency foo to v1.2.3",
                             body="Bumps foo.\n\nPlan: someone/else:docs/plans/x/plan.md\nTask: T09\n")

    def test_recovery_pr_of_a_renovate_merge(self):
        self.renovate_pr()
        self.break_it()
        self.w.approve_at = 3
        self.assertEqual(self.go()["verdict"], "reverted")
        _, pr = self.w.posted[0]
        self.assertEqual(pr["title"], "Revert #7")
        body = pr["body"].splitlines()
        self.assertEqual(body[-2:], ["Policy: renovate", "Revert-of: mmalyska/app#7"])
        self.assertEqual(sum(l.startswith("Policy:") for l in body), 1)
        self.assertFalse([l for l in body if l.startswith(("Plan:", "Task:"))], "no plan and no task: the policy takes their place")
        self.assertIn("Renovate merges in this repository are paused until the owner writes `Resume` on this pull request", pr["body"])
        self.assertNotIn("The plan is paused", pr["body"])
        self.assertFalse(pr["draft"])
        self.assertIn("Renovate merges in this repository are paused", self.w.pushes[-1][1])

    def test_recovery_pr_of_a_plan_merge_still_names_the_plan(self):
        self.break_it()
        self.w.approve_at = 3
        self.go()
        body = self.w.posted[0][1]["body"]
        self.assertIn("The plan is paused until the owner writes `Resume`", body)
        self.assertNotIn("Policy:", body)
        self.assertNotIn("Renovate", self.w.pushes[-1][1])

    def test_existing_recovery_pr_of_a_renovate_merge_is_reused(self):
        self.renovate_pr()
        self.break_it()
        self.w.prs[8] = {"number": 8, "title": "Revert #7", "body": "x\nPolicy: renovate\nRevert-of: mmalyska/app#7\n",
                         "merged_at": None, "merge_commit_sha": None, "base": {"ref": "main"}, "state": "open",
                         "user": {"login": "agent-rosie"}, "html_url": "https://github.com/mmalyska/app/pull/8"}
        self.w.files[8] = self.w.files[7]
        self.w.approve_at = 1
        self.assertEqual(self.go()["verdict"], "reverted")
        self.assertEqual((self.w.reverts, [p for p, _ in self.w.posted]), ([], []))
        self.assertIn("Renovate merges in this repository are paused", self.w.pushes[-1][1])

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
        self.assertNotIn("rudi-the-brain", issue["body"], "merge-pr's output stays local")
        self.assertTrue(any("no review by rudi-the-brain" in d for d in result["diagnostics"]))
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
        self.assertIn("the recovery PR could not be opened", self.w.issues[0]["body"])
        self.assertNotIn("conflict", self.w.issues[0]["body"])

    # Review 1 of #67.
    def test_failure_survives_an_unreadable_cluster(self):
        self.break_it()
        self.w.apps = lambda m: (_ for _ in ()).throw(mw.WatchError("kubectl get: connection refused"))
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken")
        self.assertEqual(self.check(result, "argocd")["state"], "unknown")

    def test_failure_survives_unreadable_github(self):
        self.w.apps = [app("web", op_phase="Failed")]
        real = self.w.gh
        self.w.gh = lambda p, missing_ok=False: (_ for _ in ()).throw(mw.WatchError("HTTP 502")) if "/actions/" in p else real(p, missing_ok)
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken")
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "sync Failed")
        self.assertEqual(self.check(result, "workflows")["state"], "unknown")

    def test_recovery_merged_after_thirty_minutes_is_not_reverted(self):
        self.break_it()
        self.w.approve_at = 30
        self.w.merge_pr_cost = 1   # each call takes a minute: the one that merges starts before minute 30 and ends after it
        result = self.go()
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertIn("was not merged within 30 minutes", self.w.issues[0]["body"])
        self.assertLessEqual(self.w.stopped_at, 30 + 1 / 60, "no call runs past the 30 minutes")
        self.assertEqual(self.w.pushes[-1][2], "urgent")
        for timeout, left in self.w.merge_pr_timeouts:
            self.assertLessEqual(timeout, max(1, left), "merge-pr is bounded by the time left")

    def test_recovery_healthy_only_after_thirty_minutes(self):
        self.break_it()
        self.w.approve_at = 25
        self.w.recovery["apps"] = None
        self.w.recovery["runs"] = lambda m: [run_("Lint", status="in_progress" if m < 31 else "completed")]
        result = self.go()
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertIn("merged but is not healthy", self.w.issues[0]["body"])
        self.assertAlmostEqual(self.w.minutes(), 30, delta=0.1)

    def test_stalled_cluster_read_in_the_last_watch_stops_on_time(self):
        self.w.apps = [app("web", op_phase="Failed")]
        self.w.approve_at = 29.5
        self.w.recovery["apps"] = [app("web", sync_rev="r1", op_rev="r1")]
        self.w.kubectl_cost = 5    # each read of the app hangs for five minutes
        result = self.go()
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertIn("merged, but its health could not be read", self.w.issues[0]["body"])
        self.assertLessEqual(self.w.stopped_at, 30 + 1 / 60)

    def test_stalled_pr_read_stops_on_time(self):
        self.break_it()
        self.w.stall[lambda p: p.endswith("/pulls/8")] = 5   # every read of the recovery PR hangs
        result = self.go()
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertLessEqual(self.w.stopped_at, 30 + 1 / 60)
        self.assertGreater(self.w.stopped_at, 29)

    def test_no_look_starts_after_the_deadline(self):
        self.break_it()
        self.w.approve_at = 20
        self.w.recovery["runs"] = [run_("Lint", status="in_progress")]
        self.go()
        self.assertEqual([m for _, m in self.w.calls if m > 30 + 1 / 60], [])
        self.assertIn("not done within 15 minutes", self.w.issues[0]["body"])

    def test_late_start_still_looks(self):
        self.w.t = T0 + 40 * MIN
        result = self.assert_healthy()
        self.assertEqual(self.check(result, "workflows")["detail"], "2 runs and checks passed")

    def test_late_start_that_finds_a_break_stops_without_a_revert(self):
        self.w.t = T0 + 40 * MIN
        self.break_it()
        result = self.go()
        self.assertEqual(result["verdict"], "stopped")
        self.assertEqual(self.w.reverts, [])
        self.assertIn("no time is left for a recovery", self.w.issues[0]["body"])

    def test_watch_only_sends_no_push(self):
        self.w.apps = lambda m: (_ for _ in ()).throw(mw.WatchError("kubectl get: forbidden"))
        self.assertEqual(self.go("--watch-only")["verdict"], "error")
        self.assertEqual(self.w.pushes, [])

    def test_failed_workflow_kept_when_statuses_cannot_be_read(self):
        self.break_it()
        real = self.w.gh
        self.w.gh = lambda p, missing_ok=False: (_ for _ in ()).throw(mw.WatchError("HTTP 502")) if p.endswith("/status") else real(p, missing_ok)
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken")
        self.assertIn("workflow Image: Rebuild: failure", self.check(result, "workflows")["detail"])

    def test_unreadable_app_does_not_hide_one_never_applied(self):
        self.w.apps = [app("api", path="deploy"), app("web", sync_rev="old", op_rev="old")]
        self.w.later[("m1", "old")] = "behind"
        kube = self.w.kubectl
        self.w.kubectl = lambda args: (_ for _ in ()).throw(mw.WatchError("kubectl: forbidden")) if "api" in args else kube(args)
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken", result)
        self.assertEqual(self.check(result, "app argocd/api")["state"], "unknown")
        self.assertIn("not done within 15 minutes", self.check(result, "app argocd/web")["detail"])

    # Review 3 of #67.
    def test_running_workflow_expires_although_statuses_cannot_be_read(self):
        self.w.runs["m1"] = [run_("Image: Rebuild", status="in_progress")]
        real = self.w.gh
        self.w.gh = lambda p, missing_ok=False: (_ for _ in ()).throw(mw.WatchError("HTTP 502")) if p.endswith("/status") else real(p, missing_ok)
        result = self.go()
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertIn("not done within 15 minutes: still running: workflow Image: Rebuild",
                      self.check(result, "workflows")["detail"])
        self.assertEqual(len(self.w.reverts), 1, "the expired run starts the recovery")

    def ignored_workflow_and_unreadable_runs(self):
        self.w.repo = "mmalyska/slow"
        self.w.runs["m1"] = [run_("Lint"), run_("Codespaces", "failure", suite=5)]
        self.w.checks["m1"] = [{"id": 1, "name": "lint", "status": "completed", "conclusion": "success", "app": {"slug": "github-actions"},
                                "check_suite": {"id": 1}},
                               {"id": 2, "name": "prebuild", "status": "completed", "conclusion": "failure",
                                "app": {"slug": "github-actions"}, "check_suite": {"id": 5}}]
        real = self.w.gh
        self.w.gh = lambda p, missing_ok=False: (_ for _ in ()).throw(mw.WatchError("HTTP 502")) if "/actions/" in p else real(p, missing_ok)

    def test_ignored_workflow_with_unreadable_runs_is_not_a_failure(self):
        self.ignored_workflow_and_unreadable_runs()
        result = self.go(repo="mmalyska/slow")
        self.assertEqual(result["verdict"], "error", result)
        self.assertEqual(self.check(result, "workflows")["state"], "unknown")
        self.assertEqual((self.w.reverts, self.w.posted), ([], []), "no revert for a job of an ignored workflow")
        self.assertAlmostEqual(self.w.minutes(), 25, delta=0.1)

    def test_independent_failure_counts_with_unreadable_runs(self):
        self.ignored_workflow_and_unreadable_runs()
        self.w.statuses["m1"] = [{"context": "deploy", "state": "failure"}]
        result = self.go("--watch-only", repo="mmalyska/slow")
        self.assertEqual(result["verdict"], "broken", result)
        self.assertEqual(self.check(result, "workflows")["detail"], "status deploy: failure")
        self.assertLess(self.w.minutes(), 1)

    def test_first_watch_ends_at_fifteen_minutes_although_reads_stall(self):
        self.w.runs["m1"] = [run_("Image: Rebuild", status="in_progress")]
        self.w.stall[lambda p: "/check-suites" in p and self.w.minutes() >= 14.5] = 5
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken", result)
        self.assertIn("not done within 15 minutes", self.check(result, "workflows")["detail"])
        self.assertLessEqual(self.w.minutes(), 15 + 1 / 60)
        self.assertEqual([m for _, m in self.w.calls if m > 15 + 1 / 60], [])

    def test_first_watch_ends_at_fifteen_minutes_and_the_recovery_starts(self):
        self.w.runs["m1"] = [run_("Image: Rebuild", status="in_progress")]
        self.w.stall[lambda p: "/check-suites" in p and 14.5 <= self.w.minutes() < 20] = 5
        self.w.approve_at = 16
        result = self.go()
        self.assertEqual(result["verdict"], "reverted", result)
        merge_pr = [m for name, m in self.w.calls if name == "fake-merge-pr"]
        self.assertLessEqual(merge_pr[0], 15 + 1 / 60, "the recovery starts when the 15 minutes end")

    def test_late_start_takes_one_look_only(self):
        self.w.t = T0 + 40 * MIN
        self.w.runs["m1"] = [run_("Image: Rebuild", status="in_progress")]
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken", result)
        self.assertLess(self.w.minutes(), 40.1, "no polling after the window")

    def test_merge_pr_missing_ends_in_the_stop(self):
        self.break_it()
        self.w.merge_pr_error = "fake-merge-pr: [Errno 2] No such file or directory"
        result = self.go()
        self.assertEqual(result["verdict"], "stopped", result)
        self.assertEqual(self.w.issues[0]["title"], "STOP: agent merges")
        self.assertTrue(any("could not run" in d for d in result["diagnostics"]))

    def test_merge_pr_timeout_after_merging_is_rechecked(self):
        self.break_it()
        self.w.approve_at = 0

        def merged_then_timeout(*a, **kw):
            World.run(self.w, *a, **kw)
            raise mw.WatchError("fake-merge-pr: timed out")
        self.w.run = lambda args, *a, **kw: merged_then_timeout(args, *a, **kw) if args[0] == "fake-merge-pr" else real_exec(args, *a, **kw)
        self.assertEqual(self.go()["verdict"], "reverted")

    def test_pending_suite_without_runs_is_waited_for(self):
        self.w.runs["m1"] = []
        self.w.suites["m1"] = lambda m: [{"id": 3, "head_branch": "main", "status": "queued" if m < 4 else "completed",
                                          "conclusion": None if m < 4 else "failure", "app": {"slug": "github-actions"}}]
        self.w.checks["m1"] = lambda m: [] if m < 4 else [
            {"id": 9, "name": "build", "status": "completed", "conclusion": "failure", "app": {"slug": "github-actions"},
             "check_suite": {"id": 3}}]
        self.assert_broken("workflows", "check build: failure")
        self.assertGreaterEqual(self.w.minutes(), 4)

    def test_failed_check_of_a_feature_branch_suite_does_not_count(self):
        self.w.suites["m1"] = [{"id": 1, "head_branch": "main", "status": "completed", "conclusion": "success", "app": {"slug": "github-actions"}},
                               {"id": 4, "head_branch": "feature", "status": "completed", "conclusion": "failure", "app": {"slug": "github-actions"}}]
        self.w.checks["m1"].append({"id": 5, "name": "test", "status": "completed", "conclusion": "failure",
                                    "app": {"slug": "github-actions"}, "check_suite": {"id": 4}})
        self.assert_healthy()

    def test_progressing_then_degraded_without_baseline(self):
        self.w.apps = lambda m: [app("web", health="Progressing" if m < 5 else "Degraded")]
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken")
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "synced; Progressing -> Degraded")
        self.assertGreaterEqual(self.w.minutes(), 5)

    def test_progressing_as_before_passes_after_the_window(self):
        self.w.apps = [app("web", health="Progressing")]
        result = self.assert_healthy("--baseline", self.baseline({"web": "Progressing"}))
        self.assertAlmostEqual(self.w.minutes(), 15, delta=0.1)
        self.assertIn("app argocd/web: still Progressing after 15 minutes, as before the merge", result["notes"])

    def test_raw_output_stays_out_of_public_texts(self):
        self.break_it()
        secret = "proxy.internal.example.lan"
        self.w.merge_pr_output = f"- error GitHub: dial tcp {secret}:3128\n"
        result = self.go()
        self.assertEqual(result["verdict"], "stopped")
        for _, payload in self.w.posted:
            self.assertNotIn(secret, json.dumps(payload))
        self.assertTrue(any(secret in d for d in result["diagnostics"]))

    def test_refusal_of_merge_pr_is_quoted_whole(self):
        """A long refusal keeps its first line and its last (T06, M5: the start was cut)."""
        self.break_it()
        self.w.merge_pr_output = "".join(f"- FAIL check{i}: the repository's mode is report, not merge\n" for i in range(12))
        self.w.merge_pr_output += "- error last line\n"
        result = self.go()
        refusals = [d for d in result["diagnostics"] if d.startswith("merge-pr refused")]
        self.assertTrue(refusals, result["diagnostics"])
        for d in refusals:
            self.assertEqual(d.splitlines()[:2], ["merge-pr refused (exit 1):", "merge-pr: refused"])
            self.assertTrue(d.endswith("- error last line"), d[-80:])

    def test_raw_git_error_stays_out_of_the_stop_issue(self):
        self.break_it()
        secret = "proxy.internal.example.lan"
        with mock.patch.object(World, "make_revert", side_effect=mw.WatchError(f"git push: unable to access {secret}")):
            result = self.go()
        self.assertNotIn(secret, json.dumps(self.w.posted))
        self.assertNotIn(secret, json.dumps(self.w.pushes))
        self.assertIn(secret, json.dumps(result["diagnostics"]))

    def test_stop_issue_that_cannot_be_opened(self):
        self.break_it()
        post = self.w.gh_post

        def failing(p, payload):
            if "agent-platform/issues" in p:
                raise mw.WatchError("HTTP 403")
            return post(p, payload)
        self.w.gh_post = failing
        result = self.go()
        self.assertEqual(result["verdict"], "stop-failed")
        self.assertIsNone(result["stop_issue"])
        self.assertIn("could NOT be opened", self.w.pushes[-1][1])
        self.assertEqual(result["push"], "sent")
        lines = mw.short(result).splitlines()
        self.assertIn("- stop issue NOT OPENED", lines)
        self.assertIn("- push sent", lines)

    def test_baseline_record_found_by_default(self):
        self.w.apps = [app("web", health="Degraded")]
        self.baseline({"web": "Healthy"}, where=os.path.join(self.state, "mmalyska.app-7.json"))
        result = self.go("--watch-only")
        self.assertEqual(result["verdict"], "broken")
        self.assertEqual(self.check(result, "app argocd/web")["detail"], "synced; Healthy -> Degraded")

    def test_baseline_of_another_pr_is_an_error(self):
        result = self.go("--baseline", self.baseline({"web": "Healthy"}, number=6))
        self.assertEqual(result["verdict"], "error")
        self.assertIn("not mmalyska/app#7", result["error"])

    def test_no_record_is_noted(self):
        result = self.assert_healthy()
        self.assertIn("no record of merge-pr: the first look after the merge is the baseline", result["notes"])

    # Helpers.
    def baseline(self, health, number=7, where=None):
        """A record exactly as merge-pr writes it."""
        record = {"repository": "mmalyska/app", "pull_request": number, "head": "h1", "merge_commit": None,
                  "recorded_at": int(T0) - 5,
                  "applications": [{"name": name, "namespace": "argocd", "health": h, "sync": "Synced", "revision": "old",
                                    "automated": True, "needs_prune": []} for name, h in health.items()]}
        path_ = where or os.path.join(self.state, f"given-{number}.json")
        pathlib.Path(path_).write_text(json.dumps(record, indent=2) + "\n")
        return path_


class MatchingAppsTest(unittest.TestCase):
    """Which apps a push refreshes: Argo CD's manifest-generate-paths rule, else the source path."""
    HOME = "https://github.com/mmalyska/home-ops"
    ROOT = "/cluster/projects;/cluster/appsets;/cluster/bootstrap-application.yaml"

    def match(self, apps, files, repo="mmalyska/home-ops"):
        world = World(self)
        world.apps = apps
        with mock.patch.object(mw, "kubectl", world.kubectl):
            return mw.matching_apps(repo, files)

    def root(self, paths=ROOT):
        return app("root-app", sources=[{"repoURL": self.HOME, "path": "cluster/projects"},
                                        {"repoURL": self.HOME, "path": "cluster/appsets"},
                                        {"repoURL": self.HOME, "path": "cluster"}], paths=paths)

    def test_6917(self):
        apps = [self.root(), app("wow", repo=self.HOME, path="cluster/apps/games/wow", paths=".")]
        self.assertEqual(self.match(apps, ["cluster/apps/games/wow/values.yaml", "cluster/apps/games/wow/db.yaml"]),
                         ["argocd/wow"])

    def test_appsets_change_counts_root_app(self):
        self.assertEqual(self.match([self.root()], ["cluster/appsets/apps.yaml"]), ["argocd/root-app"])
        self.assertEqual(self.match([self.root()], ["cluster/projects/default.yaml"]), ["argocd/root-app"])

    def test_file_path_in_annotation(self):
        """A path naming a file covers that file only (Argo CD compares it for equality)."""
        self.assertEqual(self.match([self.root()], ["cluster/bootstrap-application.yaml"]), ["argocd/root-app"])
        self.assertEqual(self.match([self.root()], ["cluster/bootstrap-application.yaml.bak"]), [])
        self.assertEqual(self.match([self.root()], ["cluster/bootstrap-application.yaml/x"]), ["argocd/root-app"])

    def test_relative_dot(self):
        apps = [app("wow", repo=self.HOME, path="cluster/apps/games/wow", paths=".")]
        self.assertEqual(self.match(apps, ["cluster/apps/games/wow/a/b.yaml"]), ["argocd/wow"])
        self.assertEqual(self.match(apps, ["cluster/apps/games/wowx/b.yaml", "cluster/apps/games/c.yaml"]), [])

    def test_relative_dotdot_and_plain(self):
        """`..` and a plain relative path resolve against the source path, also outside it."""
        apps = [app("wow", repo=self.HOME, path="cluster/apps/games/wow", paths=".;../shared;values")]
        self.assertEqual(self.match(apps, ["cluster/apps/games/shared/cm.yaml"]), ["argocd/wow"])
        self.assertEqual(self.match(apps, ["cluster/apps/games/wow/values/x.yaml"]), ["argocd/wow"])
        self.assertEqual(self.match(apps, ["cluster/apps/games/other/cm.yaml"]), [])
        up = [app("up", repo=self.HOME, path="cluster/apps/games/wow", paths="../../../..")]
        self.assertEqual(self.match(up, ["README.md"]), ["argocd/up"], "`..` past the root is the root")

    def test_annotation_covers_more_than_the_source_path(self):
        apps = [app("wow", repo=self.HOME, path="cluster/apps/games/wow", paths="/shared/games")]
        self.assertEqual(self.match(apps, ["shared/games/x.yaml"]), ["argocd/wow"])
        self.assertEqual(self.match(apps, ["cluster/apps/games/wow/x.yaml"]), [], "the annotation replaces the source path")

    def test_multi_source_relative_to_each_source_of_this_repository(self):
        apps = [app("multi", sources=[{"repoURL": "https://github.com/mmalyska/other", "path": "charts/x"},
                                      {"repoURL": self.HOME, "path": "cluster/a"},
                                      {"repoURL": self.HOME, "path": "cluster/b"}], paths=".")]
        self.assertEqual(self.match(apps, ["cluster/a/v.yaml"]), ["argocd/multi"])
        self.assertEqual(self.match(apps, ["cluster/b/v.yaml"]), ["argocd/multi"])
        self.assertEqual(self.match(apps, ["charts/x/v.yaml"]), [], "a source of another repository does not count")
        self.assertEqual(self.match(apps, ["charts/x/v.yaml"], repo="mmalyska/other"), ["argocd/multi"])
        self.assertEqual(self.match(apps, ["cluster/a/v.yaml"], repo="mmalyska/other"), [])

    def test_glob(self):
        apps = [app("g", repo=self.HOME, path="cluster/apps/x", paths="/shared/*-secret.yaml")]
        self.assertEqual(self.match(apps, ["shared/db-secret.yaml"]), ["argocd/g"])
        self.assertEqual(self.match(apps, ["shared/a/db-secret.yaml", "shared/db.yaml"]), [], "`*` stays within a segment")

    def test_go_character_classes(self):
        """Go's filepath.Match, not Python's fnmatch: `[^a]` negates, `!` is a plain character, `\\` escapes; a malformed
        pattern never matches."""
        def g(pattern, files):
            return self.match([app("g", repo=self.HOME, path="x", paths=pattern)], files) == ["argocd/g"]
        self.assertTrue(g("/s/[^a].yaml", ["s/b.yaml"]))
        self.assertFalse(g("/s/[^a].yaml", ["s/a.yaml"]))
        self.assertTrue(g("/s/[!a].yaml", ["s/a.yaml"]), "in Go `[!a]` is `!` or `a`")
        self.assertTrue(g("/s/[!a].yaml", ["s/!.yaml"]))
        self.assertFalse(g("/s/[!a].yaml", ["s/b.yaml"]))
        self.assertTrue(g("/s/[a-c]x.yaml", ["s/bx.yaml"]))
        self.assertFalse(g("/s/[a-c]x.yaml", ["s/dx.yaml"]))
        self.assertTrue(g("/s/\\*.yaml", ["s/*.yaml"]))
        self.assertFalse(g("/s/\\*.yaml", ["s/a.yaml"]))
        self.assertTrue(g("/s/[\\]].yaml", ["s/].yaml"]))
        self.assertTrue(g("/s/?.yaml", ["s/a.yaml"]))
        self.assertFalse(g("/s?a.yaml", ["s/a.yaml"]), "`?` does not match `/`")
        for bad in ("/s/[a.yaml", "/s/[].yaml", "/s/[-a].yaml", "/s/[a-].yaml"):
            self.assertIsNone(mw.go_glob(bad.lstrip("/")), bad)
            self.assertFalse(g(bad, ["s/a.yaml", "s/-.yaml"]), bad)
        self.assertTrue(g("/s/[a.yaml", ["s/[a.yaml"]), "a malformed pattern still covers the same path (equality)")

    def test_without_annotation_unchanged(self):
        apps = [app("web", repo=self.HOME, path="cluster/apps/web"), self.root(paths=None)]
        self.assertEqual(self.match(apps, ["cluster/apps/web/values.yaml"]), ["argocd/root-app", "argocd/web"])
        self.assertEqual(self.match(apps, ["cluster/apps/other/values.yaml"]), ["argocd/root-app"])
        self.assertEqual(self.match(apps, ["README.md"]), [])

    def test_empty_annotation_is_none(self):
        """Argo CD treats an empty value (or only `;` and spaces) as no annotation."""
        apps = [app("web", repo=self.HOME, path="cluster/apps/web", paths=" ; ")]
        self.assertEqual(self.match(apps, ["cluster/apps/web/values.yaml"]), ["argocd/web"])
        self.assertEqual(self.match(apps, ["README.md"]), [])

    def test_annotation_with_newlines_and_tabs(self):
        """A block scalar leaves a newline in the value; records end with END, so it neither splits nor drops one."""
        apps = [app("wow", repo=self.HOME, path="cluster/apps/games/wow", paths="\n/shared;\t.\n"),
                app("web", repo=self.HOME, path="cluster/apps/web")]
        self.assertEqual(self.match(apps, ["shared/x.yaml", "cluster/apps/web/v.yaml"]), ["argocd/web", "argocd/wow"])
        self.assertEqual(self.match(apps, ["cluster/apps/games/wow/v.yaml"]), ["argocd/wow"])

    def test_unreadable_annotation_keeps_the_path_rule(self):
        """A record without the annotation column (cut short) falls back to the source path: toward watching."""
        out = f"argocd\twow\t{self.HOME}\tcluster/apps/games/wow\t{mw.END}argocd\troot-app\t\t\t{self.HOME} cluster;"
        with mock.patch.object(mw, "kubectl", lambda args: out):
            self.assertEqual(mw.matching_apps("mmalyska/home-ops", ["cluster/apps/games/wow/v.yaml"]),
                             ["argocd/root-app", "argocd/wow"])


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
                mw.make_revert("mmalyska/app", sha, "main", "revert/pr-7-abc", mw.now() + 600)
            log = git("log", "-1", "--format=%s%n%b", "revert/pr-7-abc", cwd=remote)
            self.assertEqual(log.splitlines()[0], 'Revert "T03: change a (#7)"')
            self.assertIn(f"This reverts commit {sha}.", log)
            self.assertEqual(git("show", "revert/pr-7-abc:a.txt", cwd=remote), "one\n")
            self.assertEqual(git("rev-parse", "main", cwd=remote).strip(), sha, "the default branch is untouched")


if __name__ == "__main__":
    unittest.main(verbosity=1)
