# Web Vulnerability Console — runs as a long-lived web session container.
# The registry runs it with --read-only, a tmpfs /tmp, no capabilities, and
# --user 10001:10001; /workspace is a writable named volume (input.json in,
# state.json out). It listens on 8080, which the registry reverse-proxies.
FROM python:3.12-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
WORKDIR /app
COPY server.py /app/server.py
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin radar && \
    mkdir -p /workspace && chown -R radar:radar /workspace
USER radar
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/python", "/app/server.py"]
