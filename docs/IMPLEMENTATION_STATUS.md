# NewsPulse Implementation Status

Audit date: 2026-12-15

## Status key

- **Verified**: relevant automated checks or tests passed.
- **Implemented, not integration-verified**: source and tests exist, but real-service behavior was not verified.
- **Partial**: some capabilities exist, but the end-to-end feature is incomplete.
- **Missing**: no implementation was found.

## Milestones

| Milestone | Status | Notes |
| --- | --- | --- |
| A. Repository audit | Verified | Source, API routes, tests, and deployment configuration inventoried. |
| B. Frontend foundation and authentication | Partial | Auth API, in-memory access token, CSRF header support, single-flight refresh, URL routes, login/register screens, and auth-gated dashboard exist. Registration and password changes accept passwords from 8 through 128 characters. Session listing/revocation and password change are wired to existing APIs, but authenticated behavior is unverified. |
| C. Core news experience | Partial | The dashboard's latest stories, searchable/paginated Discover page, article reader, authenticated cursor-paginated For you feed, and activity statistics use typed APIs. Article opens are tracked once per user/article, and explicit bookmarks have reader controls, a saved-stories page, and account APIs. Authenticated behavior against a live user remains unverified. |
| D. Account and administration | Partial | Session listing/revocation, password change, activity statistics, bookmarks, in-app notifications, and email digest preferences use account APIs. Admin-only user listing, role changes, and account activation controls are now wired to the protected admin APIs; authorized browser behavior remains unverified. |
| E. AI experience | Partial | Added an AI Research page for semantic search and evidence-linked RAG answers, plus article-level intelligence and editor/admin indexing controls. Backend article intelligence, indexing, semantic search, and RAG endpoints are integrated; live provider behavior remains unverified. |
| F. Backend integration hardening | Partial | Outbox, Kafka consumers/DLQ/replay, Celery tasks, analytics persistence, and tests exist. The full backend suite passed against isolated PostgreSQL, Redis, and RabbitMQ; topic provisioning passed against an isolated Kafka broker. Real Kafka-to-database event delivery remains unverified. |
| G. Observability and scalability | Missing | No Prometheus, Grafana, OpenTelemetry, metrics endpoint, or k6 configuration was found. |
| H. Production and documentation | Partial | The development Compose stack and production-only Compose, environment, TLS-proxy, and deployment-documentation templates are available. The production template keeps stateful service ports private and binds the web port to loopback. No production deployment was performed; observability and disaster-recovery readiness remain incomplete. |

## Audit findings and next steps

1. Live-verify password change and session listing/revocation with an authorized test account.
2. Verify real Kafka-to-database event delivery and provider-backed SMTP/AI flows with authorized isolated credentials.
3. Add observability, load testing, dependency-aware readiness, and a tested disaster-recovery process.

## Verification snapshot

- Frontend production build: passed.
- Frontend ESLint: passed.
- URL routing increment (login, registration, protected dashboard): build and lint passed.
- Session-management increment: build and lint passed; browser smoke test verified auth-page navigation and unauthenticated route protection. Authenticated API actions were not live-tested.
- SPA deployment increment: Compose config validation and Nginx image build passed; `nginx -t` passed; Nginx returned the built SPA for `/` and `/account/sessions`.
- Startup provisioning increment: Alembic reports one head; the complete migration chain and Kafka event/DLQ topic initialization passed against disposable isolated services. The shared project database and Kafka broker were not touched.
- API proxy increment: temporary Nginx gateway successfully forwarded `/api/health/live` to the live FastAPI health endpoint; SPA deep-link fallback also returned the built frontend. No database writes were made.
- Latest-stories increment: confirmed the live public `/api/articles?limit=3` endpoint returned the expected article-list shape with 3,160 available records; frontend story cards now use the typed API response and include loading, retryable error, and empty states. Frontend TypeScript/production build and ESLint passed.
- Discovery increment: the sidebar and dashboard "Explore all" action now open `/discover`; the page uses the public articles API for text search and offset pagination with loading, retryable error, and empty states. Frontend build and lint passed. Live API checks returned 12 results at offsets 0 and 12 (3,160 total) and matching search results. Browser navigation to `/discover` correctly redirects unauthenticated users to `/login`; authenticated page rendering was not tested because no browser session was available.
- Article-reading increment: story cards now open a protected `/articles/:slug` reader backed by the public article-detail endpoint. The reader safely renders article content as text, shows publisher/topics/date and an original-source link, and includes loading/error/retry states. Frontend build and lint passed; a live read-only detail request returned article content and publisher/topic data. Browser navigation to an article route correctly redirects unauthenticated users to `/login`; authenticated reader rendering was not tested because no browser session was available.
- Personalized-feed increment: the protected `/feed` route now calls the authenticated feed API and supports opaque-cursor pagination with load-more and retry states. Frontend build and lint passed; browser navigation to `/feed` correctly redirects unauthenticated users to `/login`. Authenticated feed rendering and cursor requests remain unverified because no browser session was available; no database changes were made.
- Dashboard-statistics increment: removed fabricated article-read, reading-time, bookmark, and topic-change values. The dashboard now displays real article-read, followed-topic, and saved-story counts from the authenticated `/account/stats` endpoint with loading/error/retry states. Frontend build and lint passed; authenticated browser rendering remains unverified.
- Password-change increment: added a form to the account-security page using `POST /account/password`, with client validation, API errors, session invalidation/sign-out handling, and a sign-in confirmation. Frontend build and lint passed; unauthenticated access to the account page redirects to `/login`. Password change was not submitted because no authorized test account was available; live password and session behavior remain unverified.
- Article engagement increment: added PostgreSQL read/bookmark tables and migration, authenticated CSRF-protected read and bookmark endpoints, bookmark status/listing, and per-account activity counts. The article reader records an open and supports save/remove; the Bookmarks page lists and removes saved stories; dashboard counts now come from the aggregate API. Frontend build and ESLint passed. Alembic reports one head, and the full migration chain plus account and engagement tests passed against disposable PostgreSQL/Redis containers on isolated ports. Tests verified repeat-write idempotence, per-user bookmark isolation, CSRF enforcement, and rejection of unpublished articles and articles from inactive publishers. The running shared services were not changed.
- Notifications and digest increment: added paginated notifications with unread counts, single/all mark-as-read actions, and a persisted email-digest opt-in screen using the existing account APIs. Frontend build and ESLint passed; isolated API tests verified pagination, unread transitions, per-user access, and digest preference updates. No shared services were changed.
- Administration increment: added an admin-only navigation entry and protected `/admin/users` route with paginated role filtering, role changes, and activate/deactivate controls. The UI disables self-modification, confirms deactivation, and surfaces API safeguards/errors. Frontend build and ESLint passed; the existing admin API test suite passed against isolated disposable PostgreSQL/Redis services. Admin browser actions were not live-tested.
- AI research increment: added semantic search and RAG question/answer forms with source links, groundedness labels, and explicit backend errors. Article reading now offers structured AI analysis; editors/admins can queue published articles for indexing. Frontend build and ESLint passed. Provider-dependent calls were not made because no authorized AI provider credential was available.
- Isolated integration increment: all 267 backend tests passed against fresh disposable PostgreSQL, Redis, and RabbitMQ services. Kafka topic creation was separately verified against a disposable single-node broker (both configured topics, three partitions each). The broker-to-database event path and external SMTP/AI providers were not exercised.
- Production template increment: added a separate production Compose topology, environment-variable template, external TLS proxy example, and deployment runbook. Compose configuration validates and exposes only the loopback web port; no production deployment or production services were started.
- Password length increment: registration and password changes now consistently enforce an 8-character minimum and 128-character maximum in backend schemas and frontend validation, labels, and browser constraints. Frontend build and ESLint passed; 28 auth/account backend tests passed against isolated disposable PostgreSQL and Redis, including acceptance at 8 characters and rejection at 7. Shared services were not used.
- Nginx recovery increment: configured the Compose web gateway to dynamically resolve Docker API service addresses so recreating healthy API containers does not leave Nginx proxying to stale IPs. Reproduced the 502 against the running gateway, confirmed the stale upstream addresses, and verified recovery after configuration reload.
- Frontend toast increment: added a shared accessible, dismissible, auto-expiring toast viewport and routed frontend API/action and form-validation failures through it instead of inline error placeholders. Retry controls remain available. Frontend production build and ESLint passed; a browser smoke test confirmed a registration validation failure appears as a toast with no inline alert.
- Changed backend files Ruff: passed.
- Backend test collection: 267 tests.
- Full backend test suite: 267 passed in 17.20s with disposable PostgreSQL/Redis/RabbitMQ; the entire migration chain also succeeded in that disposable database. Targeted Ruff passed for all changed backend code. Full-repository Ruff still reports 73 lint findings in pre-existing files; none are in the changed backend files.
