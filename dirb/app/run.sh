#!/bin/sh
set -eu
workspace=${WORKSPACE_DIR:-/workspace}
result="$workspace/output/result.json"
report="$workspace/output/reports/dirb.txt"
mkdir -p "$workspace/output"
rm -f "$result" "$result.tmp" "$report"
tmp=$(mktemp -d)
pid=''
cleanup() {
  code=$?
  if [ -n "$pid" ]; then kill -TERM "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
  rm -rf "$tmp"
  rm -f "$result.tmp"
  if [ "$code" -ne 0 ]; then rm -f "$result" "$report"; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
[ "$(wc -c < "$workspace/input.json")" -le 65536 ] || exit 2
jq -e '
  .inputs | type == "array"
' "$workspace/input.json" >/dev/null
jq -e '
  .inputs | group_by(.id) | all(length == 1)
' "$workspace/input.json" >/dev/null
jq -e '
  .inputs | any(.id == "project" and .type == "radar.project" and (.data | type == "object") and (.data | length > 0))
' "$workspace/input.json" >/dev/null
jq -e '
  [.inputs[] | select(.id == "target") | .value] |
  length == 1 and (.[0] | type == "string" and length <= 300 and
    test("^https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?/$"))
' "$workspace/input.json" >/dev/null
target=$(jq -r '.inputs[] | select(.id == "target") | .value' "$workspace/input.json")
printf '%s' "$target" | jq -Rse '
  capture("^https?://(?<host>[^:/]+)(?::(?<port>[0-9]+))?/$") |
  (.host | length <= 253 and (split(".") | all(test("^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")))) and
  ((.port // "80" | tonumber) > 0 and (.port // "80" | tonumber) <= 65535)
' >/dev/null
jq -e '
  [.inputs[] | select(.id == "paths") | .value] |
  length == 1 and (.[0] | type == "string" and length <= 10000 and
    (split("\n") | length >= 1 and length <= 100 and all(
      length >= 1 and length <= 100 and test("^[A-Za-z0-9_./-]+$") and
      (startswith("/") | not) and (split("/") | all(. != ".." and . != "." and . != "")))))
' "$workspace/input.json" >/dev/null
jq -r '.inputs[] | select(.id == "paths") | .value' "$workspace/input.json" | sort -u > "$tmp/words"
extensions=$(jq -r '[.inputs[] | select(.id == "extensions") | .value][0] // ""' "$workspace/input.json")
printf '%s' "$extensions" | jq -Rse 'length == 0 or (test("^\\.[A-Za-z0-9]{1,10}(,\\.[A-Za-z0-9]{1,10}){0,4}$"))' >/dev/null
# DIRB does not follow redirects; -r disables directory recursion. -v retains statuses.
set -- dirb "$target" "$tmp/words" -r -S -v -z 200 -o "$tmp/native.txt"
if [ -n "$extensions" ]; then set -- "$@" -X "$extensions"; fi
# Inherited file-size limit bounds native output and the deadline owns the process group.
(ulimit -f 8192; exec env HOME="$tmp" timeout --signal=TERM --kill-after=5 180 "$@") > "$tmp/console.txt" 2>&1 &
pid=$!
wait "$pid"
pid=''
grep -q 'END_TIME:' "$tmp/native.txt"
grep -q 'DOWNLOADED:' "$tmp/native.txt"
if grep -Eq 'ERROR:|FATAL:' "$tmp/native.txt" "$tmp/console.txt"; then exit 1; fi
jq -Rn --arg target "$target" '
  [inputs | capture("^\\+ (?<url>https?://[^ ]+) \\(CODE:(?<status>200|401|403)\\|SIZE:(?<size>[0-9]+)\\)$") |
    select(.url | startswith($target)) |
    {url, status:(.status|tonumber), bytes:(.size|tonumber)}] | unique_by(.url) |
  . as $responses |
  (reduce .[] as $row ([]; if length < 256 and ((. + [$row]) | tojson | length) <= 3500 then . + [$row] else . end)) as $review |
  {schema:"radar36.result/v1", status:"ok", summary:("DIRB returned " + (length|tostring) + " paths with HTTP 200/401/403"),
   dirb:{target:$target, responses:$responses, review_responses:$review, review_omitted:(($responses|length)-($review|length)), follow_up:"Review scope and select each URL explicitly before any further testing."}}
' "$tmp/native.txt" > "$result.tmp"
[ "$(wc -c < "$result.tmp")" -le 4194304 ] || exit 1
total=$(( $(wc -c < "$result.tmp") + $(wc -c < "$tmp/native.txt") ))
[ "$total" -le 8323072 ] || exit 1
mkdir -p "$workspace/output/reports"
cp "$tmp/native.txt" "$report"
mv "$result.tmp" "$result"
printf 'DIRB completed; review scoped responses in run history\n'
