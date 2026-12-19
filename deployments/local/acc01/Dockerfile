# Owner builds only with reviewed digest-pinned Linux image inputs.
# No secrets, private fixtures, whole repository, database or target files copied.
# The accepted Windows wheel locks are not reused for Linux.
ARG NEXUS_NODE_IMAGE
ARG NEXUS_PYTHON_IMAGE

FROM ${NEXUS_NODE_IMAGE} AS console
WORKDIR /build
COPY package.json package-lock.json ./
COPY apps/web-console/package.json apps/web-console/package.json
COPY packages/shared-ui/package.json packages/shared-ui/package.json
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY apps/web-console/index.html apps/web-console/tsconfig.json apps/web-console/vite.config.ts apps/web-console/
COPY apps/web-console/src apps/web-console/src
COPY apps/web-console/dev apps/web-console/dev
COPY apps/web-console/public apps/web-console/public
COPY packages/shared-ui/src packages/shared-ui/src
RUN npm run build

FROM ${NEXUS_PYTHON_IMAGE} AS runtime
ARG NEXUS_RUNTIME_FINGERPRINT=unverified
LABEL eaag.acc01.runtime.fingerprint="${NEXUS_RUNTIME_FINGERPRINT}"
WORKDIR /opt/nexus
COPY tooling/requirements-acc01-linux.lock /tmp/requirements-acc01-linux.lock
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: --no-deps \
    -r /tmp/requirements-acc01-linux.lock
COPY apps/control-plane/src /opt/nexus/apps/control-plane/src
COPY packages/domain/src /opt/nexus/packages/domain/src
COPY packages/application/src /opt/nexus/packages/application/src
COPY packages/persistence/src /opt/nexus/packages/persistence/src
COPY packages/identity-adapters/src /opt/nexus/packages/identity-adapters/src
COPY packages/policy-engine/src /opt/nexus/packages/policy-engine/src
COPY --from=console /build/apps/web-console/dist /opt/nexus/console
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/nexus/apps/control-plane/src:/opt/nexus/packages/domain/src:/opt/nexus/packages/application/src:/opt/nexus/packages/persistence/src:/opt/nexus/packages/identity-adapters/src:/opt/nexus/packages/policy-engine/src
USER 10001:10001
ENTRYPOINT ["python", "-B", "-m", "eaag_control_plane.acc01_runtime"]
CMD ["serve", "--console-directory", "/opt/nexus/console"]

FROM ${NEXUS_PYTHON_IMAGE} AS migrator
WORKDIR /opt/nexus
COPY tooling/requirements-acc01-linux.lock tooling/requirements-acc01-migrations-linux.lock /tmp/
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: --no-deps \
    -r /tmp/requirements-acc01-migrations-linux.lock
COPY packages/domain/src /opt/nexus/packages/domain/src
COPY packages/persistence/src /opt/nexus/packages/persistence/src
COPY scripts/acc01_migrate.py scripts/fp005_migration_adapter.py /opt/nexus/scripts/
COPY infrastructure/database/migrations /opt/nexus/infrastructure/database/migrations
COPY deployments/local/acc01/migrations /opt/nexus/deployments/local/acc01/migrations
COPY deployments/local/acc01/migration-sources.json /opt/nexus/deployments/local/acc01/migration-sources.json
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/nexus/packages/domain/src:/opt/nexus/packages/persistence/src:/opt/nexus/scripts
USER 10001:10001
ENTRYPOINT ["python", "-B", "/opt/nexus/scripts/acc01_migrate.py"]
