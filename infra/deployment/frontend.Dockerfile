ARG NODE_IMAGE=node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5
FROM ${NODE_IMAGE} AS dependencies
WORKDIR /opt/agentshieldx/frontend
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM dependencies AS source
COPY .gitignore /opt/agentshieldx/.gitignore
COPY frontend ./

FROM source AS checks
COPY docs/figures/phase-17/study-results.json /opt/agentshieldx/docs/figures/phase-17/study-results.json
RUN npm test && npm run typecheck && npm run lint

FROM source AS build
ARG NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:18000
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL} ASX_CONTAINER_BUILD=1
RUN mkdir -p public && npm run build

FROM ${NODE_IMAGE} AS runtime
# Runtime needs node and the built app, not package download/build tools.
RUN rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack /opt/yarn-* \
    && rm -f /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /usr/local/bin/yarn /usr/local/bin/yarnpkg
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=127.0.0.1 PORT=3000
WORKDIR /app
COPY .build-source.json /app/build-source.json
COPY --from=build --chown=node:node /opt/agentshieldx/frontend/.next/standalone ./
COPY --from=build --chown=node:node /opt/agentshieldx/frontend/.next/static ./.next/static
COPY --from=build --chown=node:node /opt/agentshieldx/frontend/public ./public
LABEL org.opencontainers.image.title="AgentShield-X browser workspace" org.opencontainers.image.version="0.18.0"
USER node
CMD ["node", "server.js"]
HEALTHCHECK --interval=10s --timeout=4s --start-period=20s --retries=6 CMD ["node", "-e", "fetch('http://127.0.0.1:3000/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
