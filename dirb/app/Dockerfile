FROM debian:bookworm-slim@sha256:7c7b2c966bc9ee8cedfeef67e0e279108992c77681fa595db4a9d65c06ccc587
RUN apt-get update && apt-get install -y --no-install-recommends dirb=2.22+dfsg-5 jq ca-certificates coreutils \
    && rm -rf /var/lib/apt/lists/*
COPY --chmod=0755 run.sh /app/run
USER 10001:10001
ENTRYPOINT ["/app/run"]
