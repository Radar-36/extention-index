#!/bin/sh
# Xvfb -> window manager -> x11vnc -> websockify(noVNC) on one HTTP port.
#
# The whole chain exists to reach the browser through the ONE transport the
# registry forwards: HTTP. Raw VNC on 5900 is never exposed — the registry has
# no TCP forwarder, so websockify bridges RFB to WebSocket and serves the noVNC
# client from the same port the manifest declares.
set -e

if [ "$$" -eq 1 ]; then
    exec tini -g -- /bin/sh /usr/local/bin/start.sh
fi

children=''
cleanup() {
    trap - EXIT TERM INT
    if [ -n "$children" ]; then
        kill -TERM $children 2>/dev/null || true
        (sleep 3; kill -KILL $children 2>/dev/null || true) &
        reaper=$!
        wait $children 2>/dev/null || true
        kill "$reaper" 2>/dev/null || true
        wait "$reaper" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

check_children() {
    for child in $children; do
        if ! kill -0 "$child" 2>/dev/null; then
            printf 'desktop child exited; stopping session\n' >&2
            exit 1
        fi
    done
}

# Keep package configuration and user data in the session workspace.
export HOME=/workspace/home
export USER=root
export XDG_RUNTIME_DIR=/tmp/radar-runtime
mkdir -p "$HOME/Desktop" "$XDG_RUNTIME_DIR" /workspace/output
chmod 700 "$XDG_RUNTIME_DIR"
cp /usr/share/radar36/package-help.txt "$HOME/Desktop/Package installation.txt"
export XDG_CONFIG_HOME="$HOME/.config" XDG_CACHE_HOME="$HOME/.cache"
export DISPLAY=:1

mkdir -p /tmp/.X11-unix

# -nolisten tcp: the X server is reachable only over the local socket.
Xvfb :1 -screen 0 "${SCREEN_GEOMETRY:-1280x800x24}" -nolisten tcp &
children="$!"

# Wait for the X socket rather than sleeping a fixed amount — the registry's
# own readiness probe is already waiting on the HTTP port, so failing fast here
# gives a clearer error than a half-started desktop.
i=0
while [ ! -e /tmp/.X11-unix/X1 ]; do
    check_children
    i=$((i + 1))
    [ "$i" -gt 100 ] && echo "Xvfb did not create its socket" >&2 && exit 1
    sleep 0.1
done

fluxbox >/dev/null 2>&1 &
children="$children $!"
xterm -geometry 100x30+40+40 -fa Monospace -fs 11 &
children="$children $!"

# Raw VNC stays on container loopback. HTTP access relies on the registry's
# session ticket; the executor's shared bridge still needs peer isolation.
x11vnc -display :1 -nopw -forever -shared -listen 127.0.0.1 -rfbport 5900 -rfbportv6 -1 -noipv6 -quiet &
children="$children $!"

# The registry treats the HTTP listener as readiness. Do not expose it until
# x11vnc can serve RFB; otherwise noVNC's first automatic connection can fail.
vnc_ready() {
    python3 - <<'PY'
import socket
import sys

try:
    with socket.create_connection(('127.0.0.1', 5900), timeout=1.0) as connection:
        banner = b''
        while len(banner) < 12:
            part = connection.recv(12 - len(banner))
            if not part:
                break
            banner += part
    sys.exit(0 if banner == b'RFB 003.008\n' else 1)
except OSError:
    sys.exit(1)
PY
}
i=0
until vnc_ready; do
    check_children
    i=$((i + 1))
    [ "$i" -ge 30 ] && echo "x11vnc did not become ready" >&2 && exit 1
    sleep 0.1
done
check_children

websockify --web=/usr/share/novnc 8080 127.0.0.1:5900 &
children="$children $!"
while :; do
    check_children
    sleep 0.2
done
