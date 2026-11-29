# Radar36 extension catalog

This repository contains example manifests and image build sources for Radar36
Super Admin Marketplace.
The [catalog index](index.yml) points to `extension.yml` in each indexed
extension's folder. Radar36 reads the index and the selected manifest from the
same Git commit.

Radar36-authored catalog material is covered by the [MIT License](LICENSE).
Upstream programs and runtime dependencies follow their own terms.
[Third-party notices](THIRD_PARTY_NOTICES.md)

The container manifests refer to digest-pinned private images. A runtime VM
needs access to pull those images. Public IP Lookup runs in the browser and
sends the browser's public IP to `ifconfig.me` when invoked.

## Connect an index

1. Publish this repository to an HTTPS Git host that Radar36 allows for manifest imports.
2. In Super Admin Marketplace, choose **Import add-on → Extension index**. Enter the repository URL and optional branch, tag, or commit. To make this the deployment default, set `REGISTRY_EXTENSION_INDEX_REPO_URL` and optionally `REGISTRY_EXTENSION_INDEX_REF` in the selected registry environment. An empty URL in the dialog uses that default.
3. Browse the index and import the selected manifest as a draft. Review its compatibility and approve it before global enablement. Check pull access to the exact image with the runtime identity before rollout.
4. For a staged rollout, turn **Default enablement** off before global enablement. Choose each target organization in Super Admin Marketplace and set its override to **Enabled**. Tenant administrators can enable visible, globally enabled tools for their own organizations.

## Update an extension

Keep `metadata.id` stable across versions. Publish and verify the new immutable image, update its manifest and version here, and publish the index commit. Existing catalog entries keep their previously imported definitions until an operator imports the update. Importing an existing ID returns it to draft and can interrupt active actions, so finish affected runs and confirm cleanup first. Review and approve the new draft before enabling it again. The existing tenant overrides are retained by ID.

Keep credentials, private keys, and environment settings in the deployment's
existing secret stores.

## Build an example image

Each container extension has its Dockerfile and build inputs under `<id>/app/`.
Use the folder named by `metadata.id` in the indexed manifest. For example, the
HTTP Discovery manifest uses `httpx/app/`.

```sh
docker build -t radar36/nginx-web:local nginx-web/app
```

Amass, HTTPx, Naabu, and Uncover use the shared Python adapter. Copy it into a
temporary build context with the extension's application files.

```sh
(
  set -e
  extension=amass
  build_context=$(mktemp -d)
  trap 'rm -rf -- "$build_context"' EXIT
  cp -R "$extension/app/." "$build_context/"
  cp -R _shared/radar_adapter "$build_context/radar_adapter"
  docker build -t "radar36/$extension:local" "$build_context"
)
```
