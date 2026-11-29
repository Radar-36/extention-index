FROM golang:1.26.9-bookworm@sha256:d9c68c2c51161e12fd77e4c6320687c9cd86e1af1e3ad6e6cd63ff970641453c AS build
ENV CGO_ENABLED=0
RUN go install github.com/projectdiscovery/httpx/cmd/httpx@v1.12.0

FROM python:3.13-slim-bookworm@sha256:a1165e272e578941b84abc79e4ab38a0305cd12803a5c4247979ac7655f4d641
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pydantic==2.13.5 PyYAML==6.0.3
COPY --from=build /go/bin/httpx /usr/local/bin/httpx
COPY --from=build /go/pkg/mod/github.com/projectdiscovery/httpx@v1.12.0/LICENSE.md /usr/share/licenses/httpx/LICENSE.md
COPY radar_adapter /app/radar_adapter
COPY run.py /app/run.py
RUN chmod 755 /app/run.py && ln -s /app/run.py /app/run && httpx -version
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp DISABLE_TELEMETRY=true
USER 10001:10001
ENTRYPOINT ["/app/run"]
