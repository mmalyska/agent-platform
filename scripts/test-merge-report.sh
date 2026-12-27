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
export FAKE="$tmp/fake" PATH="$tmp/bin:$PATH" MERGE_REPORT_REPOS="o/a o/b" NTFY_URL=http://ntfy NTFY_TOKEN=t
export MERGE_REPORT_TZ=Europe/Warsaw TZ=UTC
reset() { rm -rf "$FAKE"; mkdir -p "$FAKE"; }
# pr <n> <title> <mergedAt> <merger>
pr() { jq -nc --arg n "$1" --arg t "$2" --arg m "$3" --arg u "$4" \
  '{number: ($n|tonumber), title: $t, url: "https://github.com/x/pull/\($n)", mergedAt: $m, mergedBy: {login: $u}}'; }
expect() { # expect <name> <pattern> <count> <file>
  local n; n=$(grep -cE "$2" "$4" 2>/dev/null); n=${n:-0}
  if [ "$n" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: $n of '$2', wanted $3"; cat "$4" 2>/dev/null; failed=1; fi
}
run() { bash "$here/merge-report" "$@" >"$FAKE/out" 2>"$FAKE/err"; echo $? >"$FAKE/rc"; }

# 2026-12-27 in Warsaw (UTC+1) runs from 2026-12-26T23:00Z to 2026-12-27T23:00Z.
reset
echo "[$(pr 1 'T01: first' 2026-12-27T10:00:00Z agent-rosie), $(pr 2 'by the owner' 2026-12-27T11:00:00Z mmalyska),
  $(pr 3 'night, before the window' 2026-12-26T22:59:59Z agent-rosie), $(pr 4 'late, inside' 2026-12-27T22:59:59Z agent-rosie),
  $(pr 5 'after the window' 2026-12-27T23:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
echo "[$(pr 7 'T02: other repo' 2026-12-27T08:00:00Z agent-rosie)]" >"$FAKE/prs-o_b"
run --date 2026-12-27
expect "a day with merges: one push" "^ntfy Agents merged 3 PR" 1 "$FAKE/pushes"
expect "lists an agent merge" "o/a#1 T01: first https://github.com/x/pull/1" 1 "$FAKE/pushes"
expect "lists the other repository" "o/b#7 " 1 "$FAKE/pushes"
expect "the last minute of the day counts" "o/a#4 " 1 "$FAKE/pushes"
expect "the owner's merge does not count" "o/a#2 " 0 "$FAKE/pushes"
expect "before the window does not count" "o/a#3 " 0 "$FAKE/pushes"
expect "the next day does not count" "o/a#5 " 0 "$FAKE/pushes"
expect "exit 0" "^0$" 1 "$FAKE/rc"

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

reset
echo "[$(pr 1 'T01' 2026-12-27T10:00:00Z agent-rosie)]" >"$FAKE/prs-o_a"
run --date 2026-12-27 --dry-run
expect "dry run: prints, sends nothing" "." 0 "$FAKE/pushes"
expect "dry run: the summary is printed" "o/a#1 T01" 1 "$FAKE/out"
run --date nonsense
expect "a bad date: exit 2" "^2$" 1 "$FAKE/rc"
exit "$failed"
