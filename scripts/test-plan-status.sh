#!/usr/bin/env bash
# Tests for plan-status. Run: bash scripts/test-plan-status.sh
set -u
here=$(cd "$(dirname "$0")" && pwd); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; failed=0
expect() { # expect <name> <got> <want>
  if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: got '$2', want '$3'"; failed=1; fi
}
mkdir -p "$tmp/plans/a" "$tmp/plans/b/stage-2" "$tmp/plans/c"
printf -- '- [x] T01 One\n- [ ] T02 Two\n- [x] H01 Three\n\n- Status: planned\n' >"$tmp/plans/a/tasks.md"
printf -- '- [ ] T01 One\n' >"$tmp/plans/b/stage-2/tasks.md"
printf '# Tasks\n\nNothing yet.\n' >"$tmp/plans/c/tasks.md"
printf -- '- [ ] not a task list\n' >"$tmp/plans/a/plan.md"
out=$(cd "$tmp" && "$here/plan-status" plans)
expect "finished and open tasks" "$(sed -n 1p <<<"$out")" "plans/a/tasks.md 2 3"
expect "a subfolder" "$(sed -n 2p <<<"$out")" "plans/b/stage-2/tasks.md 0 1"
expect "a file without any task" "$(wc -l <<<"$out")" 2
(cd "$tmp" && "$here/plan-status" missing 2>/dev/null); expect "a folder that does not exist" "$?" 1
exit "$failed"
