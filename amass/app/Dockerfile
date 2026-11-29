FROM golang:1.26.9-bookworm@sha256:d9c68c2c51161e12fd77e4c6320687c9cd86e1af1e3ad6e6cd63ff970641453c AS build
ADD https://codeload.github.com/owasp-amass/amass/tar.gz/79299dce87b0085db0f2f4ef3e9c52cccb49f514 /tmp/amass.tar.gz
RUN printf '%s  %s\n' 7adddc2484a68056243f07e80823db01833a5ea6c10d518421d779f894c6afca /tmp/amass.tar.gz | sha256sum -c - && mkdir /src && tar -xzf /tmp/amass.tar.gz --strip-components=1 -C /src
COPY loopback.patch /tmp/loopback.patch
WORKDIR /src
RUN git apply --check /tmp/loopback.patch && git apply /tmp/loopback.patch && go build -trimpath -o /out/amass ./cmd/amass

FROM python:3.13-slim-bookworm@sha256:a1165e272e578941b84abc79e4ab38a0305cd12803a5c4247979ac7655f4d641
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libsqlite3-0 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pydantic==2.13.5 PyYAML==6.0.3
COPY --from=build /out/amass /usr/local/bin/amass
COPY --from=build /src/LICENSE /usr/share/licenses/amass/LICENSE
COPY loopback.patch /usr/share/licenses/amass/loopback.patch
COPY radar_adapter /app/radar_adapter
COPY run.py scan.py /app/
RUN chmod 755 /app/run.py && ln -s /app/run.py /app/run && amass -version
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
USER 10001:10001
ENTRYPOINT ["/app/run"]
