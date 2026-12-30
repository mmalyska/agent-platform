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
# gh: `api graphql` prints $fake/prs and records the search string. `api repos/.../issues/<n>/comments` prints
# $fake/issue-comments, `.../pulls/<n>/comments` $fake/thread-comments: one JSON array per page, as `--paginate` does, "[]"
# without the file. Exit 1 if the file is "FAIL". REST calls are recorded in $fake/gh-calls.
# The checks of a commit: a query with `oid=<sha>` prints $fake/checks-<sha> (one JSON document per page; "FAIL": exit 1),
# a commit without any check without it; each sha is recorded in $fake/check-calls.
# Renovate: `api repos/<list repo>/contents/<path>` prints $fake/list as GitHub does (base64), exit 1 without it; a search
# for author:app/bendo-bot prints $fake/renovate ("FAIL": exit 1) and records the search string in $fake/renovate-search.
cat >"$tmp/bin/gh" <<'EOF'
#!/usr/bin/env bash
f="$FAKE/prs"
for a in "$@"; do case "$a" in
  q=*author:app/bendo-bot*) echo "${a#q=}" >>"$FAKE/renovate-search"; f="$FAKE/renovate" ;;
  query=*statusCheckRollup*) f="$FAKE/checks-default" ;;
  oid=*) echo "${a#oid=}" >>"$FAKE/check-calls"; f="$FAKE/checks-${a#oid=}"
    [ -f "$f" ] || { echo '{"data": {"repository": {"object": {"statusCheckRollup": null}}}}'; exit 0; } ;;
  q=*) echo "${a#q=}" >"$FAKE/search" ;;
  repos/*/contents/*) echo "$a" >>"$FAKE/list-calls"; [ -f "$FAKE/list" ] || exit 1
    jq -nc --arg c "$(base64 -w0 <"$FAKE/list")" '{encoding: "base64", content: $c}'; exit 0 ;;
  repos/*/issues/*/comments*) f="$FAKE/issue-comments"; echo "$*" >>"$FAKE/gh-calls" ;;
  repos/*/pulls/*/comments*) f="$FAKE/thread-comments"; echo "$*" >>"$FAKE/gh-calls" ;; esac; done
[ -f "$f" ] || { echo "[]"; exit 0; }
[ "$(cat "$f")" = FAIL ] && exit 1
cat "$f"
EOF
# curl: Hub (URL of the webhook) answers $fake/hub-code and records the body in $fake/bodies; ntfy answers 200. Each call is
# one line in $fake/calls.
cat >"$tmp/bin/curl" <<'EOF'
#!/usr/bin/env bash
url=""; key=""; title=""; body=""; prev=""
for a in "$@"; do
  case "$prev:$a" in -H:Idempotency-Key:*) key="${a#Idempotency-Key: }" ;; -H:Title:*) title="${a#Title: }" ;;
    --data-binary:*) body="$a" ;; *:http://*) url="$a" ;; esac; prev="$a"
done
if [ "$url" = "$REVIEW_WEBHOOK_URL" ]; then echo "hub $key" >>"$FAKE/calls"; echo "$body" >>"$FAKE/bodies"; printf '%s' "$(cat "$FAKE/hub-code")"
else echo "ntfy $title" >>"$FAKE/calls"; printf 200; fi
EOF
# merge-gate: prints $fake/gate; records each call.
cat >"$tmp/bin/merge-gate" <<'EOF'
#!/usr/bin/env bash
echo "gate $*" >>"$FAKE/calls"; cat "$FAKE/gate"
EOF
chmod +x "$tmp/bin/"*

connected='[{"state":"connected","daemonId":"d1","hub":"http://hub","permissions":"hub.execute, hub.read","connectedAt":"x","error":null}]'
idle='[{"id":"a1","status":"idle"}]'
running='[{"id":"a1","status":"idle"},{"id":"a2","status":"running"}]'
# pr <repo#n> <sha> <author> [reviewed sha] [draft] [state]: one pull request as GitHub's search returns it
pr() {
  jq -nc --arg k "$1" --arg s "$2" --arg a "$3" --arg r "${4:-}" --argjson d "${5:-false}" --arg t "${6:-COMMENTED}" '{
    number: ($k | split("#")[1] | tonumber), isDraft: $d, headRefOid: $s, author: {login: $a},
    repository: {nameWithOwner: ($k | split("#")[0])},
    reviews: {nodes: (if $r == "" then [] else [{state: $t, commit: {oid: $r}}] end)}}'
}
prs() { jq -nc --argjson n "$(printf '%s\n' "$@" | jq -s .)" '{data: {search: {nodes: $n}}}' >"$fake/prs"; }

reset() {
  rm -rf "$fake"; mkdir -p "$fake" "$tmp/home"; rm -f "$tmp/home/state.json"; : >"$fake/calls"; : >"$fake/bodies"; : >"$fake/gh-calls"
  echo "$connected" >"$fake/status"; echo "$idle" >"$fake/ls"; echo 202 >"$fake/hub-code"; prs
}
# at <seconds> [VAR=value...]: one round of review-watch at that time
at() {
  local t=$1; shift
  env -i PATH="$tmp/bin:$PATH" HOME="$tmp/home" FAKE="$fake" REVIEW_WATCH_NOW="$((1000000 + t))" \
    REVIEW_WATCH_STATE="$tmp/home/state.json" REVIEW_WATCH_REPOS="o/a o/b" REVIEW_WATCH_TIMES="600 900 2400" \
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

# The loop starts with a miss left over from before a restart, and the daemon is not up yet.
reset; echo FAIL >"$fake/status"; echo '{"daemon": {"misses": 1, "alerted": false}}' >"$tmp/home/state.json"
timeout 2 env -i PATH="$tmp/bin:$PATH" HOME="$tmp/home" FAKE="$fake" REVIEW_WATCH_STATE="$tmp/home/state.json" REVIEW_WATCH_REPOS=o/a \
  REVIEW_WEBHOOK_URL=http://hub.internal/x NTFY_URL=http://ntfy.example.org/t NTFY_TOKEN=t "$here/review-watch" 2>>"$fake/log"
expect "restart with an old miss: no push in the first round" "^ntfy" 0
if [ "$(jq .daemon.misses "$tmp/home/state.json")" = 1 ]; then echo "PASS restart: the miss counts from one again"; else echo "FAIL misses"; failed=1; fi

# --- Missing reviews, with the times 10, 15 and 40 minutes ---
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

# --- The default times, and the push while a review runs ---
d=REVIEW_WATCH_TIMES=
reset; prs "$(pr o/a#13 lll1313 agent-rosie)"
at 0 $d; at 299 $d
expect "default: waits under 5 minutes" "^hub" 0
at 300 $d; at 899 $d
expect "default: start 1 after 5 minutes" "^hub" 1
at 900 $d
expect "default: start 2 10 minutes later" "^hub review-o.a-13-lll1313-2$" 1
at 1200 $d; at 1499 $d
expect "default: no push within 10 minutes of a start" "^ntfy" 0
at 1500 $d
expect "default: push" "^ntfy rudi: no review of o/a#13" 1

reset; prs "$(pr o/a#14 mmm1414 agent-rosie)"; echo "$running" >"$fake/ls"
at 0 $d; at 1200 $d; at 3599 $d
expect "a long review runs: no push" "." 0
at 3600 $d
expect "after an hour the push does not wait any more" "^ntfy rudi: no review of o/a#14" 1

for bad in "300 600" "300 600 x" "1 2 3 4"; do
  if REVIEW_WATCH_REPOS=o/a REVIEW_WATCH_TIMES="$bad" "$here/review-watch" --once 2>/dev/null; then echo "FAIL times '$bad' accepted"; failed=1
  else echo "PASS times '$bad' refused"; fi
done

# --- Replies after a review that wants changes ---
# rpr <repo#n> <sha> <review state> <review body> <review time> [comments JSON] [thread comments JSON]: a reviewed PR; the
# comments on it and in its review threads go to the fake REST lists
rpr() {
  echo "${6:-[]}" >"$fake/issue-comments"; echo "${7:-[]}" >"$fake/thread-comments"
  jq -nc --arg k "$1" --arg s "$2" --arg t "$3" --arg b "$4" --arg at "$5" '{
    number: ($k | split("#")[1] | tonumber), isDraft: false, headRefOid: $s, author: {login: "agent-rosie"},
    repository: {nameWithOwner: ($k | split("#")[0])},
    reviews: {nodes: [{state: $t, submittedAt: $at, body: $b, commit: {oid: $s}}]}}'
}
# cm <id> <login> <type> <time>: one comment as GitHub's REST API returns it
cm() { jq -nc --argjson i "$1" --arg l "$2" --arg k "$3" --arg t "$4" '{id: $i, created_at: $t, user: {login: $l, type: $k}}'; }
wrc="Would request changes (review 1 of 3)"; t0=2026-12-21T22:05:01Z; t1=2026-12-22T09:53:39Z; t2=2026-12-22T10:10:00Z
reply_case() { # reply_case <name> <comments JSON> [thread comments JSON] [state] [body]: expects one start after 10 minutes, or none
  reset; prs "$(rpr o/a#30 rrr3030 "${4:-COMMENTED}" "${5:-$wrc}" "$t0" "$2" "${3:-[]}")"; at 0; at 600
}
reply_case x "[$(cm 101 mmalyska User "$t1")]"
expect "reply by mmalyska: start after 10 minutes, key of the reply" "^hub review-o.a-30-rrr3030-c101-1$" 1
if jq -e 'select(.reason == "reply after review 1" and .reply_comment == 101 and .head_sha == "rrr3030")' "$fake/bodies" >/dev/null
then echo "PASS the start says why: reply after review 1"; else echo "FAIL body: $(cat "$fake/bodies")"; failed=1; fi
reply_case x "[$(cm 102 agent-rosie User "$t1")]"
expect "reply by agent-rosie: start" "^hub review-o.a-30-rrr3030-c102-1$" 1
reply_case x "[]" "[$(cm 103 mmalyska User "$t1")]"
expect "reply in a review thread: start" "^hub review-o.a-30-rrr3030-c103-1$" 1
reply_case x "[$(cm 104 agent-rosie User "$t1")]" "[]" CHANGES_REQUESTED "Changes requested (review 2 of 3)"
expect "reply after REQUEST_CHANGES (scratch): start" "^hub review-o.a-30-rrr3030-c104-1$" 1
if grep -q '"reason":"reply after review 2"' "$fake/bodies"; then echo "PASS the round comes from the review"; else echo "FAIL round"; failed=1; fi
reply_case x "[$(cm 105 github-actions Bot "$t1"),$(cm 106 someone User "$t1")]"
expect "comments by other accounts: ignored" "^hub" 0
reply_case x "[$(cm 107 rudi-the-brain User "$t1")]" "[$(cm 108 rudi-the-brain User "$t1")]"
expect "rudi's own comments: ignored" "^hub" 0
reply_case x "[$(cm 109 bendo-bot Bot "$t1"),$(cm 110 'bendo-bot[bot]' Bot "$t1")]"
expect "bendo-bot (MegaLinter after a push): no start" "^hub" 0
reply_case x "[$(cm 111 mmalyska Bot "$t1"),$(cm 112 bendo-bot User "$t1")]"
expect "a login of the wrong kind: ignored" "^hub" 0
reply_case x "[$(cm 113 mmalyska User 2026-12-21T21:00:00Z)]"
expect "a comment before the review: no start" "^hub" 0
reply_case x "[$(cm 114 mmalyska User "$t1")]" "[]" COMMENTED "Would approve"
expect "reply after 'Would approve': no start" "^hub" 0
reply_case x "[$(cm 115 mmalyska User "$t1")]" "[]" COMMENTED "Would request changes (review 3 of 3)"
expect "reply after review 3 of 3: no start, the owner decides" "^hub" 0
reset; prs "$(rpr o/a#30 rrr3030 COMMENTED "$wrc" "$t0" '[{"id": 116, "created_at": "'"$t1"'", "user": null}]')"
at 0; at 600
expect "a comment by a deleted account: ignored" "^hub" 0

# Both lists are read in full, from the time of the review on
older="$(for i in $(seq 1 100); do cm $((2000 + i)) rudi-the-brain User "2026-12-21T22:05:0${i: -1}Z"; done | jq -sc .)"
newer="$(for i in $(seq 1 30); do cm $((3000 + i)) github-actions Bot 2026-12-22T10:0$((i % 10)):00Z; done | jq -sc .)"
reset; prs "$(rpr o/a#30 rrr3030 COMMENTED "$wrc" "$t0" "$newer" \
  "$(jq -c '. + [{id: 117, created_at: "'"$t1"'", in_reply_to_id: 2001, user: {login: "mmalyska", type: "User"}}]' <<<"$older")
$newer")"
at 0; at 600
expect "the only reply is in an older thread, on page 1 of 2: start" "^hub review-o.a-30-rrr3030-c117-1$" 1
if grep -q -- "--paginate repos/o/a/pulls/30/comments?per_page=100&since=$t0" "$fake/gh-calls" &&
  grep -q -- "--paginate repos/o/a/issues/30/comments?per_page=100&since=$t0" "$fake/gh-calls"
then echo "PASS both lists are read page by page, since the review"; else echo "FAIL calls: $(cat "$fake/gh-calls")"; failed=1; fi
reset; prs "$(pr o/a#30 rrr3030 agent-rosie)"; at 0
reset; prs "$(pr o/a#30 rrr3030 agent-rosie rrr3030)"; at 0
if [ ! -s "$fake/gh-calls" ]; then echo "PASS no comments read for a PR without a review that wants changes"
else echo "FAIL calls: $(cat "$fake/gh-calls")"; failed=1; fi

# A comment written while rudi reviewed: the review names the time until which it read the comments
t15=2026-12-22T10:00:00Z
reset; prs "$(rpr o/a#30 rrr3030 COMMENTED "Would request changes (review 2 of 3)

Comments read until: $t15" "$t2" "[$(cm 118 mmalyska User 2026-12-22T10:05:00Z)]")"; at 0; at 600
expect "a comment during the review, after the time it names: start" "^hub review-o.a-30-rrr3030-c118-1$" 1
if grep -q "since=$t15" "$fake/gh-calls"; then echo "PASS read since the named time"; else echo "FAIL $(cat "$fake/gh-calls")"; failed=1; fi
reset; prs "$(rpr o/a#30 rrr3030 COMMENTED "$wrc
Comments read until: 2026-12-22T11:00:00Z" "$t2" "[$(cm 119 mmalyska User 2026-12-22T10:30:00Z)]")"; at 0; at 600
expect "a named time later than the review counts as the review's time" "^hub review-o.a-30-rrr3030-c119-1$" 1
# The cutoff's edge: a comment at the cutoff is covered by the review, one a second later is open
reset; prs "$(rpr o/a#30 rrr3030 COMMENTED "Would request changes (review 2 of 3)
Comments read until: $t15" "$t2" "[$(cm 122 mmalyska User "$t15")]")"; at 0; at 600
expect "a comment at the cutoff is covered: no start" "^hub" 0
reset; prs "$(rpr o/a#30 rrr3030 COMMENTED "Would request changes (review 2 of 3)
Comments read until: $t15" "$t2" "[$(cm 123 mmalyska User 2026-12-22T10:00:01Z)]")"; at 0; at 600
expect "a comment one second after the cutoff is open: start" "^hub review-o.a-30-rrr3030-c123-1$" 1

# One definition of the cutoff, word for word, in review-watch.md, the reviewer's rules and the script
cutoff_text() { # cutoff_text <file>: the sentence "The cutoff of a review is ... an open reply." with prefixes and line breaks removed
  sed -E 's/^[[:space:]]*(#|>)?[[:space:]]*//' "$1" | tr '\n' ' ' | grep -oP 'The cutoff of a review is .*?an open reply\.' | head -1
}
c1=$(cutoff_text "$here/review-watch.md"); c2=$(cutoff_text "$here/../agent-rules/reviewer.md"); c3=$(cutoff_text "$here/review-watch")
if [ -n "$c1" ] && [ "$c1" = "$c2" ] && [ "$c1" = "$c3" ]; then echo "PASS one definition of the cutoff in all three files"
else printf 'FAIL definitions differ:\n  %s\n  %s\n  %s\n' "$c1" "$c2" "$c3"; failed=1; fi

# GitHub fails while a reply round runs: the state stays, nothing is lost
reset; prs "$(rpr o/a#35 xxx3535 COMMENTED "$wrc" "$t0" "[$(cm 160 agent-rosie User "$t1")]")"; at 0; at 600
echo FAIL >"$fake/thread-comments"; at 1500
expect "comments cannot be read: no second start" "^hub review-o.a-35-xxx3535-c160-" 1
if jq -e '.prs["o/a#35"].starts == 1 and .prs["o/a#35"].reply == 160' "$tmp/home/state.json" >/dev/null; then
  echo "PASS comments cannot be read: the round is kept"; else echo "FAIL state: $(cat "$tmp/home/state.json")"; failed=1; fi
echo "[]" >"$fake/thread-comments"; at 1600
expect "comments readable again: the round goes on" "^hub review-o.a-35-xxx3535-c160-2$" 1

# The limits of a reply round, as for a commit
reset; prs "$(rpr o/a#31 sss3131 COMMENTED "$wrc" "$t0" "[$(cm 120 agent-rosie User "$t1")]")"
at 0; at 300
expect "reply: waits under 10 minutes" "^hub" 0
at 600; at 1200; at 1500; at 1800
expect "reply: two starts, no more" "^hub review-o.a-31-sss3131-c120-" 2
expect "reply: start 2 has its own key" "^hub review-o.a-31-sss3131-c120-2$" 1
at 2400; at 2700; at 6000
expect "reply: one push after 40 minutes" "^ntfy rudi: no review of o/a#31" 1
if grep -q "answered the reply after review 1 of o/a#31 (comment 120) in 40 minutes. review-watch started it 2 time(s). Nothing more is tried for this reply." "$fake/log"; then echo "PASS the push names the reply"
else echo "FAIL push text"; failed=1; fi
expect "reply: nothing more after the push" "." 3
prs "$(rpr o/a#31 sss3131 COMMENTED "$wrc" "$t0" "[$(cm 120 agent-rosie User "$t1"),$(cm 121 mmalyska User "$t2")]")"
at 6100; at 6700
expect "a newer reply: a round of its own" "^hub review-o.a-31-sss3131-c121-1$" 1

# rudi answers the reply: nothing more, and the state is clean
reset; prs "$(rpr o/a#32 ttt3232 COMMENTED "$wrc" "$t0" "[$(cm 130 mmalyska User "$t1")]")"; at 0; at 600
prs "$(jq -c '.reviews.nodes += [{state: "COMMENTED", submittedAt: "'"$t2"'", body: "Would approve", commit: {oid: "ttt3232"}}]' \
  <<<"$(rpr o/a#32 ttt3232 COMMENTED "$wrc" "$t0" "[$(cm 130 mmalyska User "$t1")]")")"
at 900; at 2400; at 4000
expect "rudi answered the reply: one start, no push" "." 1
if jq -e '.prs == {}' "$tmp/home/state.json" >/dev/null; then echo "PASS answered reply forgotten"; else echo "FAIL $(cat "$tmp/home/state.json")"; failed=1; fi
# rudi answers again with changes: review 2 of 3, and no reply after it
reset; prs "$(jq -c '.reviews.nodes += [{state: "COMMENTED", submittedAt: "'"$t2"'", body: "Would request changes (review 2 of 3)", commit: {oid: "uuu3333"}}]' \
  <<<"$(rpr o/a#33 uuu3333 COMMENTED "$wrc" "$t0" "[$(cm 140 mmalyska User "$t1")]")")"
at 0; at 600; at 2400
expect "rudi's newer review after the reply: nothing" "." 0

# A new commit during a reply round: the commit's round, as before
reset; prs "$(rpr o/a#34 vvv3434 COMMENTED "$wrc" "$t0" "[$(cm 150 agent-rosie User "$t1")]")"; at 0; at 600
prs "$(pr o/a#34 www3434 agent-rosie)"; at 900; at 1200
expect "new commit: waits again" "^hub review-o.a-34-www3434" 0
at 1500
expect "new commit: its own first start, without a reply" "^hub review-o.a-34-www3434-1$" 1
if grep -q '"reason":"no review of the latest commit"' "$fake/bodies"; then echo "PASS a commit's start says so"; else echo "FAIL body"; failed=1; fi

# --- Approvals ---
gate() { # gate <verdict> <mode> <sha>
  jq -nc --arg v "$1" --arg m "$2" --arg s "$3" '{verdict: $v, mode: $m, commit: $s, error: (if $v == "error" then "timeout" else null end),
    checks: [{check: "scope", ok: ($v == "may-approve"), detail: "outside the plan: x"}]}' >"$fake/gate"
}
approved() { prs "$(pr o/a#20 "$1" agent-rosie "$1" false APPROVED)"; }
reset; prs "$(pr o/a#20 aaa agent-rosie aaa)"; at 0
expect "a comment is no approval" "^gate" 0
reset; approved aaa; gate may-approve approve aaa; at 0; at 300
expect "approval that the gate allows: checked once" "^gate o/a 20 --json$" 1
expect "approval that the gate allows: no push" "^ntfy" 0
gate may-not-approve approve bbb; approved bbb; at 600; at 900
expect "approval against the gate, next commit: one push" "^ntfy rudi: approval to check, o/a#20" 1
if grep -q "scope: outside the plan: x" "$fake/log"; then echo "PASS the push says what the gate found"; else echo "FAIL push text"; failed=1; fi
reset; approved aaa; gate may-approve merge aaa; at 0; at 300
expect "approval in a repository in mode merge: checked" "^gate o/a 20 --json$" 1
expect "approval in a repository in mode merge: no push" "^ntfy" 0
reset; approved aaa; gate may-not-approve merge aaa; at 0; at 300
expect "approval against the gate in mode merge: one push" "^ntfy rudi: approval to check, o/a#20" 1
reset; approved aaa; gate may-approve report aaa; at 0; at 300
expect "approval in a repository in mode report: one push" "^ntfy rudi: approval to check" 1
reset; approved aaa; jq -nc '{verdict: "may-not-approve", mode: "off", commit: null, checks: []}' >"$fake/gate"; at 0; at 300
expect "approval in a repository that is off: one push" "^ntfy rudi: approval to check" 1
reset; approved aaa; gate error approve aaa; at 0; at 300
expect "the gate fails twice: no push yet" "^ntfy" 0
at 600; at 900
expect "the gate fails three times: one push" "^ntfy rudi: approval to check" 1
reset; approved aaa; : >"$fake/gate"; at 0; gate may-approve approve aaa; at 300; at 600
expect "the gate works again: no push" "^ntfy" 0
expect "the gate works again: checked once more" "^gate" 2
reset; approved aaa; gate may-not-approve approve ccc; at 0
expect "a new commit meanwhile: no push" "^ntfy" 0
prs; at 300
if jq -e '.approvals == {}' "$tmp/home/state.json" >/dev/null; then echo "PASS approval of a closed PR forgotten"; else echo "FAIL $(cat "$tmp/home/state.json")"; failed=1; fi

# --- Renovate PRs (stage 5, D4) ---
# ck <sha> <page>...: the checks of a commit, each page a list of contexts: "run:<STATUS>" (a check run) or "status:<STATE>"
ck() {
  local sha=$1 page; shift; : >"$fake/checks-$sha"
  for page in "$@"; do
    jq -nc --arg p "$page" '{data: {repository: {object: {statusCheckRollup: {contexts: {pageInfo: {hasNextPage: false},
      nodes: [$p | split(" ")[] | select(length > 0) | split(":") as [$k, $v]
        | if $k == "run" then {__typename: "CheckRun", status: $v} else {__typename: "StatusContext", state: $v} end]}}}}}}' \
      >>"$fake/checks-$sha"
  done
}
# rv <repo#n> <sha> <checks: SUCCESS|FAILURE (completed)|PENDING (in progress)|EXPECTED (a required status)|none|keep>
#    [reviewed sha] [created]: one Renovate PR as the search returns it; its checks as ck writes them ("keep": as they are)
rv() {
  case "$3" in SUCCESS|FAILURE) ck "$2" "run:COMPLETED" ;; PENDING) ck "$2" "run:IN_PROGRESS" ;;
    EXPECTED) ck "$2" "run:COMPLETED status:EXPECTED" ;; none) rm -f "$fake/checks-$2" ;; esac
  jq -nc --arg k "$1" --arg s "$2" --arg r "${4:-}" --arg at "${5:-2026-12-30T08:00:00Z}" '{
    number: ($k | split("#")[1] | tonumber), createdAt: $at, isDraft: false, headRefOid: $s,
    repository: {nameWithOwner: ($k | split("#")[0])},
    reviews: {nodes: (if $r == "" then [] else [{state: "COMMENTED", commit: {oid: $r}}] end)}}'
}
renovate() { jq -nc --argjson n "$(printf '%s\n' "$@" | jq -s .)" '{data: {search: {pageInfo: {hasNextPage: false}, nodes: $n}}}' >"$fake/renovate"; }
rlist() { # rlist [renovate setting of o/a] [of o/c]
  printf 'merging: on\nrepositories:\n  o/a: { mode: approve, renovate: %s }\n  o/c: { mode: off, renovate: %s }\n  o/d: { mode: merge }\n' \
    "${1:-merge}" "${2:-report}" >"$fake/list"
}
rreset() { reset; rlist "$@"; renovate; }

rreset; renovate "$(rv o/a#40 r40 SUCCESS)" "$(rv o/c#41 r41 FAILURE)" "$(rv o/a#42 r42 none)"; at 0
expect "Renovate, checks ended, no review: started at once" "^hub review-o.a-40-r40-1$" 1
expect "Renovate, a failed check has ended too: started" "^hub review-o.c-41-r41-1$" 1
expect "Renovate, no checks at all: started" "^hub review-o.a-42-r42-1$" 1
if grep -q '"reason":"renovate: no review of the latest commit"' "$fake/bodies"; then echo "PASS the start says it is Renovate's"
else echo "FAIL body: $(cat "$fake/bodies")"; failed=1; fi
if grep -q 'is:pr is:open draft:false author:app/bendo-bot repo:o/a repo:o/c$' "$fake/renovate-search" &&
  grep -q '^repos/mmalyska/agent-platform/contents/agent-rules/repositories.yaml?ref=HEAD$' "$fake/list-calls"
then echo "PASS Renovate search: the repositories with renovate report or merge, from the list on main"
else echo "FAIL search: $(cat "$fake/renovate-search")"; failed=1; fi
at 300
expect "Renovate: no second start within 15 minutes" "^hub" 3
at 900
expect "Renovate: second start 15 minutes later" "^hub review-o.a-40-r40-2$" 1
at 1800; at 3600
expect "Renovate: two starts per head, no more, and no push" "." 6

rreset; renovate "$(rv o/a#43 r43 PENDING)" "$(rv o/a#44 r44 EXPECTED)"; at 0; at 300
expect "Renovate, checks still run: not started" "^hub" 0
renovate "$(rv o/a#43 r43 SUCCESS)" "$(rv o/a#44 r44 EXPECTED)"; at 600
expect "Renovate: started in the round after its checks ended" "^hub review-o.a-43-r43-1$" 1
expect "Renovate: the other still waits" "^hub review-o.a-44" 0

# A failed check next to a job that still runs: GitHub's rollup says FAILURE, but not every check has ended
rreset; ck f70 "run:COMPLETED run:IN_PROGRESS"; renovate "$(rv o/a#70 f70 keep)"; at 0; at 300
expect "Renovate, a failed check and one still running: not started" "^hub" 0
ck f70 "run:COMPLETED run:COMPLETED"; at 600
expect "Renovate: started once the running job ended" "^hub review-o.a-70-f70-1$" 1
for running in "run:QUEUED" "run:WAITING" "run:PENDING" "run:REQUESTED" "status:PENDING" "status:EXPECTED"; do
  rreset; ck q71 "run:COMPLETED status:SUCCESS status:FAILURE $running"; renovate "$(rv o/a#71 q71 keep)"; at 0
  expect "Renovate, $running next to ended ones: not started" "^hub" 0
done
rreset; ck p72 "run:COMPLETED status:SUCCESS" "run:COMPLETED run:IN_PROGRESS"; renovate "$(rv o/a#72 p72 keep)"; at 0
expect "Renovate, a running check on the second page: not started" "^hub" 0
ck p72 "run:COMPLETED status:SUCCESS" "run:COMPLETED status:ERROR"; at 300
expect "Renovate, every page ended: started" "^hub review-o.a-72-p72-1$" 1
rreset; echo '{"data": {"repository": {"object": null}}}' >"$fake/checks-m73"; renovate "$(rv o/a#73 m73 keep)"; at 0
expect "Renovate, the head commit is missing: skipped" "^hub" 0
rreset; echo FAIL >"$fake/checks-e74"; renovate "$(rv o/a#74 e74 keep)" "$(rv o/a#75 r75 SUCCESS)"; at 0
expect "Renovate, the checks cannot be read: that one not started, the next one is" "^hub review-o.a-75-r75-1$" 1
expect "Renovate, the checks cannot be read: not started" "^hub review-o.a-74" 0
if grep -qx "r75" "$fake/check-calls" && grep -qx "e74" "$fake/check-calls"; then echo "PASS the checks are read per head"
else echo "FAIL check calls: $(cat "$fake/check-calls")"; failed=1; fi

rreset; renovate "$(rv o/a#45 r45 SUCCESS r45)" "$(rv o/a#46 new46 SUCCESS old46)"; at 0
expect "Renovate, a review of the head: not started" "^hub review-o.a-45" 0
expect "Renovate, a review of an older commit only: started" "^hub review-o.a-46-new46-1$" 1

rreset; renovate "$(rv o/a#50 r50 PENDING "" 2026-12-30T07:00:00Z)" "$(rv o/a#51 r51 SUCCESS)" "$(rv o/a#52 r52 SUCCESS)" \
  "$(rv o/c#53 r53 SUCCESS)" "$(rv o/a#54 r54 SUCCESS)" "$(rv o/a#55 r55 SUCCESS)"; at 0
expect "Renovate: at most three starts per round, running checks not counted" "^hub" 3
expect "Renovate: the oldest first" "^hub review-o.[ac]-5[123]-r5[123]-1$" 3
at 300
expect "Renovate: the rest in the next round" "^hub review-o.a-5[45]-r5[45]-1$" 2

rreset; echo 409 >"$fake/hub-code"; renovate "$(rv o/a#56 r56 SUCCESS)"; at 0; at 300
expect "Renovate: a failed start is tried again in the next round" "^hub review-o.a-56-r56-1$" 2

rreset; echo "$running" >"$fake/ls"; renovate "$(rv o/a#57 r57 SUCCESS)"; at 0
expect "Renovate: a review runs: no start" "^hub" 0
echo "$idle" >"$fake/ls"; at 300
expect "Renovate: the review ended: started" "^hub review-o.a-57-r57-1$" 1

rreset off off; renovate "$(rv o/a#58 r58 SUCCESS)"; at 0
expect "Renovate off everywhere: nothing started" "^hub" 0
if [ ! -s "$fake/renovate-search" ]; then echo "PASS renovate off: no search"; else echo "FAIL searched"; failed=1; fi
rreset off merge; renovate "$(rv o/c#59 r59 SUCCESS)"; at 0
if grep -q 'repo:o/c$' "$fake/renovate-search" && ! grep -q 'repo:o/a' "$fake/renovate-search"
then echo "PASS renovate off: that repository is not searched"; else echo "FAIL $(cat "$fake/renovate-search")"; failed=1; fi
rreset; rm "$fake/list"; renovate "$(rv o/a#60 r60 SUCCESS)"; at 0
expect "the list cannot be read: no Renovate start" "^hub" 0
rreset; echo FAIL >"$fake/renovate"; at 0
expect "the Renovate search fails: nothing" "." 0
rreset; renovate "$(rv o/a#61 r61 SUCCESS)"; at 0; renovate; at 300
if jq -e '.renovate == {}' "$tmp/home/state.json" >/dev/null; then echo "PASS Renovate PR closed: forgotten"; else echo "FAIL $(cat "$tmp/home/state.json")"; failed=1; fi

exit "$failed"
