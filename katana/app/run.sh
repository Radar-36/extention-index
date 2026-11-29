#!/bin/sh
set -eu

if [ "${1:-}" != "run" ]; then
  echo "usage: run.sh run" >&2
  exit 2
fi

workspace_dir=${WORKSPACE_DIR:-/workspace}
output_dir="$workspace_dir/output"
urls="$output_dir/katana-urls.txt"
result="$output_dir/result.json"
rm -f "$result" "$urls"
temp_dir=$(mktemp -d)
raw_urls="$temp_dir/urls.txt"
scanner_pid=''
cleanup() {
  status=$?
  if [ -n "$scanner_pid" ]; then
    kill -TERM "$scanner_pid" 2>/dev/null || true
    wait "$scanner_pid" 2>/dev/null || true
  fi
  rm -rf "$temp_dir"
  rm -f "$result.tmp"
  if [ "$status" -ne 0 ]; then rm -f "$result" "$urls"; fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

target=${KATANA_TARGET:-}
depth=${KATANA_DEPTH:-3}
crawl_duration=${KATANA_CRAWL_DURATION:-5m}
max_pages=${KATANA_MAX_PAGES:-250}
rate_limit=${KATANA_RATE_LIMIT:-5}
js_crawl=${KATANA_JS_CRAWL:-true}

case "$target" in
  *[[:space:][:cntrl:]\\]* | *\"*)
    echo "KATANA_TARGET contains characters that must be percent-encoded" >&2
    exit 2
    ;;
esac

case "$target" in
  http://* | https://*) ;;
  *)
    echo "KATANA_TARGET must be an HTTP(S) URL" >&2
    exit 2
    ;;
esac

authority=${target#*://}
authority=${authority%%/*}
authority=${authority%%\?*}
authority=${authority%%\#*}
case "$authority" in
  "" | *@*)
    echo "KATANA_TARGET must not contain credentials and must name a host" >&2
    exit 2
    ;;
esac

case "$depth" in
  1 | 2 | 3 | 4 | 5) ;;
  *)
    echo "KATANA_DEPTH must be between 1 and 5" >&2
    exit 2
    ;;
esac

case "$crawl_duration" in
  1m | 5m | 10m) ;;
  *)
    echo "KATANA_CRAWL_DURATION must be 1m, 5m, or 10m" >&2
    exit 2
    ;;
esac

case "$max_pages" in
  100 | 250 | 500) ;;
  *)
    echo "KATANA_MAX_PAGES must be 100, 250, or 500" >&2
    exit 2
    ;;
esac

case "$rate_limit" in
  1 | 5 | 10) ;;
  *)
    echo "KATANA_RATE_LIMIT must be 1, 5, or 10" >&2
    exit 2
    ;;
esac

case "$js_crawl" in
  true | false) ;;
  *)
    echo "KATANA_JS_CRAWL must be true or false" >&2
    exit 2
    ;;
esac

mkdir -p "$output_dir"
export HOME=/tmp
scope=$(printf '%s' "$authority" | sed 's/[][\\.^$*+?{}()|]/\\&/g')
# Bound native files as well as persisted result count.
ulimit -f 8192

set -- katana \
  -u "$target" \
  -d "$depth" \
  -ct "$crawl_duration" \
  -mdp "$max_pages" \
  -rl "$rate_limit" \
  -fs fqdn \
  -cs "^https?://$scope([/?#]|$)" \
  -dr \
  -timeout 10 \
  -retry 1 \
  -iqp \
  -fsu \
  -duc \
  -silent \
  -nc \
  -ot '{{url}}' \
  -o "$raw_urls"

if [ "$js_crawl" = "true" ]; then
  set -- "$@" -jc
fi
if [ -n "${KATANA_AUTH_HEADERS_FILE:-}" ]; then
  if [ ! -f "$KATANA_AUTH_HEADERS_FILE" ]; then
    echo "KATANA_AUTH_HEADERS_FILE does not exist" >&2
    exit 2
  fi
  set -- "$@" -H "$KATANA_AUTH_HEADERS_FILE"
fi

"$@" >/dev/null &
scanner_pid=$!
wait "$scanner_pid"
scanner_pid=''

awk -v authority="$authority" -v limit="$max_pages" '
function in_scope(url, http_prefix, https_prefix) {
  http_prefix = "http://" authority
  https_prefix = "https://" authority
  return url == http_prefix || url == https_prefix ||
    index(url, http_prefix "/") == 1 || index(url, https_prefix "/") == 1 ||
    index(url, http_prefix "?") == 1 || index(url, https_prefix "?") == 1 ||
    index(url, http_prefix "#") == 1 || index(url, https_prefix "#") == 1
}
NF && length($0) <= 2048 && !/[[:space:][:cntrl:]\\]/ && in_scope($0) && !seen[$0]++ { print; if (++count >= limit) exit }
' "$raw_urls" >"$urls"

awk -v target="$target" '
function escape_json(value) {
  gsub(/\\/, "\\\\", value)
  gsub(/"/, "\\\"", value)
  gsub(/\r/, "\\r", value)
  gsub(/\t/, "\\t", value)
  return value
}
BEGIN {
  count = 0
  printf "{\"schema\":\"radar36.result/v1\",\"status\":\"ok\","
  printf "\"katana\":{\"target\":\"%s\",\"discovered_urls\":[", escape_json(target)
}
{
  if (count > 0) {
    printf ","
  }
  printf "\"%s\"", escape_json($0)
  values[count] = $0
  count++
}
END {
  printf "],\"review_urls\":["
  comma = ""; preview = 0; budget = 0
  for (i = 0; i < count && preview < 256; i++) {
    if (budget + length(values[i]) + 30 > 3500) break
    printf "%s\"%s\"", comma, escape_json(values[i]); comma = ","
    budget += length(values[i]) + 30; preview++
  }
  printf "],\"review_omitted\":%d,\"javascript_urls\":[", count - preview
  comma = ""
  for (i = 0; i < count; i++) if (values[i] ~ /\.js([?#]|$)/) {
    printf "%s\"%s\"", comma, escape_json(values[i]); comma = ","
  }
  printf "],\"parameterized_urls\":["
  comma = ""
  for (i = 0; i < count; i++) if (values[i] ~ /\?[^#]*=/) {
    printf "%s\"%s\"", comma, escape_json(values[i]); comma = ","
  }
  printf "],\"count\":%d},", count
  printf "\"summary\":\"Katana discovered %d unique URLs\"}\n", count
}
' "$urls" >"$result.tmp"
[ "$(wc -c < "$result.tmp")" -le 4194304 ] || exit 1
mv "$result.tmp" "$result"

count=$(wc -l <"$urls" | tr -d ' ')
echo "Katana crawl completed: $count unique URLs"
