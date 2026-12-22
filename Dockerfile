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

# Default target: only the runtime dependencies and the application package.
FROM base AS runtime
COPY backend/app ./app
COPY db/migrations ./migrations
USER 10001
EXPOSE 8000
CMD ["python", "-m", "app"]
