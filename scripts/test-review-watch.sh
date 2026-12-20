#!/usr/bin/env bash
# Tests for review-watch with fake paseo, gh, Hub and ntfy. Run: bash scripts/test-review-watch.sh
set -u
here=$(cd "$(dirname "$0")" && pwd); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; failed=0
fake="$tmp/fake"; mkdir -p "$tmp/bin" "$fake"

# paseo: `hub status` prints $fake/status (exit 1 if it is "FAIL"); `ls` prints $fake/ls (exit 1 if "FAIL").
cat >"$tmp/bin/paseo" <<'EOF'
#!/usr/bin/env bash
f="$FAKE/status"; [ "$1" = ls ] && f="$FAKE/ls"
[ "$(cat "$f")" = FAIL ] && { echo "connection refused" >&2; exit 1; }
cat "$f"
EOF
# gh: prints $fake/prs (exit 1 if "FAIL"); records the search string.
cat >"$tmp/bin/gh" <<'EOF'
#!/usr/bin/env bash
for a in "$@"; do case "$a" in q=*) echo "${a#q=}" >"$FAKE/search" ;; esac; done
[ "$(cat "$FAKE/prs")" = FAIL ] && exit 1
cat "$FAKE/prs"
EOF
# curl: Hub (URL of the webhook) answers $fake/hub-code; ntfy answers 200. Each call is one line in $fake/calls.
cat >"$tmp/bin/curl" <<'EOF'
#!/usr/bin/env bash
url=""; key=""; title=""; prev=""
for a in "$@"; do
  case "$prev:$a" in -H:Idempotency-Key:*) key="${a#Idempotency-Key: }" ;; -H:Title:*) title="${a#Title: }" ;; --data-binary:*) ;;
    *:http://*) url="$a" ;; esac; prev="$a"
done
if [ "$url" = "$REVIEW_WEBHOOK_URL" ]; then echo "hub $key" >>"$FAKE/calls"; printf '%s' "$(cat "$FAKE/hub-code")"
else echo "ntfy $title" >>"$FAKE/calls"; printf 200; fi
EOF
chmod +x "$tmp/bin/"*

connected='[{"state":"connected","daemonId":"d1","hub":"http://hub","permissions":"hub.execute, hub.read","connectedAt":"x","error":null}]'
idle='[{"id":"a1","status":"idle"}]'
running='[{"id":"a1","status":"idle"},{"id":"a2","status":"running"}]'
# pr <repo#n> <sha> <author> [reviewed sha] [draft]: one pull request as GitHub's search returns it
pr() {
  jq -nc --arg k "$1" --arg s "$2" --arg a "$3" --arg r "${4:-}" --argjson d "${5:-false}" '{
    number: ($k | split("#")[1] | tonumber), isDraft: $d, headRefOid: $s, author: {login: $a},
    repository: {nameWithOwner: ($k | split("#")[0])},
    reviews: {nodes: (if $r == "" then [] else [{state: "APPROVED", commit: {oid: $r}}] end)}}'
}
prs() { jq -nc --argjson n "$(printf '%s\n' "$@" | jq -s .)" '{data: {search: {nodes: $n}}}' >"$fake/prs"; }

reset() {
  rm -rf "$fake"; mkdir -p "$fake" "$tmp/home"; rm -f "$tmp/home/state.json"; : >"$fake/calls"
  echo "$connected" >"$fake/status"; echo "$idle" >"$fake/ls"; echo 202 >"$fake/hub-code"; prs
}
# at <seconds> [VAR=value...]: one round of review-watch at that time
at() {
  local t=$1; shift
  env -i PATH="$tmp/bin:$PATH" HOME="$tmp/home" FAKE="$fake" REVIEW_WATCH_NOW="$((1000000 + t))" \
    REVIEW_WATCH_STATE="$tmp/home/state.json" REVIEW_WATCH_REPOS="o/a o/b" \
    REVIEW_WEBHOOK_URL=http://hub.internal/webhooks/wh_x REVIEW_WEBHOOK_SECRET=s \
    NTFY_URL=http://ntfy.example.org/t NTFY_TOKEN=t "$@" "$here/review-watch" --once >"$fake/out" 2>>"$fake/log" || {
    echo "  review-watch failed"; failed=1; }
  [ -s "$fake/out" ] && { echo "  review-watch wrote to stdout"; failed=1; }
}
count() { grep -c "$1" "$fake/calls" || true; }
expect() { # expect <name> <pattern> <count>
  local got; got=$(count "$2")
  if [ "$got" -eq "$3" ]; then echo "PASS $1"; else echo "FAIL $1: $got calls matching '$2', want $3"; cat "$fake/log"; failed=1; fi
}

# --- The daemon ---
reset; at 0; at 300
expect "connected: no push" "^ntfy" 0
reset; echo '[{"state":"revoked","permissions":"","error":"403"}]' >"$fake/status"; at 0
expect "revoked once: no push yet" "^ntfy" 0
at 300; at 600; at 900
expect "revoked: one push after two misses, no more" "^ntfy rudi: reviewer not available" 1
echo "$connected" >"$fake/status"; at 1200; at 1500
expect "connected again: one push" "^ntfy rudi: reviewer back" 1
reset; echo '[{"state":"connected","permissions":"hub.read","error":null}]' >"$fake/status"; at 0; at 300
expect "hub.execute missing: push" "^ntfy rudi: reviewer not available" 1
reset; echo '[{"state":"connected","permissions":["hub.read","hub.execute"]}]' >"$fake/status"; at 0; at 300
expect "permissions as a list: no push" "^ntfy" 0
reset; echo FAIL >"$fake/status"; at 0; at 300
expect "paseo fails: push" "^ntfy rudi: reviewer not available" 1
reset; echo '[{"state":"revoked"}]' >"$fake/status"; at 0; echo "$connected" >"$fake/status"; at 300
echo '[{"state":"revoked"}]' >"$fake/status"; at 600
expect "a miss between good rounds: no push" "^ntfy" 0

# --- Missing reviews ---
reset; prs "$(pr o/a#1 aaa1111 agent-rosie aaa1111)" "$(pr o/b#2 bbb2222 mmalyska bbb2222)"
at 0; at 700; at 1600; at 2500
expect "reviewed: nothing" "." 0
if grep -q 'repo:o/a repo:o/b author:agent-rosie author:mmalyska' "$fake/search" && grep -q 'draft:false' "$fake/search"; then
  echo "PASS search names the repositories, the authors, no drafts"; else echo "FAIL search: $(cat "$fake/search")"; failed=1; fi

reset; prs "$(pr o/a#3 ccc3333 agent-rosie)"
at 0; at 300
expect "missing, under 10 minutes: waits" "^hub" 0
at 600
expect "after 10 minutes: first start" "^hub review-o.a-3-ccc3333-1$" 1
at 900; at 1200
expect "before 25 minutes: no second start" "^hub" 1
at 1500
expect "after 25 minutes: second start" "^hub review-o.a-3-ccc3333-2$" 1
at 1800; at 2100
expect "never more than two starts" "^hub" 2
at 2400
expect "after 40 minutes: one push that names the PR" "^ntfy rudi: no review of o/a#3" 1
at 2700; at 3000; at 6000
expect "after the push: nothing more" "." 3

reset; prs "$(pr o/a#4 ddd4444 mmalyska)"; echo "$running" >"$fake/ls"
at 0; at 600; at 900
expect "a review runs: no start" "^hub" 0
echo "$idle" >"$fake/ls"; at 1200
expect "the review ended: start" "^hub review-o.a-4-ddd4444-1$" 1
reset; prs "$(pr o/a#4 ddd4444 mmalyska)"; echo FAIL >"$fake/ls"; at 0; at 600
expect "paseo ls fails: no start" "^hub" 0

reset; prs "$(pr o/a#5 eee5555 agent-rosie "" true)" "$(pr o/b#6 fff6666 bendo-bot)"
at 0; at 600; at 1500; at 2400
expect "draft and other author: ignored" "." 0

reset; prs "$(pr o/a#7 old7777 agent-rosie)"; at 0; at 600
prs "$(pr o/a#7 new7777 agent-rosie)"; at 900; at 1200
expect "new commit: waits again" "^hub" 1
at 1500
expect "new commit: its own first start" "^hub review-o.a-7-new7777-1$" 1
prs "$(pr o/a#7 new7777 agent-rosie new7777)"; at 2400; at 4000
expect "reviewed at last: no push" "^ntfy" 0

reset; prs "$(pr o/a#8 ggg8888 agent-rosie)"; echo 409 >"$fake/hub-code"
at 0; at 600; at 900; at 1200
expect "Hub 409: retried each round" "^hub review-o.a-8-ggg8888-1$" 3
echo 202 >"$fake/hub-code"; at 1500; at 1800; at 2100
expect "Hub back: start 2 not before 15 minutes after start 1" "^hub review-o.a-8-ggg8888-2$" 0
at 2400
expect "start 2 15 minutes after start 1, not the push" "^hub review-o.a-8-ggg8888-2$" 1
expect "no push in the round of a start" "^ntfy" 0
at 3000; at 3300
expect "push 15 minutes after start 2" "^ntfy rudi: no review of o/a#8" 1
reset; prs "$(pr o/a#9 hhh9999 agent-rosie)"; echo 000 >"$fake/hub-code"
at 0; at 600; at 1500; at 2400
expect "Hub unreachable: push names the error" "^ntfy rudi: no review of o/a#9" 1
if grep -q "Hub answered 000" "$fake/log"; then echo "PASS the push names Hub's answer"; else echo "FAIL push text"; cat "$fake/log"; failed=1; fi

reset; prs "$(pr o/a#10 iii1010 agent-rosie)"; at 0; at 600
rm "$tmp/home/state.json"; at 700; at 1300
expect "state lost: the same key again, so Hub starts nothing new" "^hub review-o.a-10-iii1010-1$" 2

reset; prs "$(pr o/a#11 jjj1111 agent-rosie)"; at 0; echo FAIL >"$fake/prs"; at 600
expect "GitHub fails: nothing" "^hub" 0
prs; at 900
if jq -e '.prs == {}' "$tmp/home/state.json" >/dev/null; then echo "PASS closed PR forgotten"; else echo "FAIL state: $(cat "$tmp/home/state.json")"; failed=1; fi

reset; prs "$(pr o/a#12 kkk1212 agent-rosie)"; at 0 NTFY_URL=; at 2400 NTFY_URL=
expect "no ntfy: no call, log only" "^ntfy" 0

exit "$failed"
