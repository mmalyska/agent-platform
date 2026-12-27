#!/usr/bin/env bash
# Tests for agent-ntfy with curl stubbed. Run: bash scripts/test-agent-ntfy.sh
set -u
here=$(cd "$(dirname "$0")" && pwd); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; failed=0
mkdir "$tmp/bin"
# shellcheck disable=SC2016 # the stub expands HOME when it runs
printf '#!/usr/bin/env bash\necho push >>"$HOME/pushes"; printf 200\n' >"$tmp/bin/curl"; chmod +x "$tmp/bin/curl"

# check <name> <expected pushes> <cli> <event JSON> [VAR=value...]
check() {
  local name=$1 want=$2 cli=$3 event=$4 got; shift 4
  rm -rf "${tmp:?}/home"; mkdir "$tmp/home"
  env -i PATH="$tmp/bin:$PATH" HOME="$tmp/home" "$@" "$here/agent-ntfy" "$cli" <<<"$event" >"$tmp/out" || failed=1
  got=$(cat "$tmp/home/pushes" 2>/dev/null | wc -l)
  if [ "$got" -eq "$want" ] && [ ! -s "$tmp/out" ]; then echo "PASS $name"; else echo "FAIL $name: $got pushes, want $want"; failed=1; fi
}
stop() { jq -nc --arg m "$1" '{hook_event_name: "Stop", cwd: "/tmp", last_assistant_message: $m}'; }
on=(NTFY_URL=http://ntfy.example.org/agents NTFY_TOKEN=x)

check "no target" 0 claude "$(stop "done")"
check "finished turn" 1 codex "$(stop 'Done: 3 files changed.')" "${on[@]}"
check "empty reply" 1 claude "$(stop '')" "${on[@]}"
check "permission prompt" 1 codex '{"hook_event_name":"PermissionRequest","cwd":"/tmp","tool_name":"shell"}' "${on[@]}"
check "finished turn, switched off" 0 codex "$(stop 'Done.')" "${on[@]}" AGENT_NTFY_FINISHED=off
check "permission prompt, finished turns off" 1 codex '{"hook_event_name":"PermissionRequest","cwd":"/tmp","tool_name":"shell"}' "${on[@]}" AGENT_NTFY_FINISHED=off
marked=("${on[@]}" AGENT_NTFY_FINISHED=marked)
check "marked: question" 1 claude "$(stop $'QUESTION: which namespace?\nThe plan names two.')" "${marked[@]}"
check "marked: decision" 1 claude "$(stop 'DECISION: would merge #68.')" "${marked[@]}"
check "marked: done" 1 codex "$(stop 'DONE: T01 to T03 merged.')" "${marked[@]}"
check "marked: bold marker after a blank line" 1 claude "$(stop $'\n  **DECISION:** would merge #5')" "${marked[@]}"
check "marked: unmarked turn" 0 claude "$(stop 'Done: 3 files changed.')" "${marked[@]}"
check "marked: marker later in the message" 0 claude "$(stop $'Waiting for #68.\nDONE: nothing yet')" "${marked[@]}"
check "marked: lower case" 0 claude "$(stop 'done: heartbeat, nothing new')" "${marked[@]}"
check "marked: marker without colon" 0 claude "$(stop 'DONE with the heartbeat')" "${marked[@]}"
check "marked: empty reply" 0 claude "$(stop '')" "${marked[@]}"
check "marked: no message" 0 claude '{"hook_event_name":"Stop","cwd":"/tmp"}' "${marked[@]}"
check "marked: a number" 0 claude "$(stop 42)" "${marked[@]}"
check "marked: permission prompt" 1 codex '{"hook_event_name":"PermissionRequest","cwd":"/tmp","tool_name":"shell"}' "${marked[@]}"
check "marked: notification" 1 claude '{"hook_event_name":"Notification","cwd":"/tmp","notification_type":"permission_prompt","message":"Claude needs your permission"}' "${marked[@]}"
check "workspace name" 0 claude "$(stop '{"title":"Fix login","branch":"fix/login"}')" "${on[@]}"
check "workspace name in a fence" 0 claude "$(stop $'```json\n{"title": "Fix login",\n "branch": "fix/login"}\n```')" "${on[@]}"
check "commit message" 0 codex "$(stop '{"message":"Fix the login"}')" "${on[@]}"
check "PR text" 0 codex "$(stop '{"title":"Fix login","body":"It was broken."}')" "${on[@]}"
check "JSON with other fields" 1 claude "$(stop '{"title":"x","branch":"y","status":"ok"}')" "${on[@]}"
check "text around the JSON" 1 claude "$(stop $'Here you go:\n{"message":"x"}')" "${on[@]}"
check "a number" 1 claude "$(stop 42)" "${on[@]}"
check "stop hook loop" 0 claude '{"hook_event_name":"Stop","stop_hook_active":true}' "${on[@]}"
exit "$failed"
