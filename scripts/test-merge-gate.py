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


class GateTest(unittest.TestCase):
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

    def gh(self, path, missing_ok=False):
        self.asked.append(path)
        url, _, query = path.partition("?")
        page = int(dict(q.split("=") for q in query.split("&") if q).get("page", 1))
        part = slice((page - 1) * 100, page * 100)
        repo, rest = "/".join(url.split("/")[1:3]), "/".join(url.split("/")[3:])
        if rest == "":
            return {"default_branch": "main"}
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

    def assert_yes(self):
        result = self.run_gate()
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


if __name__ == "__main__":
    unittest.main()
