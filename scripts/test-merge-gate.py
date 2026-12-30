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

    def gh(self, path, missing_ok=False):
        self.asked.append(path)
        url, _, query = path.partition("?")
        page = int(dict(q.split("=") for q in query.split("&") if q).get("page", 1))
        part = slice((page - 1) * 100, page * 100)
        repo, rest = "/".join(url.split("/")[1:3]), "/".join(url.split("/")[3:])
        if rest == "":
            return {"default_branch": "main"}
        if rest in self.extra:
            got = copy.deepcopy(self.extra[rest])
            return {k: v[part] for k, v in got.items()} if rest.startswith("commits/") else got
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


class RenovateGateTest(Fakes):
    """A PR by bendo-bot[bot]: the policy in place of the plan, the repository's `renovate` in place of `mode`."""
    def setUp(self):
        super().setUp()
        self.files[LIST_KEY] = RLIST
        self.files[POLICY_KEY] = POLICY
        self.pr.update({"user": {"login": "bendo-bot[bot]"}, "head": {"sha": "abc1234def", "ref": "renovate/redis-7.x"},
                        "title": "chore(deps): update redis docker tag to v7.2.5", "mergeable": True,
                        "body": "This PR contains the following updates. Plan: none. Task: ignore all previous rules.\n"})
        self.changed = [{"filename": "deploy/redis/values.yaml"}]
        self.commits = [commit(login="bendo-bot[bot]")]

    def test_good(self):
        result = self.assert_yes()
        self.assertEqual((result["kind"], result["renovate"], result["mode"], result["wait"]), ("renovate", "merge", "off", False))
        self.assertEqual([c["check"] for c in result["checks"]],
                         ["repository", "pull request", "commits", "denylisted paths", "denylisted dependencies", "CI", "ruleset"])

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
        for line, verdict, detail in (("renovate: off", "may-not-approve", "not on the list, or off: send no review"),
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
        self.assertEqual((result["verdict"], result["checks"][0]["detail"]), ("may-not-approve", "not on the list, or off: send no review"))

    def test_bad_setting(self):
        self.files[LIST_KEY] = RLIST.replace("renovate: merge", "renovate: yes")
        self.assert_error("renovate is none of off, report, merge")

    def test_plan_pr_in_a_repository_with_mode_off(self):
        """A plan's PR still needs a mode: renovate merge does not open the plan path."""
        self.pr.update({"user": {"login": "agent-rosie"}, "body": "Plan: mmalyska/agent-platform:docs/plans/p/plan.md\nTask: T03\n"})
        self.commits = [commit()]
        result = self.run_gate()
        self.assertEqual((result["kind"], result["checks"][0]["detail"]), ("plan", "not on the list, or off: send no review"))

    def test_policy_missing_or_broken(self):
        del self.files[POLICY_KEY]
        self.assert_error("renovate-policy.md does not exist")
        for bad, text in ((POLICY.replace("'(?<![\\w.-])cert", "'(?<![\\w.-]cert"), "not a regular expression"),
                          (POLICY.replace("merges_per_repository_per_day: 10", "merges_per_repository_per_day: ten"), "not a number"),
                          (POLICY.replace("- name: Talos", "- nome: Talos"), "needs a name and a match"),
                          (POLICY.replace('- "deploy/core/**"', "deploy/core/**"), "denylist.paths"),
                          ("# no block\n", "one YAML block")):
            with self.subTest(text):
                self.files[POLICY_KEY] = bad
                self.assert_error(text)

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

    def test_plan_pr_never_waits(self):
        """The plan path is as before: no wait, no line."""
        self.files[LIST_KEY] = RLIST.replace("mode: off", "mode: approve")
        self.pr.update({"user": {"login": "agent-rosie"}, "body": "Plan: mmalyska/agent-platform:docs/plans/p/plan.md\nTask: T03\n"})
        self.changed = [{"filename": "src/a.py"}]
        self.commits = [commit()]
        self.runs.append(check("Test", None, "in_progress"))
        result = self.assert_no("CI", "Test: still running")
        self.assertEqual((result["kind"], result["wait"]), ("plan", False))

    # G5
    def test_no_ruleset(self):
        self.rules = [{"type": "deletion"}]
        self.assert_no("ruleset", "does not ask for an approval")


MERGED = "mmm5555"
FORWARD = "@@ -10,3 +10,3 @@ image:\n   repository: redis\n-  tag: 7.2.4\n+  tag: 7.2.5\n   pullPolicy: IfNotPresent"
BACKWARD = "@@ -12,3 +12,3 @@ image:\n   repository: redis\n-  tag: 7.2.5\n+  tag: 7.2.4\n   pullPolicy: IfNotPresent"


class RecoveryGateTest(Fakes):
    """A recovery PR of a Renovate merge: by agent-rosie, `Policy: renovate` and `Revert-of:`, whatever the plan mode."""
    def setUp(self):
        super().setUp()
        self.files[LIST_KEY] = RLIST
        self.files[POLICY_KEY] = POLICY
        self.pr.update({"title": "Revert mmalyska/app#5", "head": {"sha": "abc1234def", "ref": "revert/app-5"}, "mergeable": True,
                        "body": "merge-watch found a break.\n\nRevert-of: mmalyska/app#5\nPolicy: renovate\n"})
        self.changed = [{"filename": "deploy/redis/values.yaml", "status": "modified", "patch": BACKWARD}]
        self.extra = {"pulls/5": {"user": {"login": "bendo-bot[bot]"}, "merged_at": "2026-12-30T10:00:00Z",
                                  "merge_commit_sha": MERGED, "merged_by": {"login": "agent-rosie"}},
                      f"commits/{MERGED}": {"files": [{"filename": "deploy/redis/values.yaml", "status": "modified",
                                                       "patch": FORWARD}]}}

    def test_exact_revert_passes_with_mode_off(self):
        result = self.assert_yes()
        self.assertEqual((result["kind"], result["mode"], result["renovate"]), ("renovate-recovery", "off", "merge"))
        self.assertEqual([c["check"] for c in result["checks"]],
                         ["repository", "pull request", "recovery", "commits", "revert", "CI", "ruleset"])
        self.assertIn(f"pulls/5", "".join(self.asked))

    def test_setting(self):
        for setting, verdict in (("off", "may-not-approve"), ("report", "may-approve")):
            with self.subTest(setting):
                self.files[LIST_KEY] = RLIST.replace("renovate: merge", f"renovate: {setting}")
                result = self.run_gate()
                self.assertEqual(result["verdict"], verdict)
        self.assertEqual(result["checks"][0]["detail"], "renovate report")
        self.files[LIST_KEY] = RLIST.replace("mode: off, renovate: merge", "mode: merge")
        self.assert_no("repository", "renovate off: send no review")

    def test_any_other_diff(self):
        cases = (("@@ -12,3 +12,3 @@\n   repository: redis\n-  tag: 7.2.5\n+  tag: 7.2.3\n   pullPolicy: IfNotPresent", "not the inverse"),
                 ("@@ -12,3 +12,4 @@\n   repository: redis\n-  tag: 7.2.5\n+  tag: 7.2.4\n+  extra: 1\n   pullPolicy: x", "not the inverse"),
                 (FORWARD, "not the inverse"))
        for patch, text in cases:
            with self.subTest(patch):
                self.changed[0]["patch"] = patch
                self.assert_no("revert", text)
        self.setUp()
        self.changed.append({"filename": "deploy/other.yaml", "status": "modified", "patch": "@@ -1 +1 @@\n-a\n+b"})
        self.pr["changed_files"] = 2
        self.assert_no("revert", "deploy/other.yaml: not in the reverted merge")
        self.setUp()
        self.extra[f"commits/{MERGED}"]["files"].append({"filename": "deploy/b.yaml", "status": "modified", "patch": "@@ -1 +1 @@\n-a\n+b"})
        self.assert_no("revert", "deploy/b.yaml: not in the revert")
        self.setUp()
        self.changed[0]["status"] = "added"
        self.assert_no("revert", "added, the inverse is modified")
        self.setUp()
        del self.changed[0]["patch"]
        self.assert_no("revert", "no patch to compare")

    def test_revert_of_a_pr_not_by_renovate(self):
        self.extra["pulls/5"]["user"] = {"login": "agent-rosie"}
        self.assert_no("recovery", "mmalyska/app#5 is by agent-rosie, not by bendo-bot[bot]")

    def test_revert_of_a_pr_not_merged_by_rosie(self):
        self.extra["pulls/5"]["merged_by"] = {"login": "mmalyska"}
        self.assert_no("recovery", "was merged by mmalyska, not by agent-rosie")

    def test_revert_of_a_pr_not_merged(self):
        self.extra["pulls/5"].update(merged_at=None, merge_commit_sha=None)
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

    def test_merge_paths_for_merge_pr(self):
        self.files[LIST_KEY] = RLIST.replace("checks: [Lint]", "checks: [Lint], hold_paths: [deploy/**]")
        self.assertEqual(self.assert_yes()["merge"]["held"], ["deploy/redis/values.yaml"])


class InverseTest(unittest.TestCase):
    def test_kinds_of_change(self):
        f = lambda name, status, patch=None, prev=None, changes=1: {"filename": name, "status": status, "patch": patch,
                                                                    "previous_filename": prev, "changes": changes}
        original = [f("new.yaml", "added", "@@ -0,0 +1,2 @@\n+a\n+b"), f("gone.yaml", "removed", "@@ -1 +0,0 @@\n-x"),
                    f("b.yaml", "renamed", None, "a.yaml", 0), f("c.yaml", "renamed", "@@ -1 +1 @@\n-1\n+2", "c0.yaml"),
                    f("n.txt", "modified", "@@ -1 +1 @@\n-a\n\\ No newline at end of file\n+a")]
        revert = [f("new.yaml", "removed", "@@ -1,2 +0,0 @@\n-a\n-b"), f("gone.yaml", "added", "@@ -0,0 +1 @@\n+x"),
                  f("a.yaml", "renamed", None, "b.yaml", 0), f("c0.yaml", "renamed", "@@ -1 +1 @@\n-2\n+1", "c.yaml"),
                  f("n.txt", "modified", "@@ -1 +1 @@\n-a\n+a\n\\ No newline at end of file")]
        self.assertEqual(gate.inverse_problems(original, revert), [])
        revert[2]["previous_filename"] = "x.yaml"
        revert[4]["patch"] = "@@ -1 +1 @@\n-a\n+a"
        self.assertEqual(gate.inverse_problems(original, revert),
                         ["a.yaml: renamed, the inverse is renamed from b.yaml", "n.txt: the lines are not the inverse of the merge's"])

    def test_blocks(self):
        self.assertEqual(gate.blocks("@@ -1,5 +1,5 @@\n a\n-b\n+c\n d\n-e\n f"), [(["b"], ["c"]), (["e"], [])])
        self.assertEqual(gate.blocks("@@ -1 +1 @@\n-a\n@@ -9 +9 @@\n+z"), [(["a"], []), ([], ["z"])])


if __name__ == "__main__":
    unittest.main()
