FROM --platform=$BUILDPLATFORM golang:1.26.9-alpine3.24@sha256:3082400e369fa24d5fc60bca20edab3f6d604e0c5a690ec66b295eff4dd87ade AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum *.go ./
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags='-s -w' -o /out/run .
RUN go mod download github.com/projectdiscovery/subfinder/v2@v2.17.0 && \
    cp -R /go/pkg/mod/github.com/projectdiscovery/subfinder/v2@v2.17.0 /src/upstream && \
    chmod -R u+w /src/upstream
WORKDIR /src/upstream
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags='-s -w' -o /out/subfinder ./cmd/subfinder

FROM scratch AS runtime
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=build /out/run /app/run
COPY --from=build /out/subfinder /usr/local/bin/subfinder
COPY --from=build /src/upstream/LICENSE.md /usr/share/licenses/subfinder/LICENSE.md
COPY --from=build /src/upstream/go.mod /usr/share/subfinder/go.mod
COPY --from=build /src/upstream/go.sum /usr/share/subfinder/go.sum
ENV XDG_CONFIG_HOME=/tmp/config \
    SUBFINDER_CONFIG=/tmp/subfinder-config.yaml \
    SUBFINDER_PROVIDER_CONFIG=/tmp/subfinder-provider-config.yaml
USER 10001:10001
WORKDIR /workspace
ENTRYPOINT []
CMD ["/app/run"]
LABEL org.opencontainers.image.title="Radar36 Subfinder adapter" \
      org.opencontainers.image.version="0.3.0" \
      org.opencontainers.image.description="Subfinder 2.17.0; scoped passive discovery; no application writes"
