FROM projectdiscovery/katana:v1.8.0@sha256:20c42a63b71f0c2e95cb02d973e8887e70ad65ea9cb818183f163143275e746c

WORKDIR /app
COPY --chmod=0755 run.sh /app/run.sh

ENTRYPOINT ["/app/run.sh"]
