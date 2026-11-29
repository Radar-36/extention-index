FROM golang:1.26.9-bookworm@sha256:d9c68c2c51161e12fd77e4c6320687c9cd86e1af1e3ad6e6cd63ff970641453c AS build
RUN apt-get update && apt-get install -y --no-install-recommends libpcap-dev && rm -rf /var/lib/apt/lists/*
RUN go install github.com/projectdiscovery/naabu/v2/cmd/naabu@v2.6.1

FROM python:3.13-slim-bookworm@sha256:a1165e272e578941b84abc79e4ab38a0305cd12803a5c4247979ac7655f4d641
RUN apt-get update && apt-get install -y --no-install-recommends libpcap0.8 ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pydantic==2.14.1 PyYAML==6.0.3
COPY --from=build /go/bin/naabu /usr/local/bin/naabu
COPY --from=build /go/pkg/mod/github.com/projectdiscovery/naabu/v2@v2.6.1/LICENSE.md /usr/share/licenses/naabu/LICENSE.md
COPY radar_adapter /app/radar_adapter
COPY run.py naabu_cli.py /app/
RUN chmod 755 /app/run.py && ln -s /app/run.py /app/run && naabu -version
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
USER 10001:10001
ENTRYPOINT ["/app/run"]
