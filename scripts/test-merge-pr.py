#!/usr/bin/env python3
"""Tests for merge-pr with GitHub's and Argo CD's answers faked. merge-gate runs for real, on the same fakes. Needs `yq`.
Run: python3 scripts/test-merge-pr.py"""
import base64
import contextlib
import copy
import io
import json
import pathlib
import sys
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from datetime import datetime, timedelta, timezone
from unittest import mock
from urllib.parse import unquote

sys.dont_write_bytecode = True
path = pathlib.Path(__file__).parent / "merge-pr"
loader = SourceFileLoader("merge_pr", str(path))
mp = module_from_spec(spec_from_loader("merge_pr", loader))
loader.exec_module(mp)

LIST = """merging: on
repositories:
  mmalyska/agent-platform: { mode: report }
  mmalyska/app: { mode: merge, checks: [Lint] }
"""
OWNERS = "* @rudi-the-brain @mmalyska\n/.github/ @mmalyska\n/docs/plans/**/plan.md @mmalyska\n"
PLAN = """# Plan
```yaml
repositories:
  mmalyska/app:
    - src/**
    - deploy/**
    - .github/**
```
"""
PLAN_LINE = "Plan: mmalyska/agent-platform:docs/plans/p/plan.md\r\nTask: T03\r\n"
RULE = {"type": "pull_request", "parameters": {"required_approving_review_count": 1, "require_code_owner_review": True,
                                               "require_last_push_approval": True, "dismiss_stale_reviews_on_push": True}}
HEAD = "abc1234def"


def review(state="APPROVED", sha=HEAD, login="rudi-the-brain", at="2026-12-27T10:00:00Z", number=1):
    return {"id": number, "user": {"login": login}, "state": state, "commit_id": sha, "submitted_at": at}


def recovery(number, body=None, login="agent-rosie", repo="mmalyska/app"):
    """A recovery PR as the pulls list gives it."""
    return {"number": number, "user": {"login": login}, "base": {"repo": {"full_name": repo}},
            "body": body if body is not None else f"Revert.\n\n{PLAN_LINE}Revert-of: {repo}#5\n"}


def ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).strftime("%Y-%m-%dT%H:%M:%SZ")


def closed(pr, merged=True, **kw):
    """The PR as the list of closed PRs gives it, updated (and merged) some time ago."""
    return dict(pr, merged_at=ago(**kw) if merged else None, updated_at=ago(**kw))


def found(pr):
    """The same PR as GitHub's search gives it."""
    return {"number": pr["number"], "user": pr["user"], "body": pr["body"], "pull_request": {"merged_at": ago(hours=1)},
            "repository_url": f"https://api.github.com/repos/{pr['base']['repo']['full_name']}"}


def comment(body, login="mmalyska"):
    return {"user": {"login": login}, "body": body}


def app(name="web", path="deploy/web", health="Healthy", sync="Synced", repo="https://github.com/mmalyska/app.git", resources=(),
        automated=True, sources=None, paths=None):
    """paths: the argocd.argoproj.io/manifest-generate-paths annotation, None for none."""
    spec = {"syncPolicy": {"automated": {"prune": False}} if automated else {}}
    if sources:
        spec["sources"] = sources
    else:
        spec["source"] = {"repoURL": repo, "path": path}
    meta = {"name": name, "namespace": "argocd"}
    if paths is not None:
        meta["annotations"] = {"argocd.argoproj.io/manifest-generate-paths": paths}
    return {"metadata": meta, "spec": spec,
            "status": {"health": {"status": health}, "sync": {"status": sync, "revision": "old1234"}, "resources": list(resources)}}


class Fakes(unittest.TestCase):
    """GitHub's and Argo CD's answers, faked, and the helpers. The tests are in the classes below."""
    def setUp(self):
        self.files = {("mmalyska/agent-platform", "agent-rules/repositories.yaml"): LIST,
                      ("mmalyska/app", ".github/CODEOWNERS"): OWNERS,
                      ("mmalyska/agent-platform", ".github/CODEOWNERS"): OWNERS,
                      ("mmalyska/agent-platform", "docs/plans/p/plan.md"): PLAN,
                      ("mmalyska/agent-platform", "docs/plans/p/tasks.md"): "- [ ] T03 A task\n"}
        self.pr = {"state": "open", "draft": False, "base": {"ref": "main"}, "user": {"login": "agent-rosie"}, "labels": [],
                   "title": "T03: x", "head": {"sha": HEAD}, "changed_files": 1, "commits": 1, "body": f"What.\r\n\r\n{PLAN_LINE}",
                   "merged": False, "merge_commit_sha": None}
        self.changed = [{"filename": "src/a.py"}]
        self.commits = [{"sha": HEAD, "author": {"login": "agent-rosie"},
                         "commit": {"message": "feat: x", "author": {"name": "x"}, "verification": {"verified": True}}}]
        self.runs = [{"id": 1, "name": "Lint", "status": "completed", "conclusion": "success", "started_at": "x",
                      "app": {"slug": "actions"}}]
        self.reviews = [review()]
        self.issues = []                   # open issues of agent-platform
        self.open_prs = {}                 # repository -> open pull requests
        self.merged_prs = []               # what the search for merged recovery PRs finds
        self.closed_prs = {}               # repository -> closed pull requests, newest update first
        self.comments = {}                 # "repo#n" -> comments
        self.apps = []
        self.kubectl_fails = False
        self.merge_fails = False
        self.calls = []
        self.fail_reads = {}               # a path's start -> how many of its reads fail first
        self.extra = {}                    # more answers, by the path after repos/<owner>/<name>/
        self.state = tempfile.TemporaryDirectory()
        self.addCleanup(self.state.cleanup)

    def gh(self, path, missing_ok=False):
        for start, left in self.fail_reads.items():
            if path.startswith(start) and left:
                self.fail_reads[start] = left - 1
                raise mp.gate.GateError(f"GitHub, {path}: connection reset by peer")
        url, _, query = path.partition("?")
        params = dict(q.partition("=")[::2] for q in query.split("&") if q)
        page = int(params.get("page", 1))
        part = slice((page - 1) * 100, page * 100)
        if url == "search/issues":
            self.search = unquote(params["q"])
            return {"incomplete_results": False, "items": [found(p) for p in self.merged_prs][part]}
        repo, rest = "/".join(url.split("/")[1:3]), "/".join(url.split("/")[3:])
        if rest == "":
            return {"default_branch": "main"}
        if rest in self.extra:
            return copy.deepcopy(self.extra[rest])
        if rest.startswith("contents/"):
            self.assertEqual(query, "ref=HEAD", "files are read from the default branch only")
            text = self.files.get((repo, rest[len("contents/"):]))
            if text is None:
                self.assertTrue(missing_ok)
                return None
            return {"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}
        if repo == "mmalyska/app" and rest == "pulls/7":
            return copy.deepcopy(self.pr)
        if rest == "pulls" and params.get("state") == "open":
            return self.open_prs.get(repo, [])[part]
        if rest == "pulls" and params.get("state") == "closed":
            self.assertEqual((params.get("sort"), params.get("direction")), ("updated", "desc"))
            return self.closed_prs.get(repo, [])[part]
        if rest.startswith("issues/") and rest.endswith("/comments"):
            return self.comments.get(f"{repo}#{rest.split('/')[1]}", [])[part]
        if repo == "mmalyska/agent-platform" and rest == "issues":
            self.assertEqual(params.get("state"), "open")
            return self.issues[part]
        return {"pulls/7/files": self.changed[part], "pulls/7/commits": self.commits[part], "pulls/7/reviews": self.reviews[part],
                f"commits/{HEAD}/check-runs": {"check_runs": self.runs[part]},
                f"commits/{HEAD}/status": {"statuses": []}, "rules/branches/main": [copy.deepcopy(RULE)]}[rest]

    def fake_run(self, args):
        self.calls.append(args)
        if args[0] == "kubectl":
            if self.kubectl_fails:
                return 1, "", "forbidden"
            return 0, json.dumps({"items": self.apps}), ""
        if args[:3] == ["gh", "pr", "merge"]:
            if self.merge_fails:
                return 1, "", "Head branch was modified"
            self.pr.update({"state": "closed", "merged": True, "merge_commit_sha": "mmm9999"})
            return 0, "", ""
        raise AssertionError(f"unexpected call {args}")

    def merge_pr(self, *extra):
        out = io.StringIO()
        with mock.patch.object(mp.gate, "gh", self.gh), mock.patch.object(mp, "run", self.fake_run), \
                mock.patch.dict("os.environ", {"MERGE_PR_STATE": self.state.name}), mock.patch.object(mp, "RETRY_SECONDS", 0), \
                mock.patch.object(sys, "argv", ["merge-pr", "mmalyska/app", "7", "--json", *extra]), contextlib.redirect_stdout(out):
            code = mp.main()
        result = json.loads(out.getvalue())
        self.assertEqual(code, {"merged": 0, "would merge": 0, "refused": 1, "error": 2}[result["decision"]], result)
        return result

    def merge_calls(self):
        return [c for c in self.calls if c[:3] == ["gh", "pr", "merge"]]

    def assert_merged(self):
        result = self.merge_pr()
        self.assertEqual(result["decision"], "merged", result)
        self.assertEqual(self.merge_calls(), [["gh", "pr", "merge", "7", "--repo", "mmalyska/app", "--squash",
                                                "--match-head-commit", HEAD]])
        return result

    def assert_refused(self, name, text):
        """Only this one check fails, says why, and nothing merges."""
        result = self.merge_pr()
        self.assertEqual(result["decision"], "refused", result)
        self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], [name], result)
        self.assertIn(text, [c for c in result["checks"] if not c["ok"]][0]["detail"])
        self.assertEqual(self.merge_calls(), [])
        return result


class MergePrTest(Fakes):
    # A good merge
    def test_merges_the_approved_commit(self):
        result = self.assert_merged()
        self.assertEqual(result["merge_commit"], "mmm9999")
        saved = json.loads(pathlib.Path(result["baseline_file"]).read_text())
        self.assertEqual((saved["merge_commit"], saved["head"], saved["applications"]), ("mmm9999", HEAD, []))

    def test_dry_run(self):
        result = self.merge_pr("--dry-run")
        self.assertEqual((result["decision"], result["baseline_file"]), ("would merge", None))
        self.assertEqual(self.merge_calls(), [])
        self.assertEqual(list(pathlib.Path(self.state.name).iterdir()), [])

    def test_text_output(self):
        out = io.StringIO()
        self.apps = [app()]
        self.changed = [{"filename": "deploy/web/values.yaml"}]
        with mock.patch.object(mp.gate, "gh", self.gh), mock.patch.object(mp, "run", self.fake_run), \
                mock.patch.object(sys, "argv", ["merge-pr", "mmalyska/app", "7", "--dry-run"]), contextlib.redirect_stdout(out):
            self.assertEqual(mp.main(), 0)
        self.assertIn("merge-pr: would merge (mmalyska/app#7, commit abc1234)", out.getvalue())
        self.assertIn("- app argocd/web: Healthy, Synced", out.getvalue())

    # The switch
    def test_switch_off(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        for text in (LIST.replace("merging: on", "merging: off"), LIST.replace("merging: on\n", "")):
            self.files[key] = text
            self.calls = []
            with mock.patch.object(mp, "merge_gate", side_effect=AssertionError("the gate ran")):
                result = self.assert_refused("switch", "merging is off")
            self.assertEqual(len(result["checks"]), 1, "nothing else is asked while the switch is off")

    def test_mode_not_merge(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        for mode in ("approve", "report"):
            self.files[key] = LIST.replace("mode: merge", f"mode: {mode}")
            self.assert_refused("switch", f"mode is {mode}, not merge")

    def test_not_listed(self):
        self.files[("mmalyska/agent-platform", "agent-rules/repositories.yaml")] = "merging: on\nrepositories: {}\n"
        self.assert_refused("switch", "mode is off")

    def test_list_missing(self):
        del self.files[("mmalyska/agent-platform", "agent-rules/repositories.yaml")]
        self.assertIn("does not exist", self.merge_pr()["error"])

    # rudi's approval
    def test_no_review(self):
        self.reviews = [review(login="mmalyska")]
        self.assert_refused("approval", "has not reviewed it")

    def test_approval_on_an_older_commit(self):
        self.reviews = [review(sha="old0000")]
        self.assert_refused("approval", "of old0000, not of the head abc1234")

    def test_latest_review_counts(self):
        self.reviews = [review(number=1), review("CHANGES_REQUESTED", at="2026-12-27T11:00:00Z", number=2)]
        self.assert_refused("approval", "latest review is CHANGES_REQUESTED")
        self.reviews = [review("CHANGES_REQUESTED", number=1), review(at="2026-12-27T11:00:00Z", number=2),
                        review("PENDING", sha="x", at="2026-12-27T12:00:00Z", number=3)]
        self.calls = []
        self.assert_merged()

    # The gate, a second time
    def test_gate_says_no(self):
        self.changed = [{"filename": "other/a.py"}]
        self.assert_refused("gate", "scope: outside the plan: other/a.py")

    def test_ci_failed(self):
        self.runs[0]["conclusion"] = "failure"
        self.assert_refused("gate", "CI: Lint: failure")

    def test_wait_is_a_refusal(self):
        """The gate's `wait` for a plan's PR (the owner's decision of 2026-12-30) is a no for merge-pr, like any other."""
        for change, text in ((lambda: self.runs[0].update(status="in_progress", conclusion=None), "CI: Lint: still running"),
                             (lambda: setattr(self, "runs", []), "CI: Lint: missing")):
            with self.subTest(text):
                self.setUp()
                change()
                seen = []
                real = mp.merge_gate

                def gate_seen(repo, number):
                    seen.append(real(repo, number))
                    return seen[-1]
                with mock.patch.object(mp, "merge_gate", gate_seen):
                    self.assert_refused("gate", text)
                self.assertEqual([(g["kind"], g["wait"]) for g in seen], [("plan", True)])

    def test_new_commit_meanwhile(self):
        real = self.gh
        asked = []

        def later(p, missing_ok=False):
            got = real(p, missing_ok)
            if p == "repos/mmalyska/app/pulls/7":
                asked.append(p)
                if len(asked) > 2:
                    got["head"]["sha"] = "fff0000"
            return got
        self.gh = later
        self.assertIn("new commit", self.merge_pr()["error"])
        self.assertEqual(self.merge_calls(), [])

    def test_merge_call_fails(self):
        self.merge_fails = True
        result = self.merge_pr()
        self.assertEqual(result["decision"], "error")
        self.assertIn("Head branch was modified", result["error"])

    # Paths
    def test_owners_path_with_both_approvals(self):
        self.changed = [{"filename": ".github/workflows/x.yaml"}]
        self.reviews = [review(number=1), review(login="mmalyska", number=2)]
        self.assert_refused("owner's paths", "the owner merges it: .github/workflows/x.yaml")

    def test_hold_paths(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        self.files[key] = LIST.replace("checks: [Lint]", "checks: [Lint], hold_paths: [src/**]")
        self.assert_refused("hold_paths", "the owner merges it: src/a.py")

    def test_merge_paths(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        self.files[key] = LIST.replace("checks: [Lint]", "checks: [Lint], merge_paths: [deploy/**]")
        self.assert_refused("merge_paths", "outside: src/a.py")
        self.files[key] = LIST.replace("checks: [Lint]", "checks: [Lint], merge_paths: ['src/*.py']")
        self.assert_merged()

    # The stop issue
    def stop_issue(self, login, title="STOP: agent merges"):
        self.issues = [{"number": 3, "title": "Something else", "user": {"login": "agent-rosie"}},
                       {"number": 4, "title": title, "user": {"login": login}}]

    def test_stop_issue_by_rosie_and_by_the_owner(self):
        for login in ("agent-rosie", "mmalyska"):
            with self.subTest(login):
                self.setUp()
                self.stop_issue(login)
                self.assert_refused("stop", f"mmalyska/agent-platform#4 by {login}")

    def test_stop_issue_by_a_stranger(self):
        self.stop_issue("stranger")
        self.assert_merged()

    def test_stop_as_a_pull_request_does_not_count(self):
        self.stop_issue("agent-rosie")
        self.issues[1]["pull_request"] = {"url": "x"}
        self.assert_merged()

    def test_recovery_pr_refused_during_a_stop(self):
        self.pr["body"] += "Revert-of: mmalyska/app#5\n"
        self.stop_issue("agent-rosie")
        self.assert_refused("stop", "stop issue open")

    # The plan's pause
    def test_paused_by_an_open_recovery_pr(self):
        self.open_prs = {"mmalyska/app": [recovery(9)]}
        self.assert_refused("pause", "mmalyska/app#9 (Revert-of: mmalyska/app#5)")

    def test_paused_by_a_merged_recovery_pr_without_resume(self):
        self.merged_prs = [recovery(9, repo="mmalyska/agent-platform")]
        self.comments = {"mmalyska/agent-platform#9": [comment("Looks fine"), comment("Resume", login="agent-rosie")]}
        self.assert_refused("pause", "mmalyska/agent-platform#9")
        for word in ('"Revert-of"', "is:merged", "author:agent-rosie", "repo:mmalyska/app", "repo:mmalyska/agent-platform"):
            self.assertIn(word, self.search)

    def test_paused_by_a_just_merged_recovery_pr_missing_from_search(self):
        """It left the open list, and the search still sees it as open: the list of closed PRs finds it."""
        self.closed_prs = {"mmalyska/app": [closed(recovery(9), minutes=1)]}
        self.assert_refused("pause", "mmalyska/app#9")
        self.comments = {"mmalyska/app#9": [comment("Resume")]}
        self.assert_merged()

    def test_closed_list_stops_at_old_updates(self):
        """Older closed PRs come from the search; a closed recovery PR that was not merged does not pause."""
        self.closed_prs = {"mmalyska/app": [closed(recovery(8), merged=False, minutes=5)]
                           + [closed(recovery(100 + i, body="x"), hours=i) for i in range(99)]
                           + [closed(recovery(9), days=30)]}
        self.assert_merged()
        self.merged_prs = [recovery(9)]
        self.calls = []
        self.pr.update({"state": "open", "merged": False})
        self.assert_refused("pause", "mmalyska/app#9")

    def test_resume_by_the_owner(self):
        self.merged_prs = [recovery(9)]
        for text in ("Resume", "resume.\n\nRead the report.", "  RESUME  ", "`Resume`", "`Resume`.", "`resume.`\n\nWhy.",
                     "``Resume``"):
            with self.subTest(text):
                self.calls = []
                self.comments = {"mmalyska/app#9": [comment(text)]}
                self.assert_merged()
                self.pr.update({"state": "open", "merged": False})

    def test_resume_by_someone_else_or_in_other_words(self):
        self.merged_prs = [recovery(9)]
        for c in (comment("Resume", login="stranger"), comment("Resume", login="rudi-the-brain"),
                  comment("Do not resume yet"), comment("Resume later"), comment("`Resume`", login="stranger"),
                  comment("`Resume later`"), comment("`Resume` later"), comment("`Resume"), comment("Resume`"),
                  comment("Resume `now`")):
            with self.subTest(c):
                self.comments = {"mmalyska/app#9": [c]}
                self.assert_refused("pause", "mmalyska/app#9")

    def test_pause_read_that_fails_once_is_tried_again(self):
        """T06, M4: one reset read ended a dry run with exit 2. Each read of the pause check gets a second try."""
        self.merged_prs = [recovery(9)]
        self.comments = {"mmalyska/app#9": [comment("Resume")]}
        for start in ("repos/mmalyska/app/pulls?state=open", "repos/mmalyska/agent-platform/pulls?state=closed",
                      "search/issues", "repos/mmalyska/app/issues/9/comments"):
            with self.subTest(start):
                self.calls, self.fail_reads = [], {start: 1}
                self.assert_merged()
                self.assertEqual(self.fail_reads[start], 0, "the failure was met")
                self.pr.update({"state": "open", "merged": False})

    def test_pause_read_that_fails_twice_is_an_error(self):
        self.fail_reads = {"repos/mmalyska/agent-platform/pulls?state=closed": 2}
        result = self.merge_pr()
        self.assertEqual(result["decision"], "error")
        self.assertIn("connection reset", result["error"])
        self.assertEqual(self.merge_calls(), [])

    def test_pause_retry_waits(self):
        """`twice` waits once, RETRY_SECONDS (5), between a failed read and the second. Only merge-pr's own binding of `time`
        is replaced: the shared module stays, since subprocess sleeps through it on some Pythons (3.14 in CI)."""
        answers = [mp.MergeError("connection reset"), ["ok"]]

        def read(path):
            got = answers.pop(0)
            if isinstance(got, Exception):
                raise got
            return got
        with mock.patch.object(mp, "time") as clock:
            self.assertEqual(mp.twice(read, "repos/x/pulls"), ["ok"])
        clock.sleep.assert_called_once_with(5)
        self.assertEqual(mp.RETRY_SECONDS, 5)
        answers = [mp.MergeError("first"), mp.MergeError("second"), ["never read"]]
        with mock.patch.object(mp, "time") as clock, self.assertRaisesRegex(mp.MergeError, "second"):
            mp.twice(read, "repos/x/pulls")
        clock.sleep.assert_called_once_with(5)

    def test_pause_belongs_to_its_plan(self):
        other = f"Revert.\n\nPlan: mmalyska/agent-platform:docs/plans/q/plan.md\nTask: T01\nRevert-of: mmalyska/app#5\n"
        self.open_prs = {"mmalyska/app": [recovery(9, body=other), recovery(10, login="stranger"),
                                          recovery(11, body=f"Not a revert.\n{PLAN_LINE}")]}
        self.assert_merged()

    def test_recovery_pr_merges_while_its_plan_is_paused(self):
        self.pr["body"] += "Revert-of: mmalyska/app#5\n"
        self.open_prs = {"mmalyska/app": [recovery(7)]}
        self.merged_prs = [recovery(9)]
        result = self.assert_merged()
        self.assertIn("recovery PR", [c for c in result["checks"] if c["check"] == "pause"][0]["detail"])

    # Argo CD
    def test_affected_app_already_degraded(self):
        self.changed = [{"filename": "deploy/web/values.yaml"}]
        for health in ("Degraded", "Missing"):
            self.apps = [app(health=health)]
            self.assert_refused("Argo CD", f"app already unhealthy, the owner decides: argocd/web is {health}")

    def test_annotation_selects_like_merge_watch(self):
        """#94 review 1: the baseline holds every app merge-watch counts. Source `deploy/a` with the annotation `.;/deploy/shared`
        and a change in `deploy/shared/config.yaml`: the app is affected, so an already Degraded one is refused."""
        self.changed = [{"filename": "deploy/shared/config.yaml"}]
        for health in ("Degraded", "Missing"):
            with self.subTest(health):
                self.apps = [app("a", path="deploy/a", health=health, paths=".;/deploy/shared")]
                self.assert_refused("Argo CD", f"app already unhealthy, the owner decides: argocd/a is {health}")

    def test_annotation_baseline_and_exclusion(self):
        """A healthy app the annotation covers is in the baseline; one whose path holds the change but whose annotation does
        not (home-ops #6917's root-app) is not, and its health does not refuse the merge."""
        self.changed = [{"filename": "deploy/apps/games/wow/values.yaml"}]
        self.apps = [app("root-app", health="Degraded", sources=[{"repoURL": "https://github.com/mmalyska/app", "path": "deploy"}],
                         paths="/deploy/projects;/deploy/appsets;/deploy/bootstrap-application.yaml"),
                     app("wow", path="deploy/apps/games/wow", paths="."),
                     app("shared", path="deploy/apps/x", paths="/deploy/apps/games/*/values.yaml")]
        result = self.assert_merged()
        self.assertEqual([a["name"] for a in result["baseline"]], ["shared", "wow"])
        saved = json.loads(pathlib.Path(result["baseline_file"]).read_text())["applications"]
        self.assertEqual([(a["name"], a["health"]) for a in saved], [("shared", "Healthy"), ("wow", "Healthy")])

    def test_out_of_sync_only_through_pruning(self):
        self.changed = [{"filename": "deploy/web/values.yaml"}]
        prune = {"kind": "ConfigMap", "namespace": "web", "name": "old", "status": "OutOfSync", "requiresPruning": True}
        self.apps = [app(sync="OutOfSync", resources=[prune, {"kind": "Deployment", "name": "web", "status": "Synced"}])]
        result = self.assert_merged()
        want = [{"name": "web", "namespace": "argocd", "health": "Healthy", "sync": "OutOfSync", "revision": "old1234",
                 "sources": [{"index": 0, "revision": "old1234"}], "automated": True, "needs_prune": ["ConfigMap/web/old"]}]
        self.assertEqual(result["baseline"], want)
        self.assertEqual(json.loads(pathlib.Path(result["baseline_file"]).read_text())["applications"], want)

    def test_degraded_app_with_odd_path_or_host(self):
        self.changed = [{"filename": "deploy/web/values.yaml"}]
        for kw in ({"path": "./deploy/web"}, {"path": "deploy//web/"}, {"path": "deploy/x/../web"},
                   {"repo": "https://GitHub.com/MMalyska/app.git"}, {"repo": "ssh://git@GITHUB.COM/mmalyska/app"}):
            with self.subTest(kw):
                self.apps = [app(health="Degraded", **kw)]
                self.assert_refused("Argo CD", "argocd/web is Degraded")

    def test_baseline_of_a_multi_source_app(self):
        """The chart comes first, the matching Git source second: the revision is the Git source's."""
        self.changed = [{"filename": "deploy/web/values.yaml"}]
        a = app(sources=[{"repoURL": "https://charts.example/x", "chart": "x", "targetRevision": "1.2.3"},
                         {"repoURL": "https://github.com/mmalyska/app", "path": "deploy/web"}])
        a["status"]["sync"] = {"status": "Synced", "revisions": ["1.2.3", "git5678"]}
        self.apps = [a]
        result = self.assert_merged()
        saved = json.loads(pathlib.Path(result["baseline_file"]).read_text())["applications"]
        self.assertEqual([(x["revision"], x["automated"]) for x in saved], [("git5678", True)])

    def test_baseline_of_two_matching_sources(self):
        """#66: two sources of one app hold changed files; each one's index and revision is recorded, not only the first's."""
        self.changed = [{"filename": "deploy/web/values.yaml"}, {"filename": "deploy/db/values.yaml"}]
        self.pr["changed_files"] = 2
        a = app(sources=[{"repoURL": "https://github.com/mmalyska/app", "path": "deploy/web"},
                         {"repoURL": "https://charts.example/x", "chart": "x", "targetRevision": "1.2.3"},
                         {"repoURL": "https://github.com/mmalyska/app.git", "path": "deploy/db"},
                         {"repoURL": "https://github.com/mmalyska/app", "path": "deploy/cache"}])
        a["status"]["sync"] = {"status": "Synced", "revisions": ["git1111", "1.2.3", "git3333", "git4444"]}
        self.apps = [a]
        result = self.assert_merged()
        saved = json.loads(pathlib.Path(result["baseline_file"]).read_text())["applications"]
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["sources"], [{"index": 0, "revision": "git1111"}, {"index": 2, "revision": "git3333"}])
        self.assertEqual(saved[0]["revision"], "git1111")

    def test_baseline_of_automated_sync(self):
        self.changed = [{"filename": "deploy/web/values.yaml"}]
        cases = (("empty", {"automated": {}}, True), ("prune", {"automated": {"prune": True}}, True),
                 ("enabled", {"automated": {"enabled": True}}, True), ("disabled", {"automated": {"enabled": False}}, False),
                 ("null", {"automated": None}, False), ("none", {}, False))
        self.apps = []
        for name, policy, _ in cases:
            a = app(name)
            a["spec"]["syncPolicy"] = policy
            self.apps.append(a)
        result = self.assert_merged()
        saved = json.loads(pathlib.Path(result["baseline_file"]).read_text())["applications"]
        self.assertEqual({x["name"]: x["automated"] for x in saved}, {name: want for name, _, want in cases})

    def test_only_apps_of_this_repository_and_path(self):
        self.changed = [{"filename": "deploy/web/values.yaml"}]
        self.apps = [app("other-repo", health="Degraded", repo="https://github.com/mmalyska/home-ops"),
                     app("other-path", path="deploy/db", health="Degraded"),
                     app("prefix", path="deploy/we", health="Degraded"),
                     app("ssh", repo="git@github.com:mmalyska/app.git"),
                     app("multi", sources=[{"repoURL": "https://charts.example/x", "chart": "x"},
                                           {"repoURL": "https://github.com/mmalyska/App", "path": "deploy"}]),
                     app("root", path="", automated=False)]
        result = self.assert_merged()
        self.assertEqual([(a["name"], a["automated"]) for a in result["baseline"]], [("multi", True), ("root", False), ("ssh", True)])

    def test_argo_unreadable(self):
        self.kubectl_fails = True
        result = self.merge_pr()
        self.assertEqual(result["decision"], "error")
        self.assertIn("forbidden", result["error"])
        self.assertEqual(self.merge_calls(), [])

    # Every failure is named at once
    def test_all_reasons(self):
        self.reviews = []
        self.stop_issue("mmalyska")
        self.open_prs = {"mmalyska/app": [recovery(9)]}
        result = self.merge_pr()
        self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], ["approval", "stop", "pause"])

# Stage 5: Renovate PRs and their recovery PRs (merge policy, stage 5, T02)
RLIST = """merging: on
repositories:
  mmalyska/agent-platform: { mode: report }
  mmalyska/app: { mode: off, renovate: merge, checks: [Lint] }
"""
POLICY = r"""# Renovate policy
```yaml
merges_per_repository_per_day: 10
denylist:
  paths:
    "*": [".github/**"]
  dependencies:
    - name: cert-manager
      match: '(?<![\w.-])cert-manager(?![\w.-])'
```
"""
LIST_KEY = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
RENOVATE_LINE = "Revert-of: mmalyska/app#5\nPolicy: renovate\n"


def git_answers(commits):
    """GitHub's git data API for a few commits: {sha: ([parents], {path: text})}."""
    out = {}
    for sha, (parents, files) in commits.items():
        entries = []
        for path, text in sorted(files.items()):
            blob = mp.gate.blob_sha(text.encode())
            out[f"git/blobs/{blob}"] = {"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}
            entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob})
        out[f"git/commits/{sha}"] = {"tree": {"sha": f"tree-{sha}"}, "parents": [{"sha": p} for p in parents]}
        out[f"git/trees/tree-{sha}"] = {"tree": entries, "truncated": False}
    return out


def renovate_recovery(number, login="agent-rosie"):
    return recovery(number, body=f"merge-watch found a break.\n\n{RENOVATE_LINE}", login=login)


class RenovateMergeTest(Fakes):
    """A Renovate PR: renovate merge in place of mode merge, the repository's Renovate pause in place of the plan's."""
    def setUp(self):
        super().setUp()
        self.files[LIST_KEY] = RLIST
        self.files[("mmalyska/agent-platform", "agent-rules/renovate-policy.md")] = POLICY
        self.pr.update({"user": {"login": "bendo-bot[bot]"}, "head": {"sha": HEAD, "ref": "renovate/redis-7.x"},
                        "title": "chore(deps): update redis docker tag to v7.2.5", "mergeable": True, "body": "Renovate."})
        self.commits[0]["author"]["login"] = "bendo-bot[bot]"
        # The PR the recovery PRs below revert: another update, so the gate's "reverted before" passes.
        self.extra["pulls/5"] = {"user": {"login": "bendo-bot[bot]"}, "head": {"sha": "0ld0ld0", "ref": "renovate/mdurl-0.x"},
                                 "title": "fix(deps): update mdurl to 0.1.2", "changed_files": 1}
        self.extra["pulls/5/files"] = [{"filename": "package.json", "status": "modified", "patch": '@@ -1 +1 @@\n+"mdurl": "0.1.2"'}]

    def stop_issue(self, login):
        self.issues = [{"number": 4, "title": "STOP: agent merges", "user": {"login": login}}]


class RenovateMerge(RenovateMergeTest):
    def test_merges_with_mode_off(self):
        result = self.assert_merged()
        self.assertEqual(result["kind"], "renovate")
        self.assertEqual(result["checks"][0]["detail"], "merging on, renovate merge")
        self.assertEqual([c["check"] for c in result["checks"]],
                         ["switch", "gate", "approval", "owner's paths", "hold_paths", "merge_paths", "stop", "pause", "Argo CD"])

    def test_renovate_report_or_off(self):
        for setting in ("report", "off"):
            with self.subTest(setting):
                self.files[LIST_KEY] = RLIST.replace("renovate: merge", f"renovate: {setting}")
                with mock.patch.object(mp, "merge_gate", side_effect=AssertionError("the gate ran")):
                    self.assert_refused("switch", f"renovate is {setting}, not merge")
        self.files[LIST_KEY] = RLIST.replace("mode: off, renovate: merge", "mode: merge")
        self.assert_refused("switch", "the repository's renovate is off, not merge")

    def test_switch_off(self):
        self.files[LIST_KEY] = RLIST.replace("merging: on", "merging: off")
        result = self.assert_refused("switch", "merging is off")
        self.assertEqual(len(result["checks"]), 1)

    def test_gate_says_no(self):
        self.pr["title"] = "chore(deps): update helm release cert-manager to v1.17.0"
        self.assert_refused("gate", "denylisted dependencies: the branch or title names cert-manager")

    def test_hold_paths(self):
        self.files[LIST_KEY] = RLIST.replace("checks: [Lint]", "checks: [Lint], hold_paths: [src/**]")
        self.assert_refused("hold_paths", "the owner merges it: src/a.py")

    def test_approval_of_an_older_commit(self):
        self.reviews = [review(sha="old0000")]
        self.assert_refused("approval", "not of the head abc1234")

    def test_kind_changes_meanwhile(self):
        with mock.patch.object(mp, "merge_gate", lambda r, n: dict(mp.gate.Gate(r, n).result(), kind="plan", merging=True,
                                                                    renovate="merge", files=[])):
            self.assertIn("changed while merge-pr ran", self.merge_pr()["error"])
        self.assertEqual(self.merge_calls(), [])

    # The repository's Renovate pause
    def test_paused_by_an_open_recovery_pr(self):
        self.open_prs = {"mmalyska/app": [renovate_recovery(9)]}
        self.assert_refused("pause", "Renovate merges in mmalyska/app are paused until the owner writes Resume on: mmalyska/app#9")

    def test_open_recovery_pr_holds_despite_resume(self):
        """rudi, review 1 of #80: an open recovery PR holds unconditionally; the owner's Resume counts only once it is merged."""
        self.open_prs = {"mmalyska/app": [renovate_recovery(9)]}
        self.comments = {"mmalyska/app#9": [comment("Resume")]}
        self.assert_refused("pause", "mmalyska/app#9")
        self.open_prs = {}
        self.closed_prs = {"mmalyska/app": [closed(renovate_recovery(9), minutes=1)]}
        self.assert_merged()

    def test_plan_pause_keeps_resume_on_an_open_recovery(self):
        """The plan's pause is as in stage 4: Resume on an open recovery PR of the plan counts there."""
        self.files[LIST_KEY] = LIST
        self.pr.update({"user": {"login": "agent-rosie"}, "body": f"What.\r\n\r\n{PLAN_LINE}"})
        self.commits[0]["author"]["login"] = "agent-rosie"
        self.open_prs = {"mmalyska/app": [recovery(9)]}
        self.comments = {"mmalyska/app#9": [comment("Resume")]}
        self.assert_merged()

    def test_paused_by_a_merged_recovery_pr_without_resume(self):
        self.merged_prs = [renovate_recovery(9)]
        self.comments = {"mmalyska/app#9": [comment("Resume", login="stranger"), comment("Resume", login="rudi-the-brain")]}
        self.assert_refused("pause", "mmalyska/app#9 (Revert-of: mmalyska/app#5)")
        self.assertIn("repo:mmalyska/app", self.search)
        self.assertNotIn("repo:mmalyska/agent-platform", self.search, "the pause is per repository")

    def test_paused_by_a_just_merged_recovery_pr(self):
        self.closed_prs = {"mmalyska/app": [closed(renovate_recovery(9), minutes=1)]}
        self.assert_refused("pause", "mmalyska/app#9")

    def test_resume_by_the_owner(self):
        self.merged_prs = [renovate_recovery(9)]
        self.comments = {"mmalyska/app#9": [comment("Resume.\n\nThe new version is fixed upstream.")]}
        result = self.assert_merged()
        self.assertEqual([c for c in result["checks"] if c["check"] == "pause"][0]["detail"],
                         "no Renovate recovery PR of mmalyska/app without Resume (a plan's pause does not hold it)")

    def test_pause_is_per_repository_and_kind(self):
        """A Renovate recovery PR elsewhere, a plan's recovery PR here, one by a stranger: none pauses this repository."""
        self.open_prs = {"mmalyska/agent-platform": [renovate_recovery(9)],
                         "mmalyska/app": [recovery(10), renovate_recovery(11, login="stranger"),
                                          recovery(12, body="Policy: renovate\nNo revert line.\n")]}
        self.assert_merged()

    def test_stop_issue(self):
        self.stop_issue("agent-rosie")
        self.assert_refused("stop", "stop issue open")


class RenovateRecoveryMerge(RenovateMergeTest):
    """The recovery PR of a Renovate merge merges despite the Renovate pause, never despite a stop issue."""
    def setUp(self):
        super().setUp()
        self.pr.update({"user": {"login": "agent-rosie"}, "head": {"sha": HEAD, "ref": "revert/app-5"}, "title": "Revert",
                        "body": f"merge-watch found a break.\n\n{RENOVATE_LINE}"})
        self.commits[0]["author"]["login"] = "agent-rosie"
        self.changed = [{"filename": "src/a.py", "status": "modified"}]
        self.history("old\n")

    def history(self, head_text):
        self.extra = git_answers({"before0": ([], {"src/a.py": "old\n"}), "mmm5555": (["before0"], {"src/a.py": "new\n"}),
                                  HEAD: (["mmm5555"], {"src/a.py": head_text})})
        self.extra["pulls/5"] = {"user": {"login": "bendo-bot[bot]"}, "merged_at": "2026-12-30T10:00:00Z",
                                 "merge_commit_sha": "mmm5555", "merged_by": {"login": "agent-rosie"}}

    def test_merges_despite_the_pause(self):
        self.open_prs = {"mmalyska/app": [renovate_recovery(7), renovate_recovery(9)]}
        self.merged_prs = [renovate_recovery(8)]
        result = self.assert_merged()
        self.assertEqual(result["kind"], "renovate-recovery")
        self.assertIn("does not hold it", [c for c in result["checks"] if c["check"] == "pause"][0]["detail"])

    def test_refused_during_a_stop(self):
        self.stop_issue("mmalyska")
        self.assert_refused("stop", "stop issue open")

    def test_not_the_exact_revert(self):
        self.history("older\n")
        self.assert_refused("gate", "revert: src/a.py: not as the revert of mmm5555 leaves it")

    def test_renovate_off(self):
        self.files[LIST_KEY] = RLIST.replace("mode: off, renovate: merge", "mode: merge")
        self.assert_refused("switch", "the repository's renovate is off, not merge")


class PlanInPausedRepository(Fakes):
    def test_plan_pr_in_a_paused_repository_still_merges(self):
        """The Renovate pause holds only Renovate PRs: a plan's PR in the same repository merges."""
        self.files[LIST_KEY] = LIST.replace("mode: merge", "mode: merge, renovate: merge")
        self.open_prs = {"mmalyska/app": [renovate_recovery(9)]}
        self.merged_prs = [renovate_recovery(10)]
        result = self.assert_merged()
        self.assertEqual(result["kind"], "plan")
        self.assertEqual(self.pause_row(result),
                         "no plan recovery PR without Resume (a Renovate pause on mmalyska/app#9, mmalyska/app#10 holds only Renovate merges)")

    def pause_row(self, result):
        return [c for c in result["checks"] if c["check"] == "pause"][0]["detail"]

    def test_pause_row_of_a_plan_pr_says_what_it_checked(self):
        """Finding 6 (stage 5, N7): plan PR scratch #58 merged while Renovate recovery PR #56 was merged without Resume, and
        the row read "no recovery PR without Resume". It names the plan's recovery PRs and the Renovate pause it left alone."""
        self.files[LIST_KEY] = LIST.replace("mode: merge", "mode: merge, renovate: merge")
        self.closed_prs = {"mmalyska/app": [closed(renovate_recovery(56), minutes=5)]}
        self.assertEqual(self.pause_row(self.assert_merged()),
                         "no plan recovery PR without Resume (a Renovate pause on mmalyska/app#56 holds only Renovate merges)")
        for resume in (True, False):
            self.setUp()
            if resume:
                self.closed_prs = {"mmalyska/app": [closed(renovate_recovery(56), minutes=5)]}
                self.comments = {"mmalyska/app#56": [comment("Resume")]}
            self.assertEqual(self.pause_row(self.assert_merged()), "no plan recovery PR without Resume")

    def test_pause_row_words_never_change_the_decision(self):
        """The Renovate part of the row is only words: a comment read that fails there leaves it out, and the PR merges."""
        self.closed_prs = {"mmalyska/app": [closed(renovate_recovery(56), minutes=5)]}
        self.fail_reads = {"repos/mmalyska/app/issues/56/comments": 2}
        with mock.patch.object(mp.time, "sleep", lambda s: None):
            self.assertEqual(self.pause_row(self.assert_merged()), "no plan recovery PR without Resume")


if __name__ == "__main__":
    unittest.main()
