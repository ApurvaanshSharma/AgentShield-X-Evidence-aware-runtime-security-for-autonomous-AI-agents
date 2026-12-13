ARG POSTGRES_IMAGE=postgres:18-alpine@sha256:b6972e1115a4ff8eba5d7f7d19184926d1e16d7d1136ae1e1a7ebf286da0f015
FROM ${POSTGRES_IMAGE} AS runtime
# The pinned upstream base ships libxml2 2.13.9-r2 (CVE-2026-86144 and later
# advisories). Require at least the Alpine build that carries all known fixes;
# Alpine keeps only the newest build, so an exact pin fails on each security
# rebuild. Never accept an older build; do not weaken the scanner's gate.
RUN apk add --no-cache 'libxml2>=2.13.9-r5'
# This deployment always starts as postgres(70). The root-only user switcher
# is unused, and its bundled old Go runtime has known critical advisories.
RUN test "$(id -u postgres)" = 70 && rm /usr/local/bin/gosu
USER 70:70
LABEL org.opencontainers.image.title="AgentShield-X rootless PostgreSQL" org.opencontainers.image.version="0.18.0"
