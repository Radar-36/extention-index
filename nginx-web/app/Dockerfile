# Stock nginx, reconfigured to survive the executor's sandbox (read-only
# rootfs, arbitrary non-root uid, all capabilities dropped).
FROM nginx:stable-alpine@sha256:0985e772fb9f729e6fa0980da05fca5d9c468e870eed43071545afa9d2e27d94
RUN apk upgrade --no-cache

COPY nginx.conf /etc/nginx/nginx.conf
COPY index.html /usr/share/nginx/html/index.html

# Clear the base image's /docker-entrypoint.sh: it templates configs and chowns
# paths, which needs a writable rootfs and root. We need neither.
#
# It must be EMPTY, not replaced with the nginx command: the manifest's
# spec.container.command is APPENDED to the entrypoint, so an image that also
# declared one would run it twice.
ENTRYPOINT []
CMD ["nginx", "-g", "daemon off;"]
EXPOSE 8080
