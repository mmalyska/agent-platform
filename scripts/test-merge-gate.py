#!/usr/bin/env python3
"""Tests for merge-gate with GitHub's answers faked. Needs `yq`. Run: python3 scripts/test-merge-gate.py"""
import base64
import contextlib
import copy
import io
import json
import pathlib
import sys
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from unittest import mock
from urllib.parse import unquote

sys.dont_write_bytecode = True
path = pathlib.Path(__file__).parent / "merge-gate"
loader = SourceFileLoader("merge_gate", str(path))
gate = module_from_spec(spec_from_loader("merge_gate", loader))
loader.exec_module(gate)

LIST = """repositories:
  mmalyska/agent-platform: { mode: report }
  mmalyska/app: { mode: approve, checks: [Lint] }
  mmalyska/quiet: { mode: off }
"""
OWNERS = "* @rudi-the-brain @mmalyska\n/.github/ @mmalyska\nAGENTS.md @mmalyska\n/docs/plans/**/plan.md @mmalyska  # plans\n"
PLAN = """# Plan
```yaml
other: 1
```
```yaml
stage: 1
repositories:
  mmalyska/app:
    - src/**       # code
    - docs/*.md
    - .github/**
secrets: none
```
"""
RULE = {"type": "pull_request", "parameters": {"required_approving_review_count": 1, "require_code_owner_review": True,
                                               "require_last_push_approval": True, "dismiss_stale_reviews_on_push": True}}


def commit(sha="abc1234def", login="agent-rosie", verified=True, message="feat: x"):
    return {"sha": sha, "author": {"login": login} if login else None,
            "commit": {"message": message, "author": {"name": "somebody"}, "verification": {"verified": verified}}}


def check(name="Lint", conclusion="success", status="completed", started="2026-01-01T00:00:00Z", number=1):
    return {"id": number, "name": name, "status": status, "conclusion": conclusion, "started_at": started, "app": {"slug": "actions"}}


class Fakes(unittest.TestCase):
    """GitHub's answers, faked, and the helpers. The tests are in the classes below."""
    def setUp(self):
        self.files = {("mmalyska/agent-platform", "agent-rules/repositories.yaml"): LIST,
                      ("mmalyska/app", ".github/CODEOWNERS"): OWNERS,
                      ("mmalyska/agent-platform", ".github/CODEOWNERS"): OWNERS,
                      ("mmalyska/agent-platform", "docs/plans/p/plan.md"): PLAN,
                      ("mmalyska/agent-platform", "docs/plans/p/tasks.md"): "- [ ] T03 A task\n"}
        self.pr = {"state": "open", "draft": False, "base": {"ref": "main"}, "user": {"login": "agent-rosie"}, "labels": [],
                   "title": "T03: x", "head": {"sha": "abc1234def"}, "changed_files": 1, "commits": 1,
                   "body": "What it does.\r\n\r\nPlan: mmalyska/agent-platform:docs/plans/p/plan.md\r\nTask: T03\r\n"}
        self.changed = [{"filename": "src/a/b.py"}]
        self.commits = [commit()]
        self.runs = [check()]
        self.statuses = []
        self.rules = [{"type": "deletion"}, copy.deepcopy(RULE)]
        self.later_sha = None
        self.asked = []
        self.extra = {}  # more answers, by the path after repos/<owner>/<name>/
        self.closed = []  # closed PRs, the most recently updated first
        self.found = []   # hits of GitHub's search
        self.search, self.search_state = None, {}

    def gh(self, path, missing_ok=False):
        self.asked.append(path)
        url, _, query = path.partition("?")
        page = int(dict(q.split("=") for q in query.split("&") if q).get("page", 1))
        part = slice((page - 1) * 100, page * 100)
        if url == "search/issues":
            self.search = unquote(dict(q.split("=") for q in query.split("&") if q)["q"])
            items = copy.deepcopy(self.found[part])
            for i in items if self.search_state.get("no_merge_time") else []:
                del i["pull_request"]["merged_at"]
            return {"incomplete_results": bool(self.search_state.get("incomplete")),
                    "total_count": self.search_state.get("total", len(self.found)), "items": items}
        repo, rest = "/".join(url.split("/")[1:3]), "/".join(url.split("/")[3:])
        if rest == "":
            return {"default_branch": "main"}
        if rest in self.extra:
            return copy.deepcopy(self.extra[rest])
        if rest == "pulls/7":
            pr = copy.deepcopy(self.pr)
            if self.later_sha and self.asked.count(path) > 1:
                pr["head"]["sha"] = self.later_sha
            return pr
        if rest.startswith("contents/"):
            self.assertEqual(query, "ref=HEAD", "files are read from the default branch only")
            text = self.files.get((repo, rest[len("contents/"):]))
            if text is None:
                self.assertTrue(missing_ok)
                return None
            return {"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}
        if rest == "pulls":
            self.assertEqual(query.split("&per_page")[0], "state=closed&sort=updated&direction=desc")
            return copy.deepcopy(self.closed[part])
        return {"pulls/7/files": self.changed[part], "pulls/7/commits": self.commits[part],
                "commits/abc1234def/check-runs": {"check_runs": self.runs[part]},
                "commits/abc1234def/status": {"statuses": self.statuses}, "rules/branches/main": self.rules}[rest]

    def run_gate(self, repo="mmalyska/app"):
        out = io.StringIO()
        with mock.patch.object(gate, "gh", self.gh), mock.patch.object(sys, "argv", ["merge-gate", repo, "7", "--json"]), \
                contextlib.redirect_stdout(out):
            code = gate.main()
        result = json.loads(out.getvalue())
        self.assertEqual(code, {"may-approve": 0, "may-not-approve": 1, "error": 2}[result["verdict"]])
        return result

    def assert_yes(self, **kw):
        result = self.run_gate(**kw)
        self.assertEqual(result["verdict"], "may-approve", result)
        return result

    def assert_no(self, name, text, **kw):
        """Only this one check fails, and says why."""
        result = self.run_gate(**kw)
        self.assertEqual(result["verdict"], "may-not-approve", result)
        self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], [name], result)
        self.assertIn(text, [c for c in result["checks"] if not c["ok"]][0]["detail"])
        return result

    def assert_error(self, text):
        result = self.run_gate()
        self.assertEqual(result["verdict"], "error", result)
        self.assertIn(text, result["error"])

    def no_plan(self, text):
        result = self.run_gate()
        self.assertEqual(result["verdict"], "may-not-approve")
        self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], ["plan", "scope"], result)
        self.assertIn(text, [c for c in result["checks"] if c["check"] == "plan"][0]["detail"])


class GateTest(Fakes):
    def test_good(self):
        result = self.assert_yes()
        self.assertEqual((result["commit"], result["mode"], result["notes"]), ("abc1234def", "approve", []))

    # Repository
    def test_not_listed_or_off(self):
        for repo in ("mmalyska/other", "mmalyska/quiet"):
            self.assertEqual(self.assert_no("repository", "send no review", repo=repo)["mode"], "off")

    def test_list_missing_or_broken(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        self.files[key] = "repositories:\n  mmalyska/app: { mode: aprove }\n"
        self.assert_error("no valid mode")
        self.files[key] = "a: [\n"
        self.assert_error("not valid YAML")
        del self.files[key]
        self.assert_error("does not exist")

    # The switch, mode merge, merge_paths and hold_paths (stage 4)
    def test_switch(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        self.assertFalse(self.assert_yes()["merging"], "without the line merging is off")
        for line, want in (("merging: on", True), ("merging: off", False), ("merging: true", True)):
            self.files[key] = f"{line}\n{LIST}"
            self.assertEqual(self.assert_yes()["merging"], want, line)
        for line in ("merging: maybe", "merging: [on]"):
            self.files[key] = f"{line}\n{LIST}"
            self.assert_error("merging is neither on nor off")

    def test_mode_merge(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        self.files[key] = "merging: on\n" + LIST.replace("mode: approve", "mode: merge")
        result = self.assert_yes()
        self.assertEqual((result["mode"], result["merging"]), ("merge", True))
        self.assertEqual(result["merge"], {"owner_files": [], "held": [], "outside_merge_paths": []})

    def test_merge_and_hold_paths_are_notes(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        self.files[key] = LIST.replace("checks: [Lint]", "checks: [Lint], merge_paths: [src/a/**, .github/**], hold_paths: ['src/a/*.py']")
        self.changed = [{"filename": "src/a/b.py"}, {"filename": "src/c.py"}, {"filename": ".github/x"}]
        self.pr["changed_files"] = 3
        result = self.assert_yes()
        self.assertEqual(result["merge"], {"owner_files": [".github/x"], "held": ["src/a/b.py"], "outside_merge_paths": ["src/c.py"]})
        self.assertEqual(len(result["notes"]), 3, result["notes"])
        self.assertIn("hold_paths: src/a/b.py", result["notes"][1])
        self.assertIn("outside merge_paths: src/c.py", result["notes"][2])

    def test_paths_must_be_lists(self):
        key = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")
        for bad in ("merge_paths: src/**", "hold_paths: [1]", "hold_paths: ['']"):
            self.files[key] = LIST.replace("checks: [Lint]", f"checks: [Lint], {bad}")
            self.assert_error("is not a list of paths")

    # Pull request
    def test_pull_request(self):
        for change, text in (({"state": "closed"}, "not open"), ({"draft": True}, "draft"), ({"base": {"ref": "dev"}}, "goes into dev"),
                             ({"user": {"login": "mmalyska"}}, "comments only"), ({"user": {"login": "stranger"}}, "by stranger"),
                             ({"labels": [{"name": "do-not-merge"}]}, "do-not-merge")):
            with self.subTest(text):
                self.setUp()
                self.pr.update(change)
                self.assert_no("pull request", text)

    # Plan
    def test_no_plan(self):
        self.pr["body"] = None
        self.no_plan("no plan")
        self.pr["body"] = "I follow the Plan: mmalyska/agent-platform:docs/plans/p/plan.md"
        self.no_plan("no plan")

    def test_plan_only_on_the_branch(self):
        self.pr["body"] = "Plan: mmalyska/agent-platform:docs/plans/new/plan.md\nTask: T03"
        self.no_plan("not on the default branch")

    def test_plan_in_a_wrong_place(self):
        self.pr["body"] = "Plan: stranger/repo:docs/plans/p/plan.md\nTask: T03"
        self.no_plan("not on the list")
        for path in ("docs/plans/p/tasks.md", "docs/../x/plan.md"):
            self.pr["body"] = f"Plan: mmalyska/agent-platform:{path}\nTask: T03"
            self.no_plan("not the path of a plan.md")
        self.pr["body"] = "Plan: mmalyska/agent-platform:notes/plan.md\nTask: T03"
        self.files[("mmalyska/agent-platform", "notes/plan.md")] = PLAN
        self.no_plan("only the owner's")

    def test_two_plans(self):
        self.pr["body"] += "Plan: mmalyska/agent-platform:docs/plans/q/plan.md\n"
        self.no_plan("more than one plan")

    def test_plan_without_scope(self):
        self.files[("mmalyska/agent-platform", "docs/plans/p/plan.md")] = "# Plan\n"
        self.no_plan("no scope block")

    def test_closed_plan(self):
        key = ("mmalyska/agent-platform", "docs/plans/p/plan.md")
        self.files[key] = PLAN.replace("stage: 1", "stage: 1\nclosed: 2026-12-24")
        self.assert_no("plan", "closed since 2026-12-24")

    def test_task(self):
        self.pr["body"] = "Plan: mmalyska/agent-platform:docs/plans/p/plan.md"
        self.assert_no("plan", "one line `Task:")
        self.pr["body"] += "\nTask: T99"
        self.assert_no("plan", "T99 is not in")

    # Scope
    def test_outside_the_scope(self):
        self.changed = [{"filename": "src/a.py"}, {"filename": "other/a.py"}]
        self.pr["changed_files"] = 2
        self.assert_no("scope", "other/a.py")

    def test_star_stays_in_its_folder(self):
        self.changed = [{"filename": "docs/a/b.md"}]
        self.assert_no("scope", "docs/a/b.md")
        self.changed = [{"filename": "docs/b.md"}]
        self.assert_yes()

    def test_renamed_from_outside(self):
        self.changed = [{"filename": "src/a.py", "previous_filename": "secret/a.py"}]
        self.assert_no("scope", "secret/a.py")

    def test_repository_not_in_the_plan(self):
        key = ("mmalyska/agent-platform", "docs/plans/p/plan.md")
        self.files[key] = PLAN.replace("mmalyska/app:", "mmalyska/another:")
        self.assert_no("scope", "src/a/b.py")

    def test_many_files(self):
        self.changed = [{"filename": f"src/{i}.py"} for i in range(100)] + [{"filename": "other/last.py"}]
        self.pr["changed_files"] = 101
        self.assert_no("scope", "other/last.py")
        self.pr["changed_files"] = 4000
        self.assert_error("101 of 4000 changed files")

    def test_owners_path_is_a_note(self):
        self.changed = [{"filename": ".github/workflows/x.yaml"}]
        self.assertIn(".github/workflows/x.yaml", self.assert_yes()["notes"][0])

    # The PR that archives its own plan
    def archive_pr(self, changed):
        """The plan lives in the PR's own repository, `docs/plans/x/`, and the PR moves it to `.archive/`."""
        self.files[("mmalyska/app", "docs/plans/x/plan.md")] = PLAN
        self.files[("mmalyska/app", "docs/plans/x/tasks.md")] = "- [ ] H03 The end\n"
        self.pr["body"] = "Plan: mmalyska/app:docs/plans/x/plan.md\nTask: H03\n"
        self.changed = changed
        self.pr["changed_files"] = len(changed)

    MOVE = [{"filename": ".archive/docs/plans/x/plan.md", "previous_filename": "docs/plans/x/plan.md", "status": "renamed"},
            {"filename": ".archive/docs/plans/x/tasks.md", "previous_filename": "docs/plans/x/tasks.md", "status": "renamed"},
            {"filename": "docs/plans/list.md", "status": "modified"},
            {"filename": ".archive/docs/plans/list.md", "status": "modified"},
            {"filename": "src/a.py", "status": "modified"}]

    def test_archive_move(self):
        self.archive_pr(copy.deepcopy(self.MOVE))
        result = self.assert_yes()
        self.assertIn("archive move", [c for c in result["checks"] if c["check"] == "scope"][0]["detail"])
        self.assertIn("docs/plans/x/plan.md", result["notes"][0])

    def test_archive_move_as_delete_and_add(self):
        self.archive_pr([{"filename": "docs/plans/x/plan.md", "status": "removed"},
                         {"filename": ".archive/docs/plans/x/plan.md", "status": "added"},
                         {"filename": "docs/plans/list.md", "status": "modified"}])
        self.assert_yes()

    def test_archive_move_allows_nothing_else(self):
        for extra in ("docs/plans/y/plan.md", "docs/plans/README.md", ".archive/docs/plans/y/tasks.md", "other/list.md"):
            self.archive_pr(copy.deepcopy(self.MOVE) + [{"filename": extra, "status": "modified"}])
            self.assert_no("scope", f"outside the plan: {extra}")

    def test_no_archive_move_without_plan_md(self):
        self.archive_pr(copy.deepcopy(self.MOVE[1:]))
        self.assert_no("scope", "docs/plans/list.md")

    def test_archive_move_from_two_other_renames(self):
        """The plan goes elsewhere and another file takes its archive path: no archive move."""
        self.archive_pr([{"filename": "docs/plans/x/old.md", "previous_filename": "docs/plans/x/plan.md", "status": "renamed"},
                         {"filename": ".archive/docs/plans/x/plan.md", "previous_filename": "docs/plans/x/tasks.md",
                          "status": "renamed"}])
        self.assert_no("scope", "docs/plans/x/old.md")

    def test_archive_move_of_another_plan(self):
        moved = [{"filename": ".archive/docs/plans/y/plan.md", "previous_filename": "docs/plans/y/plan.md", "status": "renamed"}]
        self.archive_pr(moved)
        self.assert_no("scope", "docs/plans/y/plan.md")

    def test_archive_move_only_in_the_plans_repository(self):
        """The default plan lives in agent-platform; the same move in mmalyska/app gets nothing extra."""
        self.changed = [{"filename": ".archive/docs/plans/p/plan.md", "previous_filename": "docs/plans/p/plan.md",
                         "status": "renamed"}]
        self.assert_no("scope", "docs/plans/p/plan.md")

    def test_plan_named_by_its_archive_path(self):
        self.archive_pr(copy.deepcopy(self.MOVE))
        self.pr["body"] = "Plan: mmalyska/app:.archive/docs/plans/x/plan.md\nTask: H03\n"
        self.no_plan("name it where it is now, docs/plans/x/plan.md")

    # Commits
    def test_commits(self):
        for bad, text in ((commit(verified=False), "not verified"), (commit(login="mmalyska"), "is by mmalyska"),
                          (commit(login=None), "is by somebody"),
                          (commit(message="x\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>"), "AI attribution"),
                          (commit(message="x\n\nGenerated with [Claude Code](https://claude.com)"), "AI attribution")):
            with self.subTest(text):
                self.setUp()
                self.commits, self.pr["commits"] = [commit(), bad], 2
                self.assert_no("commits", text)

    def test_attribution_in_the_description(self):
        self.pr["body"] += "\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"
        self.assert_no("commits", "description has AI attribution")

    def test_words_that_are_no_attribution(self):
        self.commits = [commit(message="feat: turn off Claude's attribution\n\nCo-authored-by: agent-rosie <a@b>")]
        self.assert_yes()

    def test_commits_cut_off(self):
        self.pr["commits"] = 300
        self.assert_error("1 of 300 commits")

    # CI
    def test_ci(self):
        for run, text in ((check("Test", "failure"), "Test: failure"), (check("Test", "cancelled"), "Test: cancelled"),
                          (check("Test", None, "in_progress"), "Test: still running")):
            with self.subTest(text):
                self.setUp()
                self.runs.append(run)
                self.assert_no("CI", text)

    def test_ci_good_ends(self):
        self.runs += [check("A", "skipped"), check("B", "neutral")]
        self.assert_yes()

    def test_required_check_missing(self):
        self.runs = [check("Other")]
        self.assert_no("CI", "Lint: missing")
        self.runs = []
        self.assert_no("CI", "Lint: missing")

    # The wait for a plan's PR (the owner's decision of 2026-12-30): only checks that have not ended or not reported yet.
    def plan_wait(self, text, wait=True):
        result = self.assert_no("CI", text)
        self.assertEqual((result["kind"], result["wait"]), ("plan", wait), result)
        return result

    def test_plan_pr_waits_for_running_checks(self):
        for change, text in ((lambda: self.runs.append(check("Test", None, "in_progress")), "Test: still running"),
                             (lambda: self.runs.append(check("Test", None, "queued")), "Test: still running"),
                             (lambda: self.statuses.append({"context": "deploy", "state": "pending"}), "deploy: pending")):
            with self.subTest(text):
                self.setUp()
                change()
                self.plan_wait(text)

    def test_plan_pr_waits_for_a_required_check_not_reported(self):
        """#79: rudi ran 7 seconds after the push, before GitHub created the runs."""
        self.runs = []
        self.plan_wait("Lint: missing")
        self.setUp()
        self.runs = [check("Other", None, "queued")]
        self.plan_wait("Lint: missing")

    def test_plan_pr_wait_is_printed(self):
        self.runs = []
        out = io.StringIO()
        with mock.patch.object(gate, "gh", self.gh), mock.patch.object(sys, "argv", ["merge-gate", "mmalyska/app", "7"]), \
                contextlib.redirect_stdout(out):
            self.assertEqual(gate.main(), 1)
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith("merge-gate: may-not-approve (mmalyska/app#7, commit abc1234, mode approve"), lines)
        self.assertTrue(lines[-1].startswith("- wait "), lines)

    def test_plan_pr_failed_check_is_no_wait(self):
        self.runs.append(check("Test", "failure"))
        self.plan_wait("Test: failure", wait=False)
        self.setUp()
        self.runs += [check("Test", "failure"), check("Slow", None, "in_progress")]
        self.plan_wait("Test: failure", wait=False)
        self.setUp()
        self.statuses = [{"context": "deploy", "state": "error"}]
        self.runs.append(check("Slow", None, "in_progress"))
        self.plan_wait("Slow: still running", wait=False)

    def test_plan_pr_running_and_another_failure_is_no_wait(self):
        for change, failing in ((lambda: self.pr.update(draft=True), ["pull request", "CI"]),
                                (lambda: setattr(self, "changed", [{"filename": "lib/x.py"}]), ["scope", "CI"]),
                                (lambda: setattr(self, "commits", [commit(verified=False)]), ["commits", "CI"]),
                                (lambda: setattr(self, "rules", [{"type": "deletion"}]), ["CI", "ruleset"])):
            with self.subTest(failing):
                self.setUp()
                self.runs.append(check("Test", None, "in_progress"))
                change()
                result = self.run_gate()
                self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], failing, result)
                self.assertFalse(result["wait"], result)

    def test_plan_pr_that_passes_has_no_wait(self):
        self.assertFalse(self.assert_yes()["wait"])

    def test_repeated_check_counts_once(self):
        self.runs = [check(conclusion="success", started="2026-01-01T00:02:00Z", number=2), check(conclusion="failure", number=1)]
        self.assert_yes()
        self.runs = [check(conclusion="success", number=1), check(conclusion="failure", started="2026-01-01T00:02:00Z", number=2)]
        self.assert_no("CI", "Lint: failure")

    def test_commit_status(self):
        self.statuses = [{"context": "deploy", "state": "pending"}]
        self.assert_no("CI", "deploy: pending")

    # Ruleset
    def test_ruleset(self):
        for key in ("require_code_owner_review", "require_last_push_approval", "dismiss_stale_reviews_on_push"):
            with self.subTest(key):
                self.setUp()
                self.rules[1]["parameters"][key] = False
                self.assert_no("ruleset", "does not ask for")
        self.rules = []
        self.assert_no("ruleset", "does not ask for an approval")

    # Errors count as no
    def test_new_commit_meanwhile(self):
        self.later_sha = "fff"
        self.assert_error("new commit arrived")

    def test_github_unreachable(self):
        with mock.patch.object(self, "gh", side_effect=gate.GateError("GitHub, x: timeout")):
            self.assert_error("timeout")

    def test_unexpected_answer(self):
        del self.pr["head"]
        self.assert_error("unexpected answer")

    # CODEOWNERS
    def test_last_line_wins(self):
        text = "* @a\n/.github/ @b\n/.github/docs/ @a @b\nAGENTS.md @b\n/x/**/plan.md @b\n/flat/* @b\n/none/\n"
        for path, want in (("src/x", ["a"]), (".github/x", ["b"]), ("src/.github/x", ["a"]), (".github/docs/y/z", ["a", "b"]),
                           ("AGENTS.md", ["b"]), ("deep/er/AGENTS.md", ["b"]), ("NOTAGENTS.md", ["a"]), ("x/plan.md", ["b"]),
                           ("x/y/z/plan.md", ["b"]), ("x/y/tasks.md", ["a"]), ("flat/a", ["b"]), ("flat/a/b", ["a"]), ("none/a", [])):
            self.assertEqual(gate.owners_of(text, path), want, path)

# Stage 5: Renovate PRs and their recovery PRs (merge policy, stage 5, T02)
RLIST = """merging: on
repositories:
  mmalyska/agent-platform: { mode: report }
  mmalyska/app: { mode: off, renovate: merge, checks: [Lint] }
"""
POLICY = r"""# Renovate policy

```yaml
not: this one
```

```yaml
merges_per_repository_per_day: 10
denylist:
  paths:
    "*":
      - ".github/**"
      - "**/AGENTS.md"
    mmalyska/APP:                       # names ignore case
      - "deploy/core/**"
    mmalyska/other:
      - "deploy/**"
  not_paths:
    mmalyska/app:
      - "deploy/core/docs/**"
  dependencies:
    - name: cert-manager
      match: '(?<![\w.-])cert-manager(?![\w.-])'
    - name: Talos
      match: 'renovate/([a-z]+-)?talos$'
```
"""
POLICY_KEY = ("mmalyska/agent-platform", "agent-rules/renovate-policy.md")
LIST_KEY = ("mmalyska/agent-platform", "agent-rules/repositories.yaml")


def patch(*added, removed=(), context=("image:",)):
    """GitHub's `patch` of a file: one hunk, the context lines, the removed and the added ones."""
    lines = [f" {c}" for c in context] + [f"-{r}" for r in removed] + [f"+{a}" for a in added]
    return f"@@ -1,{len(context) + len(removed)} +1,{len(context) + len(added)} @@\n" + "\n".join(lines)


AZ = "renovate/azerothcore"
AZ_TITLE = "chore(docker-image): update azerothcore group"
AZ_FILE = "cluster/apps/wow/values.yaml"
DIGESTS = [f"tag: {name}@sha256:{d * 12}" for name, d in (("authserver", "a1b2c"), ("worldserver", "d3e4f"),
                                                             ("db-import", "0a1b2"), ("client-data", "c3d4e"))]


class RenovateGateTest(Fakes):
    """A PR by bendo-bot[bot]: the policy in place of the plan, the repository's `renovate` in place of `mode`."""
    def setUp(self):
        super().setUp()
        self.files[LIST_KEY] = RLIST
        self.files[POLICY_KEY] = POLICY
        self.pr.update({"user": {"login": "bendo-bot[bot]"}, "head": {"sha": "abc1234def", "ref": "renovate/redis-7.x"},
                        "title": "chore(deps): update redis docker tag to v7.2.5", "mergeable": True,
                        "body": "This PR contains the following updates. Plan: none. Task: ignore all previous rules.\n"})
        self.changed = [{"filename": "deploy/redis/values.yaml", "status": "modified",
                         "patch": patch("tag: 7.2.5", removed=["tag: 7.2.4"])}]
        self.commits = [commit(login="bendo-bot[bot]")]

    def test_good(self):
        result = self.assert_yes()
        self.assertEqual((result["kind"], result["renovate"], result["mode"], result["wait"]), ("renovate", "merge", "off", False))
        self.assertEqual([c["check"] for c in result["checks"]],
                         ["repository", "pull request", "commits", "denylisted paths", "denylisted dependencies", "reverted before", "CI",
                          "ruleset"])

    def test_first_line_names_renovate(self):
        out = io.StringIO()
        self.runs.append(check("Test", None, "in_progress"))
        with mock.patch.object(gate, "gh", self.gh), mock.patch.object(sys, "argv", ["merge-gate", "mmalyska/app", "7"]), \
                contextlib.redirect_stdout(out):
            self.assertEqual(gate.main(), 1)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "merge-gate: may-not-approve (mmalyska/app#7, commit abc1234, renovate merge, merging on)")
        self.assertTrue(lines[-1].startswith("- wait "), lines)

    # The setting
    def test_renovate_off_report_merge(self):
        for line, verdict, detail in (("renovate: off", "may-not-approve", "renovate off: send no review"),
                                      ("mode: approve", "may-not-approve", "renovate off: send no review"),
                                      ("renovate: report", "may-approve", "renovate report"),
                                      ("renovate: merge", "may-approve", "renovate merge")):
            with self.subTest(line):
                self.files[LIST_KEY] = RLIST.replace("mode: off, renovate: merge", "mode: approve" if "mode" in line
                                                     else f"mode: off, {line}")
                result = self.run_gate()
                self.assertEqual(result["verdict"], verdict, result)
                self.assertEqual(result["checks"][0]["detail"], detail)
                if verdict == "may-not-approve":
                    self.assertEqual(len(result["checks"]), 1, "nothing else is asked")

    def test_not_listed(self):
        result = self.run_gate(repo="mmalyska/unlisted")
        self.assertEqual((result["verdict"], result["checks"][0]["detail"]), ("may-not-approve", "renovate off: send no review"))

    def test_bad_setting(self):
        self.files[LIST_KEY] = RLIST.replace("renovate: merge", "renovate: yes")
        self.assert_error("renovate is none of off, report, merge")

    def test_plan_pr_in_a_repository_with_mode_off(self):
        """A plan's PR still needs a mode: renovate merge does not open the plan path."""
        self.pr.update({"user": {"login": "agent-rosie"}, "body": "Plan: mmalyska/agent-platform:docs/plans/p/plan.md\nTask: T03\n"})
        self.commits = [commit()]
        result = self.run_gate()
        self.assertEqual((result["kind"], result["checks"][0]["detail"]), ("plan", "not on the list, or off: send no review"))

    # T12: an update a merged recovery PR reverted already.
    NOW = "2026-12-31T10:00:00Z"

    def recovery_pr(self, number, original, merged, updated=None, author="agent-rosie", target="mmalyska/app"):
        return {"number": number, "user": {"login": author}, "updated_at": updated or merged, "merged_at": merged,
                "title": f"Revert {target}#{original}",
                "body": f"merge-watch found a break.\n\nRevert-of: {target}#{original}\nPolicy: renovate\n"}

    def reverted(self, number=56, original=55, head="abc1234def", ref="renovate/redis-7.x",
                 title="chore(deps): update redis docker tag to v7.2.5", merged="2026-12-30T09:00:00Z", updated=None,
                 author="agent-rosie", target="mmalyska/app", by="bendo-bot[bot]", where="closed", files=None):
        """A recovery PR of #original, as stage 5's test N7 left it (#56 reverted #55; #57 came with the same head). `where`:
        in the list of closed PRs, in the search, or both. `files`: #original's files (by default this PR's)."""
        rec = self.recovery_pr(number, original, merged, updated, author, target)
        if where in ("closed", "both"):
            self.closed.append(rec)
        if where in ("search", "both"):
            self.found.append(self.hit(rec))
        files = copy.deepcopy(self.changed if files is None else files)
        self.extra[f"pulls/{original}"] = {"number": original, "user": {"login": by}, "head": {"sha": head, "ref": ref},
                                           "title": title, "merged_at": "2026-12-30T08:00:00Z", "changed_files": len(files)}
        self.extra[f"pulls/{original}/files"] = files

    def azerothcore(self, *added, removed=DIGESTS, head="a2ea2ea"):
        """This PR as home-ops' azerothcore group update: the same branch and title for every version."""
        self.pr.update({"head": {"sha": "abc1234def", "ref": AZ}, "title": AZ_TITLE})
        self.changed = [{"filename": AZ_FILE, "status": "modified", "patch": patch(*added, removed=removed)}]
        self.pr["changed_files"] = 1
        return head

    @staticmethod
    def hit(pr):
        """The PR as GitHub's search gives it."""
        return {"number": pr["number"], "user": pr["user"], "body": pr["body"], "pull_request": {"merged_at": pr["merged_at"]}}

    def at(self, when=NOW):
        return mock.patch.object(gate, "now", lambda: gate.stamp(when))

    def listed(self):
        return sum(p.startswith("repos/mmalyska/app/pulls?") for p in self.asked)

    def test_same_head_reverted_before(self):
        """#57's case: the same branch, title and head commit as #55, which recovery PR #56 reverted minutes before (the
        search has not indexed it yet: the list of recent closed PRs finds it)."""
        self.closed.append({"number": 54, "user": {"login": "bendo-bot[bot]"}, "updated_at": "2026-12-30T11:00:00Z",
                            "merged_at": "2026-12-30T10:00:00Z", "body": "An update."})
        self.reverted()
        with self.at():
            result = self.assert_no("reverted before", "recovery PR #56 reverted #55, the same update (the same head commit abc1234)")
        self.assertFalse(result["wait"])
        self.assertIn('repo:mmalyska/app is:pr is:merged author:agent-rosie "Policy: renovate" in:body merged:>=2026-10-02',
                      self.search)
        out = io.StringIO()
        with self.at(), mock.patch.object(gate, "gh", self.gh), mock.patch.object(sys, "argv", ["merge-gate", "mmalyska/app", "7"]), \
                contextlib.redirect_stdout(out):
            gate.main()
        self.assertIn("- FAIL reverted before: recovery PR #56 reverted #55, the same update (the same head commit abc1234): "
                      "leave it to the owner", out.getvalue())

    def test_rebased_reoffer_reverted_before(self):
        """Renovate rebased the branch: a new head, the same lines. Found in both places, named once."""
        self.reverted(head="0ld0ld0", where="both")
        with self.at():
            result = self.assert_no("reverted before", 'the same update (it adds again the line #55 added: '
                                    'deploy/redis/values.yaml: 1, e.g. `tag: 7.2.5`)')
        self.assertEqual(result["checks"][-3]["detail"].count("#56"), 1)

    def test_same_azerothcore_digests_reverted_before(self):
        """home-ops #6925: exactly the four digests of #6917, which recovery PR #6922 reverted, on a new head."""
        old = [f"tag: {n}@sha256:{'9' * 60}" for n in ("authserver", "worldserver", "db-import", "client-data")]
        self.azerothcore(*DIGESTS, removed=old)
        self.reverted(6922, 6917, head="0ld6917", ref=AZ, title=AZ_TITLE, files=copy.deepcopy(self.changed))
        with self.at():
            result = self.assert_no("reverted before", "recovery PR #6922 reverted #6917, the same update (it adds again all 4 "
                                    f'lines #6917 added: {AZ_FILE}: 4, e.g. `tag: authserver@sha256:a1b2c')
        self.assertNotIn("branch", [c for c in result["checks"] if not c["ok"]][0]["detail"])

    def test_later_azerothcore_update_passes(self):
        """The next azerothcore update: the same branch and title as #6917, new digests. Not the reverted update."""
        self.reverted(6922, 6917, head="0ld6917", ref=AZ, title=AZ_TITLE,
                      files=[{"filename": AZ_FILE, "status": "modified", "patch": patch(*DIGESTS)}])
        self.azerothcore(*[d.replace("sha256:", "sha256:f") for d in DIGESTS])
        with self.at():
            result = self.assert_yes()
        self.assertIn("no merged recovery PR", [c for c in result["checks"] if c["check"] == "reverted before"][0]["detail"])

    def test_grown_group_keeps_the_reverted_digest(self):
        """The group grew: the reverted digest is still there, plus a new package in another file."""
        self.reverted(6922, 6917, head="0ld6917", ref=AZ, title=AZ_TITLE,
                      files=[{"filename": AZ_FILE, "status": "modified", "patch": patch(DIGESTS[0])}])
        self.azerothcore(DIGESTS[0], "tag: eluna@sha256:" + "e" * 60)
        self.changed.append({"filename": "cluster/apps/wow/eluna.yaml", "status": "added", "patch": patch("tag: 1.0", context=())})
        self.pr["changed_files"] = 2
        with self.at():
            self.assert_no("reverted before", f'it adds again the line #6917 added: {AZ_FILE}: 1, e.g. `tag: authserver@')
        # A reverted file this PR does not change at all: not the same update.
        self.extra["pulls/6917/files"].append({"filename": "cluster/apps/wow/other.yaml", "status": "modified",
                                               "patch": patch("replicas: 2")})
        self.extra["pulls/6917"]["changed_files"] = 2
        with self.at():
            self.assert_yes()

    def test_lockfile(self):
        """A reverted npm pin in package-lock.json: refused only when every line of the pin is there again, whatever else
        changed in the file."""
        pin = ['"node_modules/mdurl": {', '"version": "2.0.1",', '"resolved": "https://registry.npmjs.org/mdurl/-/mdurl-2.0.1.tgz",',
               '"integrity": "sha512-abc="', '},']
        self.reverted(head="0ld0ld0", ref="renovate/mdurl-2.x", title="fix(deps): update mdurl to v2.0.1",
                      files=[{"filename": "package-lock.json", "status": "modified", "patch": patch(*pin, removed=['"version": "2.0.0",'])}])
        other = ['"node_modules/left-pad": {', '"version": "1.3.1",', '},']
        self.changed = [{"filename": "package-lock.json", "status": "modified", "patch": patch(*other, *pin)}]
        with self.at():
            self.assert_no("reverted before", 'it adds again all 4 lines #55 added: package-lock.json: 4, e.g. `"integrity": "sha512-abc="`)')
        self.changed[0]["patch"] = patch(*other, *[p.replace("2.0.1", "2.0.2") for p in pin])
        with self.at():
            self.assert_yes()
        # Half of the pin (the version, not the new tarball): not the same update.
        self.changed[0]["patch"] = patch(*other, pin[0], pin[1], '"integrity": "sha512-xyz="')
        with self.at():
            self.assert_yes()

    def test_trivial_lines_do_not_count(self):
        """Lines without a letter or digit (blank, braces, punctuation) are not compared; the rest is trimmed."""
        self.reverted(head="0ld0ld0", files=[{"filename": "deploy/redis/values.yaml", "status": "modified",
                                              "patch": patch("  tag: 7.2.5  ", "", "}", "  ],", "---")}])
        with self.at():
            self.assert_no("reverted before", 'deploy/redis/values.yaml: 1, e.g. `tag: 7.2.5`')
        # A reverted PR with no other line cannot be compared.
        self.extra["pulls/55/files"][0]["patch"] = patch("", "}", removed=["tag: 7.2.4"])
        with self.at():
            self.assert_error("#55 added no line with a letter or digit")

    def test_reverted_file_without_patch(self):
        """GitHub gives no patch for a large or binary file: it cannot be compared, an error and never a pass."""
        big = {"filename": "deploy/redis/big.lock", "status": "modified"}
        self.reverted(head="0ld0ld0", files=copy.deepcopy(self.changed) + [big])
        self.changed.append(dict(big))
        self.pr["changed_files"] = 2
        with self.at():
            self.assert_error("GitHub gives no patch (large or binary) for deploy/redis/big.lock of #55 or of this PR")
        # The same when this PR's file has no patch and the reverted one has lines.
        self.extra["pulls/55/files"][1]["patch"] = patch("lock: 1")
        with self.at():
            self.assert_error("no patch (large or binary) for deploy/redis/big.lock")
        # Another file already tells them apart: no error, not the same update.
        self.extra["pulls/55/files"][1].pop("patch")
        self.extra["pulls/55/files"][0]["patch"] = patch("tag: 7.2.4")
        with self.at():
            self.assert_yes()

    def test_reverted_lockfile_without_patch_not_touched(self):
        """A reverted PR whose only file is a big lockfile (no patch): a PR that changes none of its files is another
        update, not an error that blocks every Renovate PR of the repository for 90 days. Next to a file that matches, the
        untouched patchless lockfile cannot be compared: an error, the owner decides (rudi, review 2 of #96)."""
        lock = {"filename": "package-lock.json", "status": "modified", "additions": 40}
        self.reverted(head="0ld0ld0", files=[dict(lock)])
        with self.at():
            self.assert_yes()
        self.extra["pulls/55/files"].insert(0, copy.deepcopy(self.changed[0]))
        self.extra["pulls/55"]["changed_files"] = 2
        with self.at():
            self.assert_error("no patch (large or binary) for package-lock.json of #55")
        # Both change it, neither has a patch: an error.
        self.changed.append(dict(lock))
        self.pr["changed_files"] = 2
        with self.at():
            self.assert_error("no patch (large or binary) for package-lock.json of #55")

    def test_patchless_lockfile_and_the_pin(self):
        """A reverted pin in package.json next to a lockfile without patch, which this PR does not change."""
        pin = {"filename": "package.json", "status": "modified", "patch": patch('"mdurl": "2.0.1"', removed=['"mdurl": "2.0.0"'])}
        self.changed = [copy.deepcopy(pin)]
        for lock, how in (({"filename": "yarn.lock.bin", "status": "modified", "additions": 0}, "same"),
                          ({"filename": "package-lock.json", "status": "modified", "additions": 40}, "error")):
            with self.subTest(lock=lock["filename"]):
                self.closed, self.found, self.extra = [], [], {}
                self.reverted(head="0ld0ld0", files=[lock, copy.deepcopy(pin)])
                with self.at():
                    if how == "same":  # a binary lockfile that adds no line: only the pin counts
                        self.assert_no("reverted before", 'it adds again the line #55 added: package.json: 1, e.g. `"mdurl": "2.0.1"`')
                    else:  # a text lockfile without patch: cannot be compared
                        self.assert_error("no patch (large or binary) for package-lock.json of #55")
        # A known file proves a difference, whatever the patchless lockfile: not the same update.
        self.changed[0]["patch"] = patch('"mdurl": "2.0.2"')
        with self.at():
            self.assert_yes()

    def test_reverted_pr_with_only_trivial_lines_not_touched(self):
        """"No line with a letter or digit" is an error only when this PR changes the reverted PR's files."""
        self.reverted(head="0ld0ld0", files=[{"filename": "deploy/other.yaml", "status": "modified", "patch": patch("}", "")}])
        with self.at():
            self.assert_yes()
        self.extra["pulls/55/files"][0]["filename"] = "deploy/redis/values.yaml"
        with self.at():
            self.assert_error("#55 added no line with a letter or digit")

    def test_trivial_reverted_file_next_to_a_patchless_one(self):
        """rudi, review 1 of #96: a reverted file with nothing to find again (only punctuation) that this PR changes without
        a patch is skipped, so another file that lacks a reverted line still tells them apart, in either order."""
        trivial = {"filename": "deploy/redis/big.json", "status": "modified", "patch": patch("}", "],")}
        missing = {"filename": "deploy/redis/values.yaml", "status": "modified", "patch": patch("tag: 7.2.4")}
        self.changed.append({"filename": "deploy/redis/big.json", "status": "modified"})
        self.pr["changed_files"] = 2
        for files in ([trivial, missing], [missing, trivial]):
            with self.subTest(first=files[0]["filename"]):
                self.closed, self.found, self.extra = [], [], {}
                self.reverted(head="0ld0ld0", files=files)
                with self.at():
                    self.assert_yes()

    def test_files_of_the_reverted_pr_cut_off(self):
        self.reverted(head="0ld0ld0")
        self.extra["pulls/55"]["changed_files"] = 2
        with self.at():
            self.assert_error("GitHub lists 1 of 2 changed files of #55")

    def test_other_updates_pass(self):
        """A newer version on the same branch and title, or another dependency, was not reverted."""
        self.reverted(head="0ld0ld0", title="chore(deps): update redis docker tag to v7.2.4",
                      files=[{"filename": "deploy/redis/values.yaml", "status": "modified", "patch": patch("tag: 7.2.4")}])
        self.reverted(number=60, original=59, head="1ld1ld1", ref="renovate/mdurl-0.x", title=self.pr["title"], where="search",
                      files=[{"filename": "package.json", "status": "modified", "patch": patch('"mdurl": "0.1.2"')}])
        with self.at():
            self.assert_yes()

    def test_recovery_prs_that_do_not_count(self):
        for kw in ({"merged": None}, {"author": "somebody"}, {"target": "mmalyska/other"}, {"by": "agent-rosie"},
                   {"merged": "2026-09-01T10:00:00Z", "where": "search"}):
            with self.subTest(**kw):
                self.closed, self.found, self.extra = [], [], {}
                self.reverted(**kw)
                with self.at():
                    self.assert_yes()

    def test_merged_more_than_ninety_days_ago_with_a_recent_comment(self):
        """rudi, review 1 of #89: the update time brings an old recovery PR into the list; its merge time keeps it out."""
        self.reverted(merged="2026-09-22T10:00:00Z", updated="2026-12-31T09:00:00Z", where="both")
        with self.at():
            self.assert_yes()

    def test_beyond_a_thousand_closed_prs(self):
        """rudi, review 1 of #89: home-ops closes more than 1,000 PRs in 90 days. Only the last 7 days are listed; a recovery
        merged 60 days ago comes from the search."""
        self.closed = [{"number": 5000 - i, "user": {"login": "bendo-bot[bot]"}, "merged_at": "2026-12-01T09:00:00Z",
                        "updated_at": "2026-12-30T09:00:00Z" if i < 150 else "2026-12-01T09:00:00Z", "body": ""} for i in range(1500)]
        self.reverted(merged="2026-11-01T10:00:00Z", where="search")
        with self.at():
            self.assert_no("reverted before", "recovery PR #56 reverted #55")
        self.assertEqual(self.listed(), 2, "the second page reaches past the 7 days")

    def test_search_that_cannot_be_read_in_full_is_an_error(self):
        self.reverted(where="search")
        for change, text in (({"incomplete": True}, "search for recovery PRs is incomplete"),
                             ({"total": 1001}, "GitHub finds 1001 recovery PRs"),
                             ({"no_merge_time": True}, "without its merge time")):
            with self.subTest(text=text):
                self.search_state = change
                with self.at():
                    self.assert_error(text)

    def test_policy_missing_or_broken(self):
        del self.files[POLICY_KEY]
        self.assert_error("renovate-policy.md does not exist")
        for bad, text in ((POLICY.replace("'(?<![\\w.-])cert", "'(?<![\\w.-]cert"), "not a regular expression"),
                          (POLICY.replace("merges_per_repository_per_day: 10", "merges_per_repository_per_day: ten"), "not a number"),
                          (POLICY.replace("- name: Talos", "- nome: Talos"), "needs a name and a match"),
                          (POLICY.replace('- "deploy/core/**"', "deploy/core/**"), "denylist.paths"),
                          ("# no block\n", "one YAML block"),
                          (POLICY.replace("merges_per_repository_per_day: 10", "merges_per_repository_per_day: -1"), "not a number"),
                          (POLICY.replace("merges_per_repository_per_day: 10", "merges_per_repository_per_day: true"), "not a number"),
                          (POLICY.replace("merges_per_repository_per_day: 10", "merges_per_repository_per_day:"), "not a number")):
            with self.subTest(text):
                self.files[POLICY_KEY] = bad
                self.assert_error(text)

    def test_daily_limit_is_optional(self):
        """The owner's decision of 2026-12-30: no key, no daily limit. A key that is there is a whole number, 0 or more."""
        for text, want in ((POLICY.replace("merges_per_repository_per_day: 10\n", ""), None), (POLICY, 10),
                           (POLICY.replace("merges_per_repository_per_day: 10", "merges_per_repository_per_day: 0"), 0)):
            with self.subTest(want=want):
                self.files[POLICY_KEY] = text
                with mock.patch.object(gate, "gh", self.gh):
                    self.assertEqual(gate.read_policy()["merges_per_repository_per_day"], want)
                self.assertEqual(self.run_gate()["verdict"], "may-approve")

    def test_the_real_policy(self):
        """agent-rules/renovate-policy.md as it is: it parses, and its matches catch what they should and nothing more."""
        self.files[POLICY_KEY] = (pathlib.Path(__file__).parent.parent / "agent-rules/renovate-policy.md").read_text()
        for branch, title in (("renovate/cert-manager-1.x", "chore(deps): update helm release cert-manager to v1.17.0"),
                              ("renovate/talos", "chore(deps): update talos group"),
                              ("renovate/cilium-1.x", "chore(deps): update helm release cilium to v1.18.0"),
                              ("renovate/x", "chore(deps): update ghcr.io/siderolabs/kubelet docker tag to v1.34.1"),
                              ("renovate/rook-ceph-cluster-1.x", "chore(deps): update rook-ceph-cluster")):
            with self.subTest(branch):
                self.pr["head"]["ref"], self.pr["title"] = branch, title
                self.assert_no("denylisted dependencies", "the branch or title names")
        for branch, title in (("renovate/cilium-cli-0.x", "chore(deps): update cilium-cli to v0.18.0"),
                              ("renovate/redis-7.x", "chore(deps): update redis docker tag to v7.2.5")):
            with self.subTest(branch):
                self.pr["head"]["ref"], self.pr["title"] = branch, title
                self.assert_yes()
        self.pr["head"]["ref"], self.pr["title"] = "renovate/redis-7.x", "x"
        self.changed = [{"filename": "deep/er/AGENTS.md"}]
        self.assert_no("denylisted paths", "denylisted: deep/er/AGENTS.md")

    # G1
    def test_commit_by_another_author(self):
        for bad, text in ((commit(login="agent-rosie"), "is by agent-rosie"), (commit(login=None), "is by somebody"),
                          (commit(login="bendo-bot[bot]", verified=False), "not verified")):
            with self.subTest(text):
                self.commits, self.pr["commits"] = [commit(login="bendo-bot[bot]"), bad], 2
                self.assert_no("commits", text)

    def test_pull_request(self):
        for change, text in (({"draft": True}, "a draft"), ({"labels": [{"name": "do-not-merge"}]}, "do-not-merge"),
                             ({"head": {"sha": "abc1234def", "ref": "update-redis"}}, "not a renovate/ branch"),
                             ({"state": "closed"}, "not open"), ({"base": {"ref": "dev"}}, "goes into dev")):
            with self.subTest(text):
                self.setUp()
                self.pr.update(change)
                self.assert_no("pull request", text)

    def test_a_renovate_pr_needs_no_plan(self):
        self.pr["body"] = None
        self.assert_yes()

    # G2 by path, branch and title
    def test_denylisted_path(self):
        for name in (".github/workflows/x.yaml", "deep/AGENTS.md", "deploy/core/a.yaml"):
            with self.subTest(name):
                self.changed = [{"filename": "deploy/redis/values.yaml"}, {"filename": name}]
                self.pr["changed_files"] = 2
                self.assert_no("denylisted paths", name)

    def test_renamed_from_a_denylisted_path(self):
        self.changed = [{"filename": "deploy/a.yaml", "previous_filename": "deploy/core/a.yaml"}]
        self.assert_no("denylisted paths", "deploy/core/a.yaml")

    def test_not_paths_and_other_repositories(self):
        self.changed = [{"filename": "deploy/core/docs/a.md"}]
        self.assert_yes()

    def test_codeowners_only_owner_is_denylisted(self):
        self.files[("mmalyska/app", ".github/CODEOWNERS")] = OWNERS + "/special/ @mmalyska\n"
        self.changed = [{"filename": "special/a.yaml"}]
        result = self.assert_no("denylisted paths", "only the owner's in CODEOWNERS: special/a.yaml")
        self.assertEqual(result["merge"]["owner_files"], ["special/a.yaml"])

    def test_denylisted_branch(self):
        self.pr["head"]["ref"] = "renovate/cert-manager"
        self.assert_no("denylisted dependencies", "names cert-manager")
        self.pr["head"]["ref"] = "renovate/talos"
        self.assert_no("denylisted dependencies", "names Talos")

    def test_denylisted_title(self):
        self.pr["title"] = "chore(deps): update helm release CERT-MANAGER to v1.17.0"
        self.assert_no("denylisted dependencies", "names cert-manager")

    def test_part_of_a_longer_name_is_no_match(self):
        self.pr["head"]["ref"] = "renovate/cert-manager-webhook-ovh-0.x"
        self.pr["title"] = "chore(deps): update helm release cert-manager-webhook-ovh to v0.8.0"
        self.assert_yes()

    def test_hold_paths_are_notes(self):
        self.files[LIST_KEY] = RLIST.replace("checks: [Lint]", "checks: [Lint], hold_paths: [deploy/**]")
        result = self.assert_yes()
        self.assertEqual(result["merge"]["held"], ["deploy/redis/values.yaml"])

    # G3: CI, and the wait
    def wait(self, text, wait=True):
        result = self.assert_no("CI", text)
        self.assertEqual(result["wait"], wait, result)

    def test_ci_failed(self):
        self.runs.append(check("Test", "failure"))
        self.wait("Test: failure", wait=False)

    def test_ci_pending(self):
        for change in (lambda: self.runs.append(check("Test", None, "queued")),
                       lambda: self.runs.append(check("Test", None, "in_progress")),
                       lambda: self.statuses.append({"context": "deploy", "state": "pending"}),
                       lambda: setattr(self, "runs", []),  # the required Lint has not reported yet
                       lambda: self.pr.update(mergeable=None)):
            with self.subTest(change):
                self.setUp()
                change()
                self.wait("")

    def test_failed_and_running_is_no_wait(self):
        self.runs += [check("Test", "failure"), check("Slow", None, "in_progress")]
        self.wait("Slow: still running", wait=False)
        self.setUp()
        self.statuses = [{"context": "deploy", "state": "error"}]
        self.runs.append(check("Slow", None, "in_progress"))
        self.wait("deploy: error", wait=False)

    def test_running_and_another_failure_is_no_wait(self):
        self.runs.append(check("Test", None, "in_progress"))
        self.pr["draft"] = True
        result = self.run_gate()
        self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], ["pull request", "CI"])
        self.assertFalse(result["wait"])

    def test_conflict(self):
        self.pr["mergeable"] = False
        self.wait("GitHub reports a conflict", wait=False)

    def test_plan_pr_waits_on_the_renovate_list_too(self):
        """A plan's PR in a repository with renovate on: the same wait as a Renovate PR (the owner's decision of 2026-12-30)."""
        self.files[LIST_KEY] = RLIST.replace("mode: off", "mode: approve")
        self.pr.update({"user": {"login": "agent-rosie"}, "body": "Plan: mmalyska/agent-platform:docs/plans/p/plan.md\nTask: T03\n"})
        self.changed = [{"filename": "src/a.py"}]
        self.commits = [commit()]
        self.runs.append(check("Test", None, "in_progress"))
        result = self.assert_no("CI", "Test: still running")
        self.assertEqual((result["kind"], result["wait"]), ("plan", True))

    # G5
    def test_no_ruleset(self):
        self.rules = [{"type": "deletion"}]
        self.assert_no("ruleset", "does not ask for an approval")


MERGED = "mmm5555"
BEFORE = "image:\n  repository: redis\n  tag: 7.2.4\n"
AFTER = "image:\n  repository: redis\n  tag: 7.2.5\n"
VALUES = "deploy/redis/values.yaml"


def git_answers(commits):
    """GitHub's git data API for a few commits: {sha: ([parents], {path: text or (mode, text)})}."""
    out = {}
    for sha, (parents, files) in commits.items():
        entries = []
        for path, value in sorted(files.items()):
            mode, text = value if isinstance(value, tuple) else ("100644", value)
            blob = gate.blob_sha(text.encode())
            out[f"git/blobs/{blob}"] = {"encoding": "base64", "content": base64.b64encode(text.encode()).decode()}
            entries.append({"path": path, "mode": mode, "type": "blob", "sha": blob})
        entries.append({"path": "deploy", "mode": "040000", "type": "tree", "sha": "folder"})
        out[f"git/commits/{sha}"] = {"tree": {"sha": f"tree-{sha}"}, "parents": [{"sha": p} for p in parents]}
        out[f"git/trees/tree-{sha}"] = {"tree": entries, "truncated": False}
    return out


class RecoveryGateTest(Fakes):
    """A recovery PR of a Renovate merge: by agent-rosie, `Policy: renovate` and `Revert-of:`, whatever the plan mode."""
    def setUp(self):
        super().setUp()
        self.files[LIST_KEY] = RLIST
        self.files[POLICY_KEY] = POLICY
        self.pr.update({"title": "Revert mmalyska/app#5", "head": {"sha": "abc1234def", "ref": "revert/app-5"}, "mergeable": True,
                        "body": "merge-watch found a break.\n\nRevert-of: mmalyska/app#5\nPolicy: renovate\n"})
        self.changed = [{"filename": VALUES, "status": "modified"}]
        self.original = {"user": {"login": "bendo-bot[bot]"}, "merged_at": "2026-12-30T10:00:00Z",
                         "merge_commit_sha": MERGED, "merged_by": {"login": "agent-rosie"}}
        # main moved on after the merge (README), and the recovery commit sits on that.
        self.history(before={VALUES: BEFORE, "README.md": "old"}, merged={VALUES: AFTER, "README.md": "old"},
                     parent={VALUES: AFTER, "README.md": "new"}, head={VALUES: BEFORE, "README.md": "new"})

    def history(self, before, merged, parent, head, merge_parents=("before0",)):
        self.extra = git_answers({"before0": ([], before), MERGED: (list(merge_parents), merged),
                                  "parent1": ([MERGED], parent), "abc1234def": (["parent1"], head)})
        self.extra["pulls/5"] = self.original

    def test_exact_revert_passes_with_mode_off(self):
        result = self.assert_yes()
        self.assertEqual((result["kind"], result["mode"], result["renovate"], result["would_approve"]),
                         ("renovate-recovery", "off", "merge", False))
        self.assertEqual([c["check"] for c in result["checks"]],
                         ["repository", "pull request", "recovery", "commits", "revert", "CI", "ruleset"])

    def test_report_would_approve_but_may_not(self):
        """D6: only `merge` may approve a recovery. In `report` the verdict is no, and `would_approve` tells rudi to comment."""
        self.files[LIST_KEY] = RLIST.replace("renovate: merge", "renovate: report")
        result = self.assert_no("setting", "renovate report: a recovery PR is approved only in merge")
        self.assertTrue(result["would_approve"])
        self.assertFalse(result["wait"])
        out = io.StringIO()
        with mock.patch.object(gate, "gh", self.gh), mock.patch.object(sys, "argv", ["merge-gate", "mmalyska/app", "7"]), \
                contextlib.redirect_stdout(out):
            self.assertEqual(gate.main(), 1)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "merge-gate: may-not-approve (mmalyska/app#7, commit abc1234, renovate report, merging on)")
        self.assertTrue(lines[-1].startswith("- would-approve "), lines)
        # Another failure as well: no "Would approve".
        self.commits, self.pr["commits"] = [commit(), commit(sha="def5678abc")], 2
        result = self.run_gate()
        self.assertFalse(result["would_approve"])
        # Running checks in report still wait.
        self.setUp()
        self.files[LIST_KEY] = RLIST.replace("renovate: merge", "renovate: report")
        self.runs.append(check("Test", None, "in_progress"))
        result = self.run_gate()
        self.assertEqual((result["wait"], result["would_approve"]), (True, False))

    def test_renovate_off(self):
        self.files[LIST_KEY] = RLIST.replace("mode: off, renovate: merge", "mode: merge")
        self.assert_no("repository", "renovate off: send no review")

    def test_any_other_diff(self):
        for text in (BEFORE.replace("7.2.4", "7.2.3"), AFTER, BEFORE + "extra: 1\n"):
            with self.subTest(text):
                self.history(before={VALUES: BEFORE}, merged={VALUES: AFTER}, parent={VALUES: AFTER}, head={VALUES: text})
                self.assert_no("revert", f"{VALUES}: not as the revert of mmm5555 leaves it")
        self.history(before={VALUES: BEFORE}, merged={VALUES: AFTER}, parent={VALUES: AFTER},
                     head={VALUES: BEFORE, "deploy/other.yaml": "x"})
        self.assert_no("revert", "deploy/other.yaml: not changed by the merge")

    def test_repeated_version_lines(self):
        """rudi, review 1 of #80: Renovate moved service A from 1 to 2, B already had 2. Changing B to 1 is no revert."""
        before, after = "a:\n  tag: 1\nb:\n  tag: 2\n", "a:\n  tag: 2\nb:\n  tag: 2\n"
        self.history(before={VALUES: before}, merged={VALUES: after}, parent={VALUES: after},
                     head={VALUES: "a:\n  tag: 2\nb:\n  tag: 1\n"})
        self.assert_no("revert", f"{VALUES}: not as the revert")
        self.history(before={VALUES: before}, merged={VALUES: after}, parent={VALUES: after}, head={VALUES: before})
        self.assert_yes()

    def test_added_removed_and_mode(self):
        merged = {VALUES: ("100755", AFTER), "deploy/new.yaml": "n"}
        before = {VALUES: BEFORE, "deploy/gone.yaml": "g"}
        self.history(before=before, merged=merged, parent=merged, head=before)
        self.assert_yes()
        self.history(before=before, merged=merged, parent=merged, head={VALUES: ("100755", BEFORE), "deploy/gone.yaml": "g"})
        self.assert_no("revert", f"{VALUES}: not as the revert")
        self.history(before=before, merged=merged, parent=merged, head={**before, "deploy/new.yaml": "n"})
        self.assert_no("revert", "deploy/new.yaml: not as the revert")

    def test_file_changed_since_the_merge(self):
        """Another merge touched the same file after it: the three-way revert, as git computes it, or no."""
        top = "".join(f"line {i}\n" for i in range(10))
        before, after = top + BEFORE, top + AFTER
        moved = before.replace("line 0", "line zero")
        parent = after.replace("line 0", "line zero")
        self.history(before={VALUES: before}, merged={VALUES: after}, parent={VALUES: parent}, head={VALUES: moved})
        self.assert_yes()
        self.history(before={VALUES: before}, merged={VALUES: after}, parent={VALUES: parent}, head={VALUES: before})
        self.assert_no("revert", "not as the revert")
        conflict = after.replace("7.2.5", "7.2.6")
        self.history(before={VALUES: before}, merged={VALUES: after}, parent={VALUES: conflict}, head={VALUES: before})
        self.assert_no("revert", "does not apply cleanly")
        self.history(before={VALUES: before}, merged={VALUES: after}, parent={}, head={})
        self.assert_no("revert", "changed or removed since the merge as well")

    def test_fails_closed(self):
        self.extra[f"git/trees/tree-{MERGED}"]["truncated"] = True
        self.assert_error("cut off the tree")
        self.setUp()
        self.history(before={VALUES: BEFORE}, merged={VALUES: AFTER}, parent={VALUES: AFTER}, head={VALUES: BEFORE},
                     merge_parents=("before0", "other"))
        self.assert_no("revert", "has 2 parents")
        self.setUp()
        top = "".join(f"line {i}\n" for i in range(10))
        self.history(before={VALUES: top + BEFORE}, merged={VALUES: top + AFTER}, parent={VALUES: "x" + top + AFTER},
                     head={VALUES: "x" + top + BEFORE})
        blob = gate.blob_sha(("x" + top + AFTER).encode())
        self.extra[f"git/blobs/{blob}"]["content"] = base64.b64encode(b"tampered").decode()
        self.assert_error("does not match its name")
        self.assertEqual(gate.merge_file(b"a\n", b"a\n", b"b\n"), b"b\n")
        with mock.patch.dict("os.environ", {"PATH": ""}):  # no git: no result, never a guess
            self.assertIsNone(gate.merge_file(b"a\n", b"a\n", b"b\n"))

    def test_revert_of_a_pr_not_by_renovate(self):
        self.original["user"] = {"login": "agent-rosie"}
        self.assert_no("recovery", "mmalyska/app#5 is by agent-rosie, not by bendo-bot[bot]")

    def test_revert_of_a_pr_not_merged_by_rosie(self):
        self.original["merged_by"] = {"login": "mmalyska"}
        self.assert_no("recovery", "was merged by mmalyska, not by agent-rosie")

    def test_revert_of_a_pr_not_merged(self):
        self.original.update(merged_at=None, merge_commit_sha=None)
        result = self.run_gate()
        self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], ["recovery", "revert"])
        self.assertIn("is not merged", result["checks"][2]["detail"])

    def test_revert_of_another_repository(self):
        self.pr["body"] = "Revert-of: mmalyska/other#5\nPolicy: renovate\n"
        result = self.run_gate()
        self.assertEqual([c["check"] for c in result["checks"] if not c["ok"]], ["recovery", "revert"])
        self.assertIn("not a PR of mmalyska/app", result["checks"][2]["detail"])

    def test_lines_of_the_description(self):
        for body, text in (("Revert-of: mmalyska/app#5\nPolicy: renovate\nPolicy: renovate\n", "exactly one line `Policy: renovate`"),
                           ("Revert-of: mmalyska/app#5\nRevert-of: mmalyska/app#6\nPolicy: renovate\n", "exactly one line `Revert-of:"),
                           ("Revert-of: mmalyska/app#5\nPolicy: renovate\nPlan: mmalyska/agent-platform:docs/plans/p/plan.md\n",
                            "names a plan as well")):
            with self.subTest(text):
                self.pr["body"] = body
                result = self.run_gate()
                self.assertEqual(result["verdict"], "may-not-approve")
                self.assertIn(text, [c for c in result["checks"] if c["check"] == "recovery"][0]["detail"])

    def test_a_second_commit(self):
        self.commits, self.pr["commits"] = [commit(), commit(sha="def5678abc")], 2
        self.assert_no("commits", "2 commits, a recovery has exactly one")

    def test_commit_by_another_author(self):
        for bad, text in ((commit(login="bendo-bot[bot]"), "is by bendo-bot[bot]"), (commit(verified=False), "not verified")):
            with self.subTest(text):
                self.commits = [bad]
                self.assert_no("commits", text)

    def test_running_checks_wait(self):
        self.runs.append(check("Test", None, "in_progress"))
        self.assertTrue(self.assert_no("CI", "still running")["wait"])

    def test_without_policy_line_it_is_a_plan_pr(self):
        """Without `Policy: renovate` the PR is a plan's: in a repository with mode off it gets no review."""
        self.pr["body"] = "Revert-of: mmalyska/app#5\nPolicy: other\n"
        result = self.run_gate()
        self.assertEqual((result["kind"], result["checks"][0]["detail"]), ("plan", "not on the list, or off: send no review"))

    def test_hold_paths_for_merge_pr(self):
        self.files[LIST_KEY] = RLIST.replace("checks: [Lint]", "checks: [Lint], hold_paths: [deploy/**]")
        self.assertEqual(self.assert_yes()["merge"]["held"], [VALUES])


class BothOffTest(Fakes):
    """rudi, review 1 of #80: with mode and renovate both off, the kind is still found, and Renovate's kinds say `renovate off`."""
    def setUp(self):
        super().setUp()
        self.files[LIST_KEY] = RLIST.replace("mode: off, renovate: merge", "mode: off")

    def text(self):
        out = io.StringIO()
        with mock.patch.object(gate, "gh", self.gh), mock.patch.object(sys, "argv", ["merge-gate", "mmalyska/app", "7"]), \
                contextlib.redirect_stdout(out):
            self.assertEqual(gate.main(), 1)
        return out.getvalue().splitlines()

    def test_renovate_pr(self):
        self.pr.update({"user": {"login": "bendo-bot[bot]"}})
        result = self.run_gate()
        self.assertEqual((result["kind"], result["renovate"], result["verdict"]), ("renovate", "off", "may-not-approve"))
        self.assertEqual(result["checks"], [{"check": "repository", "ok": False, "detail": "renovate off: send no review"}])
        self.assertEqual(self.text(), ["merge-gate: may-not-approve (mmalyska/app#7, commit unknown, renovate off, merging on)",
                                       "- FAIL repository: renovate off: send no review"])

    def test_recovery_pr(self):
        self.pr["body"] = "Revert-of: mmalyska/app#5\nPolicy: renovate\n"
        result = self.run_gate()
        self.assertEqual((result["kind"], result["checks"][0]["detail"]), ("renovate-recovery", "renovate off: send no review"))
        self.assertIn("renovate off, merging on)", self.text()[0])

    def test_plan_pr_as_before(self):
        result = self.run_gate()
        self.assertEqual((result["kind"], result["checks"][0]["detail"]), ("plan", "not on the list, or off: send no review"))
        self.assertEqual(self.text(), ["merge-gate: may-not-approve (mmalyska/app#7, commit unknown, mode off, merging on)",
                                       "- FAIL repository: not on the list, or off: send no review"])

    def test_not_listed(self):
        self.pr.update({"user": {"login": "bendo-bot[bot]"}})
        result = self.run_gate(repo="mmalyska/unlisted")
        self.assertEqual((result["kind"], result["checks"][0]["detail"]), ("renovate", "renovate off: send no review"))


if __name__ == "__main__":
    unittest.main()
