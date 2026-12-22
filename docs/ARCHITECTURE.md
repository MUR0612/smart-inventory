# DCMS V1.0 — Architecture and engineering
Status: DCMS V1.0 Specification — freeze approved 2026-12-22 (FREEZE-01); Git sealing status: PROGRESS.md. Phase 1F.5.3 reconciled; synchronized in Phase 1F.5.4. No implementation or new dependencies installed by this package.

## Runtime
Client browser → 127.0.0.1 host port → FastAPI app container: REST /api/v1 and compiled React static resources → internal MySQL 8.4 service/volume. Two long-lived services app + db. No Redis, Nginx, Kubernetes or separate order services. Fresh DCMS database/volume and fresh secrets, do not attach legacy data. Proposed Compose project dcms, host 127.0.0.1:8080→app:8000, DB 3306 internal, named volume dcms_mysql_data (actual Compose-prefixed name verify). Host port/name review. Container may listen 0.0.0.0 internally; never publish DB. No production LAN override in MVP. Build frontend with Vite in Docker build stage, serve output locally, no Node runtime service, no CDN. SPA fallback excludes API/assets; missing API must not return HTML.

## Source layout proposal
- backend/app/api/v1: routers, DTO, HTTP mapping; application service calls only.
- backend/app/services: identity, model/collection/preorder/wishlist/merge/catalog/import/export rules; transactions and lock ordering.
- backend/app/repositories: parameterized SQL, row-lock/query builders, persistence; no UI rules.
- backend/app/db: connection pool, transaction unit-of-work, migration entrypoints; core/config/log/security.
- frontend/src/features: home, collection, preorders, wishlist, catalog, data-exchange, settings; shared components, model detail, i18n, API client, routes, tokens.
- db/migrations, scripts, tests/backend, tests/integration, tests/e2e, tests/fixtures/synthetic_*, docs. Review existing repo before any moves, preserve baseline reports.
 
## Dependencies
Approved directions: FastAPI, MySQL 8.4, Docker Compose, React, TypeScript, Vite, React Router, custom CSS, lightweight React i18n, openpyxl; test tool family pytest/httpx, Ruff, ESLint, Vitest/Testing Library, Playwright/axe-core, Gitleaks (ADR-123 title confirms tool combination; verify exact versions). Reuse existing MySQL driver/config/logging where appropriate; no unapproved ORM, broker, UI framework, external service. Python 3.12 legacy container baseline, Node build/runtime versions and exact locked packages verify in preflight. Coverage plugins and multipart/parser dependencies: report requirement, license and pin; if not covered by existing approved tool set get explicit approval. Deterministic lockfiles, no unpinned 'latest' for production images unless reviewed.

## Transaction/data strategy
One DB transaction per aggregate write or selected import batch; no cross-service tokens. Lock relevant model rows in ascending ID, then dependent state/links; document consistent catalog/FK order including deletion and import. Verify versions under lock, unique constraint final guard, no partial success. Deadlocks/timeout/fault injection covered. Bounded connection pool, readiness/liveness, safe shutdown; log action type, correlation ID, status/duration, no raw import cells/user notes/credentials. No persistent event log or idempotency keys.
Migration registry: ordered versioned SQL + SHA-256; acquire migration lock; validate previous checksums, fail on unknown version/drift, stop readiness on failure. DDL may auto-commit in MySQL, do not claim rollback of all DDL; inspect partial schema and recover via reviewed restore/fix path. Dedicated migration identity; application only DML on necessary tables; backup/restore identities separately least privilege. Fresh system-only seed; no old schema alteration or data conversion. Versioned migrations must have upgrade and fresh-init tests using synthetic data.

## Local security
Exact allowed Host and Origin, validate state-changing requests against local origin (including missing-Origin behavior for trusted CLI/API, review before implementation); CORS not wildcard, no JSONP; accept supported content types and restrict upload size at streaming ingress, do not rely solely on Content-Length. CSP restrict scripts/fonts/images/connect to local source, object-src none, frame protection, nosniff, safe referrer policy; verify actual headers. No browser secrets in storage, no external telemetry. Escape output; React safe text rendering, don't inject raw HTML. File paths private temporary storage outside static/public paths. Logs redact secrets and user data.
Keep .gitignore case-safe, .dockerignore allowlist rebuilt for exact new source/build paths; repeat canary test. Secrets local env only, template placeholders refused. Avoid git add -f and broad docker prune; confirm exact resource ownership before removal. No destructive DB ops on real data.
 
## Work packages and gates
1F.5.4 synchronization completed; 1F.5.5 freeze approved; commit/push only if authorized.
Phase 2 incremental core: scaffold/migrations/security, catalogs/models/identity/search, atomic states/merge/customization, data exchange/CLI in scoped tasks; true MySQL tests per slice. Phase 3 design + UI implementation gate: approved Claude Design visual first, then React and real browser. Phase 4 repeatable build/automation/CI; do not publish or set up external paid services without approval. Phase 5 fault/load/restore/security/coverage. Phase 6 docs/release; real data import only with explicit owner approval after release gate. Update progress and RTM per task. Do not make this sequence a blanket authorization for deletion/commit or implementation.

## Approved reconciliation boundaries
Maintain two runtime services and local-only access. Use fixed global lock order and ascending model IDs; Claude Code must submit complete catalog/FK/aggregate lock graph before relevant implementation. Restore maintenance excludes writes until validated switch or rollback. Host/Origin policy must reject cross-site writes, including multipart; exact missing/null Origin and trusted local CLI rules require review before runtime implementation. Build context allowlist includes required build inputs; final image includes only necessary runtime files. No new dependencies without approval.
