#!/bin/sh
set -eu
/usr/local/bin/start.sh >/tmp/desktop-smoke.log 2>&1 &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true' EXIT
ready=false
for attempt in $(seq 1 60); do
    if curl --silent --fail --max-time 1 http://127.0.0.1:8080/vnc.html >/dev/null; then ready=true; break; fi
    if ! kill -0 "$pid" 2>/dev/null; then cat /tmp/desktop-smoke.log; exit 1; fi
    sleep 1
done
if [ "$ready" != true ]; then cat /tmp/desktop-smoke.log; exit 1; fi
kill -TERM "$pid"
status=0
wait "$pid" || status=$?
test "$status" = 143
trap - EXIT
printf 'PASS native Linux desktop HTTP readiness and graceful Stop\n'
