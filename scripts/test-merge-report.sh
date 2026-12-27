#!/usr/bin/env bash
# Tests for merge-report with fake gh and curl. Run: bash scripts/test-merge-report.sh
set -u
here=$(cd "$(dirname "$0")" && pwd); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; failed=0
mkdir -p "$tmp/bin"
cat >"$tmp/bin/gh" <<'EOF2'
#!/usr/bin/env bash
repo=""; prev=""
for a in "$@"; do [ "$prev" = --repo ] && repo="$a"; prev="$a"; done
echo "gh $*" >>"$FAKE/gh-calls"
if [ "$1" = api ]; then
  [ -f "$FAKE/list" ] || { echo "HTTP 404" >&2; exit 1; }
  jq -nc --rawfile c "$FAKE/list" '{encoding: "base64", content: ($c | @base64)}'; exit 0
fi
f="$FAKE/prs-${repo//\//_}"
[ -f "$f" ] || { echo "[]"; exit 0; }
[ "$(cat "$f")" = FAIL ] && { echo "boom" >&2; exit 1; }
cat "$f"
EOF2
cat >"$tmp/bin/curl" <<'EOF2'
#!/usr/bin/env bash
t=""; b=""; prev=""
for a in "$@"; do case "$prev:$a" in -H:Title:*) t="${a#Title: }" ;; --data-binary:*) b="$a" ;; esac; prev="$a"; done
printf 'ntfy %s\n%s\n' "$t" "$b" >>"$FAKE/pushes"; printf 200
EOF2
chmod +x "$tmp/bin/"*
export FAKE="$tmp/fake" PATH="$tmp/bin:$PATH" NTFY_URL=http://ntfy NTFY_TOKEN=t
export MERGE_REPORT_TZ=Europe/Warsaw TZ=UTC
reset() { rm -rf "$FAKE"; mkdir -p "$FAKE"
  printf '%s\n' 'merging: on' 'repositories:' '  o/a:' '    mode: merge' '  o/b:' '    mode: merge' '  o/c:' '    mode: approve' >"$FAKE/list"; }
# pr <n> <title> <mergedAt> <merger>
pr() { jq -nc --arg n "$1" --arg t "$2" --arg m "$3" --arg u "$4" \
  '{number: ($n|tonumber), title: $t, url: "https://github.com/x/pull/\($n)", mergedAt: $m, mergedBy: {login: $u}}'; }
expect() { # expect <name> <pattern> <count> <file>
  local n; n=$(grep -cE "$2" "$4" 2>/dev/null); n=${n:-0}
  if [ "$n" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: $n of '$2', wanted $3"; cat "$4" 2>/dev/null; failed=1; fi
}
run() { bash "$here/merge-report" "$@" >"$FAKE/out" 2>"$FAKE/err"; echo $? >"$FAKE/rc"; }

# The window of 2026-12-27 in Warsaw (UTC+1) runs from 2026-12-26T19:00Z to 2026-12-27T19:00Z.
reset
echo "[$(pr 1 'T01: first' 2026-12-27T10:00:00Z agent-rosie), $(pr 2 'by the owner' 2026-12-27T11:00:00Z mmalyska),
  $(pr 3 'before the window' 2026-12-26T18:59:59Z agent-rosie), $(pr 4 'last second, inside' 2026-12-27T18:59:59Z agent-rosie),
  $(pr 5 'after the window' 2026-12-27T19:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
echo "[$(pr 7 'T02: other repo' 2026-12-27T08:00:00Z agent-rosie)]" >"$FAKE/prs-o_b"
echo "[$(pr 9 'not a merge repository' 2026-12-27T08:00:00Z agent-rosie)]" >"$FAKE/prs-o_c"
run --date 2026-12-27
expect "a day with merges: one push" "^ntfy Agents merged 3 PR" 1 "$FAKE/pushes"
expect "lists an agent merge" "o/a#1 T01: first https://github.com/x/pull/1" 1 "$FAKE/pushes"
expect "lists the other repository" "o/b#7 " 1 "$FAKE/pushes"
expect "the last second of the window counts" "o/a#4 " 1 "$FAKE/pushes"
expect "the owner's merge does not count" "o/a#2 " 0 "$FAKE/pushes"
expect "before the window does not count" "o/a#3 " 0 "$FAKE/pushes"
expect "the cutoff itself belongs to the next window" "o/a#5 " 0 "$FAKE/pushes"
expect "a repository not in mode merge is not read" "o/c" 0 "$FAKE/gh-calls"
expect "the order is the order of the merge, across repositories" "^o/b#7 .*" 1 <(grep -m1 '^o/' "$FAKE/pushes")
expect "exit 0" "^0$" 1 "$FAKE/rc"

# Adding a repository to the list is enough.
reset; printf '%s\n' '  o/d:' '    mode: merge' >>"$FAKE/list"
echo "[$(pr 11 'new repository' 2026-12-27T09:00:00Z agent-rosie)]" >"$FAKE/prs-o_d"
run --date 2026-12-27
expect "a repository added to the list is reported" "o/d#11 " 1 "$FAKE/pushes"

# Two successive scheduled runs: an evening merge is reported exactly once.
reset
echo "[$(pr 1 'afternoon' 2026-12-27T14:00:00Z agent-rosie), $(pr 2 'evening, 21:00 Warsaw' 2026-12-27T20:00:00Z agent-rosie),
  $(pr 3 'next day' 2026-12-28T12:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
export MERGE_REPORT_NOW; MERGE_REPORT_NOW=$(date -d 2026-12-27T19:00:05Z +%s); run
MERGE_REPORT_NOW=$(date -d 2026-12-28T19:00:05Z +%s); run
expect "scheduled runs: two pushes" "^ntfy " 2 "$FAKE/pushes"
expect "scheduled runs: the afternoon merge once" "o/a#1 " 1 "$FAKE/pushes"
expect "scheduled runs: the evening merge once" "o/a#2 " 1 "$FAKE/pushes"
expect "scheduled runs: the next day's merge once" "o/a#3 " 1 "$FAKE/pushes"
echo "[$(pr 8 'the day before' 2026-12-26T10:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
MERGE_REPORT_NOW=$(date -d 2026-12-27T18:00:00Z +%s); run --dry-run
expect "before 20:00 the window of the day before is reported" "^Agents merged .* up to 2026-12-26 20:00" 1 "$FAKE/out"
unset MERGE_REPORT_NOW

reset
echo "[$(pr 2 'by the owner' 2026-12-27T11:00:00Z mmalyska)]" >"$FAKE/prs-o_a"
run --date 2026-12-27
expect "a day without agent merges: no push" "." 0 "$FAKE/pushes"
expect "a day without agent merges: prints nothing" "." 0 "$FAKE/out"
expect "a day without agent merges: exit 0" "^0$" 1 "$FAKE/rc"

reset
echo "[$(pr 1 'T01' 2026-12-27T10:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"; echo FAIL >"$FAKE/prs-o_b"
run --date 2026-12-27
expect "one repository fails: the other is still reported" "^ntfy Agents merged 1 PR" 1 "$FAKE/pushes"
expect "one repository fails: exit 1" "^1$" 1 "$FAKE/rc"

# The list as it is before T01: no `merging:` line, and no repository in mode merge. A valid empty selection.
reset
printf '%s\n' '# comment' 'repositories:' '  o/a:' '    mode: report' '    checks: ["Lint"]' '  o/c:' '    mode: approve' >"$FAKE/list"
echo "[$(pr 1 'T01' 2026-12-27T10:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
run --date 2026-12-27
expect "no repository in mode merge: no PR query" "^gh pr " 0 "$FAKE/gh-calls"
expect "no repository in mode merge: no push" "." 0 "$FAKE/pushes"
expect "no repository in mode merge: prints nothing" "." 0 "$FAKE/out"
expect "no repository in mode merge: no error" "." 0 "$FAKE/err"
expect "no repository in mode merge: exit 0" "^0$" 1 "$FAKE/rc"
printf '%s\n' 'merging: off' 'repositories:' '  o/c:' '    mode: approve' >"$FAKE/list"
run --date 2026-12-27
expect "merging off, none in mode merge: exit 0, silent" "^0$" 1 "$FAKE/rc"
expect "merging off, none in mode merge: no error" "." 0 "$FAKE/err"

# Without `merging:`, a repository in mode merge is still read.
reset; printf '%s\n' 'repositories:' '  o/a:' '    mode: merge' >"$FAKE/list"
echo "[$(pr 1 'T01' 2026-12-27T10:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
run --date 2026-12-27
expect "a list without merging: still reported" "o/a#1 " 1 "$FAKE/pushes"

reset; rm "$FAKE/list"
run --date 2026-12-27
expect "the list cannot be read: exit 1" "^1$" 1 "$FAKE/rc"
expect "the list cannot be read: an error" "cannot read" 1 "$FAKE/err"
expect "the list cannot be read: no PR query, no push" "^gh pr |." 0 <(cat "$FAKE/pushes" 2>/dev/null; grep '^gh pr ' "$FAKE/gh-calls")
for bad in 'repositories: [' 'just text' 'other: 1' 'repositories: [o/a]' ''; do
  reset; printf '%s\n' "$bad" >"$FAKE/list"
  run --date 2026-12-27
  expect "an unusable list ('$bad'): exit 1" "^1$" 1 "$FAKE/rc"
  expect "an unusable list ('$bad'): no PR query" "^gh pr " 0 "$FAKE/gh-calls"
done

reset
jq -nc '[range(0;1000) | {number: ., title: "t", url: "u", mergedAt: "2026-12-27T10:00:00Z", mergedBy: {login: "agent-rosie"}}]' >"$FAKE/prs-o_a"
run --date 2026-12-27
expect "a full page: reported as incomplete, exit 1" "^1$" 1 "$FAKE/rc"

reset
echo "[$(pr 1 'T01' 2026-12-27T10:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
run --date 2026-12-27 --dry-run
expect "dry run: prints, sends nothing" "." 0 "$FAKE/pushes"
expect "dry run: the summary is printed" "o/a#1 T01" 1 "$FAKE/out"
expect "the search is bounded to the window" "merged:2026-12-25\.\.2026-12-28" 2 "$FAKE/gh-calls"
timeout 5 bash "$here/merge-report" --date >/dev/null 2>&1; rc=$?
if [ "$rc" = 2 ]; then echo "PASS a missing --date value: exit 2 at once"; else echo "FAIL a missing --date value: exit $rc"; failed=1; fi
run --date nonsense
expect "a bad date: exit 2" "^2$" 1 "$FAKE/rc"
exit "$failed"
