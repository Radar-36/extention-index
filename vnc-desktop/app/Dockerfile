FROM debian:bookworm-slim@sha256:7c7b2c966bc9ee8cedfeef67e0e279108992c77681fa595db4a9d65c06ccc587

RUN apt-get update && apt-get install -y --no-install-recommends \
        xvfb \
        x11vnc \
        fluxbox \
        xterm \
        novnc \
        websockify \
        ca-certificates \
        tini \
        curl \
        less \
    && rm -rf /var/lib/apt/lists/*

# Landing page at /: it computes noVNC's WebSocket `path` from window.location
# and forwards to vnc.html. A plain symlink to vnc.html is NOT enough — noVNC
# would then dial wss://<host>/websockify and miss the session prefix.
COPY index.html /usr/share/novnc/index.html
COPY launch.js /usr/share/novnc/launch.js

COPY package-help.txt /usr/share/radar36/package-help.txt
COPY desktop-smoke.sh /usr/local/bin/desktop-smoke
COPY start.sh /usr/local/bin/start.sh
RUN chmod +x /usr/local/bin/start.sh /usr/local/bin/desktop-smoke
RUN /usr/local/bin/desktop-smoke && rm -rf /workspace/home /workspace/output /tmp/* /tmp/.X11-unix /tmp/.X1-lock

# Must be empty: spec.container.command is APPENDED to the entrypoint, so an
# image that kept one would run it twice.
USER 0:0
ENTRYPOINT []
CMD ["/usr/local/bin/start.sh"]
EXPOSE 8080
