ARG PYTHON_RUNTIME=python:3.14.10-slim-trixie@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f
ARG PYTHON_CHECKS=python:3.14.10-trixie@sha256:8e4ff723e809a8e3bbd61bdceb92e9031689ad11edccff3306c0b3ebe60704ff
FROM ${PYTHON_RUNTIME} AS dependencies
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
# The pinned upstream base predates Debian's DSA-6613-1 zlib fix. Select the
# reviewed package version explicitly; do not weaken the scanner's gate.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends zlib1g=1:1.3.dfsg+really1.3.1-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/agentshieldx
COPY backend/requirements-container.txt /tmp/requirements-container.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements-container.txt

FROM dependencies AS runtime
# Installation tooling and its vendored libraries are not runtime dependencies.
RUN python -m pip uninstall --yes pip
RUN groupadd --gid 10001 agentshieldx && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin agentshieldx \
    && mkdir -p /opt/agentshieldx/.local-data /opt/agentshieldx/.local-data/lab-v1 /opt/agentshieldx/.local-data/lab-v1/receipts \
    && chown -R 10001:10001 /opt/agentshieldx/.local-data
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY backend/*.py backend/*.ini backend/*.toml backend/requirements* backend/
COPY agent/fixtures agent/fixtures
COPY tools/fixtures tools/fixtures
COPY policies policies
COPY attacks attacks
COPY infra/deployment infra/deployment
COPY .build-source.json build-source.json
ENV PYTHONPATH=/opt/agentshieldx/backend
LABEL org.opencontainers.image.title="AgentShield-X API and contained lab" org.opencontainers.image.version="0.21.0"
USER 10001:10001
ENTRYPOINT ["python", "/opt/agentshieldx/infra/deployment/entrypoint.py"]
CMD ["api"]
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=6 CMD ["python", "/opt/agentshieldx/infra/deployment/health.py", "api"]

# This target is only a disposable CI test environment. Git comes from the
# digest-pinned official full Python image; no host .git/config/history is copied.
FROM ${PYTHON_CHECKS} AS checks
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONPATH=/opt/agentshieldx/backend
WORKDIR /opt/agentshieldx
COPY --from=dependencies /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY backend/requirements-container*.txt /tmp/
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements-container-dev.txt \
    && groupadd --gid 10001 agentshieldx && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin agentshieldx \
    && mkdir -p /opt/agentshieldx/.local-data && chown 10001:10001 /opt/agentshieldx /opt/agentshieldx/.local-data
COPY --chown=10001:10001 backend backend
COPY --chown=10001:10001 agent/fixtures agent/fixtures
# The reference MCP client is test input only; the runtime image omits it.
COPY --chown=10001:10001 agent/mcp-client agent/mcp-client
COPY --chown=10001:10001 tools/fixtures tools/fixtures
COPY --chown=10001:10001 policies policies
COPY --chown=10001:10001 attacks attacks
COPY --chown=10001:10001 infra/deployment infra/deployment
COPY --chown=10001:10001 scripts scripts
COPY --chown=10001:10001 .github .github
COPY --chown=10001:10001 .gitignore .dockerignore ruff.toml ./
COPY --chown=10001:10001 .build-source.json build-source.json
USER 10001:10001
RUN python -m ruff check backend scripts infra/deployment \
    && python -m ruff format --check backend scripts infra/deployment \
    && python -m pip check \
    && git init --initial-branch=ci-fixture \
    && git add . \
    && git -c user.name="Disposable CI fixture" -c user.email="ci-fixture@invalid.local" commit -qm "Disposable source snapshot for synthetic CAL regressions"
WORKDIR /opt/agentshieldx/backend
ENTRYPOINT ["python", "/opt/agentshieldx/infra/deployment/entrypoint.py"]
CMD ["checks"]
