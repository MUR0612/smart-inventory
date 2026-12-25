# DCMS application image. Build from the repository root.
# Pinned by digest for reproducible builds; refresh it deliberately.
FROM python:3.12.16-slim-trixie@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore
WORKDIR /srv
COPY backend/requirements/runtime.lock.txt /tmp/runtime.lock.txt
RUN pip install --require-hashes --no-deps --only-binary :all: -r /tmp/runtime.lock.txt
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin dcms

# Test runner: adds the locked dev tools. Source and tests are mounted read-only.
FROM base AS test
COPY backend/requirements/dev.lock.txt /tmp/dev.lock.txt
RUN pip install --require-hashes --no-deps --only-binary :all: -r /tmp/dev.lock.txt
USER 10001
CMD ["python", "-m", "pytest"]

# Compiles the frontend. Nothing of Node.js reaches the application image, only the files in dist/.
FROM node:24.24.0-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
# No package of the lockfile may run a script of its own.
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Default target: the runtime dependencies, the application package and the compiled frontend.
FROM base AS runtime
COPY backend/app ./app
COPY --from=frontend /build/dist ./static
COPY db/migrations ./migrations
RUN install -d -o 10001 -g 10001 /var/lib/dcms-reference
USER 10001
EXPOSE 8000
CMD ["python", "-m", "app"]
