FROM alpine:3.24@sha256:294b683cb724975bec92580e1e685676bd4b50bda910ddb8c51d4cabeaec77e6
RUN apk add --no-cache bash coreutils bind-tools curl openssl procps ca-certificates gawk grep jq sed
ADD --checksum=sha256:98528f8a0ac07f1e226efaa8ead438247df8efcb8fee4e056a937ab82a305490 https://codeload.github.com/testssl/testssl.sh/tar.gz/refs/tags/v3.2.4 /tmp/testssl.tar.gz
RUN mkdir /opt/testssl && tar -xzf /tmp/testssl.tar.gz --strip-components=1 -C /opt/testssl \
    && rm -rf /opt/testssl/bin /opt/testssl/.git* /tmp/testssl.tar.gz \
    && ln -s /opt/testssl/testssl.sh /usr/local/bin/testssl.sh \
    && chmod 0755 /opt/testssl/testssl.sh
COPY run /app/run
COPY validate-report.jq /app/validate-report.jq
RUN chmod 0755 /app/run
USER 10001:10001
WORKDIR /workspace
ENTRYPOINT []
CMD ["/app/run"]
LABEL org.opencontainers.image.title="Radar36 testssl adapter" \
      org.opencontainers.image.version="0.3.0" \
      org.opencontainers.image.description="testssl.sh 3.2.4 shell adapter with bounded native JSON output"
