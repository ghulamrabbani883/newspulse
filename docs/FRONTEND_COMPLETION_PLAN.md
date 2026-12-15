# Frontend Completion Plan

Audit date: 2026-12-15

## Purpose and scope

This audit compares the backend HTTP routes and their role requirements with
the frontend routes, API clients, and forms. It identifies frontend work that
can use existing backend capabilities, plus integration limits that require a
backend contract first.

This plan has been implemented and re-audited. The progress and coverage
sections record completed frontend milestones, known verification limits, and
any remaining product or infrastructure work.

## Implementation progress

- **Milestone 1 — editorial access and navigation: complete.** The article
  management route and editorial navigation now allow editors and admins;
  user management remains admin-only. Frontend build and lint passed, and the
  existing admin browser session still sees the correct navigation. An
  editor-account browser check remains outstanding.
- **Milestone 2 — editorial topic and publisher management: implemented.**
  Editors/admins can create and edit topics and publishers, including
  activating/deactivating publishers. A protected paginated publisher listing
  includes inactive publishers so they can be reactivated.
- **Milestone 3 — topic following: implemented.** Members can browse topics,
  follow/unfollow them, and see their followed count; topic badges link to a
  Discover filter.
- **Milestone 4 — article-topic assignment: implemented.** Article
  create/edit forms load topics, preserve existing selections, and send
  `topic_ids`.
- **Milestone 5 — discovery and global search: implemented.** Search,
  topic/publisher/language filters, and pagination use shareable URL state;
  topbar search submits to Discover and its `⌘ K` shortcut focuses the field.
- **Milestone 6 — global notification count: implemented.** Sidebar and topbar
  badges use the unread-count API and update after read actions.
- **Milestone 7 — AI indexing status: implemented.** Index task states are
  persisted and exposed to editors/admins; the article page polls real
  queued/running/succeeded/failed states and supports status-check and
  re-queue actions.
- Frontend production build and ESLint pass. The complete migration chain and
  all 58 tests in `backend/tests/test_news.py` passed against isolated
  PostgreSQL/Redis services. A read-only authenticated browser check verified
  the Topics page/navigation, topbar search URL submission, and `⌘ K` focus
  behavior; no shared live data was changed. Runtime deployment and the
  authenticated editor-account browser check remain outstanding.
- **Topic catalog search follow-up — implemented.** Topic search now runs
  against the complete backend catalog (name, slug, and description) and
  pagination remains available for search results, including an empty page
  reached while paging. Frontend build/lint, the full `test_news.py` API test
  file, and the complete migration chain passed in isolated services. Ruff
  passed for the changed route/repository; `test_news.py` retains an existing
  import-order (`I001`) finding.

## Summary

The frontend already connects most of the main user journeys: authentication,
article discovery and reading, bookmarks, the personalized feed, account
security, admin user/article screens, notifications, digest preferences, and
AI research.

The previously missing editorial taxonomy, topic-following, article-topic,
publisher-management, discovery-search/filter, notification-badge, and
AI-indexing-status journeys are now implemented. Topic catalog search is
server-side across the full catalog. Backend runtime verification and
authenticated browser checks remain.

## Backend-to-frontend coverage

| Backend capability | Current frontend coverage | Remaining work |
| --- | --- | --- |
| Register, login, refresh, logout, current user | Login/register and auth context are wired. | No identified endpoint-backed gap. |
| Account sessions, password change, activity stats, reading events, bookmarks | Account security, dashboard stats, article reader, and Bookmarks page are wired. | No identified endpoint-backed gap. |
| Public articles: list, search, publisher/topic/language filters, detail | Discover exposes all filters and URL-backed search/pagination; topic labels link to filtered Discover; article detail and story cards are wired. | No known endpoint-backed gap. |
| Editorial articles: manage list, create/update, publish, archive, delete | Article management supports the full lifecycle, editors/admins can access it, and create/edit sends selected topic IDs. | No known endpoint-backed gap. |
| Publishers: list, create, update/activate | Active publishers feed article forms; a protected management listing exposes active and inactive publishers with create/edit/activate/deactivate UI. | No known endpoint-backed gap. |
| Topics: list, create, update | A topic catalog page supports server-side search across name, slug, and description, pagination, member follow/unfollow, and editor/admin create/edit; article/story topic labels link to Discover filters. | No known endpoint-backed gap. |
| User topic preferences: list, follow, unfollow | Members can browse topics, see follow state/count, and toggle follow state; preferences persist through existing APIs. | No known endpoint-backed gap. |
| Personalized feed | Authenticated cursor pagination is wired. | Followed topics now have a user-facing management flow; feed behavior remains backed by the existing API. |
| Admin users: list, update role/status | Admin user page covers the available routes. | No identified endpoint-backed gap. |
| Notifications: list, unread count, mark one/all read | Notifications page uses all four operations; sidebar and topbar show the global unread count and receive read-action updates. | No known endpoint-backed gap. |
| Digest preferences: get/update | Settings page is wired. | No identified endpoint-backed gap in the available preference API. |
| AI: semantic search, grounded ask, article intelligence, queue indexing | AI Research and article-level controls are wired. Index jobs persist status across API-queued and Kafka-triggered tasks, with an editor/admin status endpoint and article-page polling/retry UI. | Apply the new database migration to the runtime database and rebuild/restart API and worker services before using the status API; provider-backed execution remains environment-dependent. |
| Health/readiness | Operational endpoints only. | Correctly has no user-facing screen. |

### Additional frontend behavior gaps

- The topbar search now submits to Discover and implements its displayed
  `⌘ K` focus shortcut.
- Editorial article access is aligned: editors and admins can reach
  `/admin/articles`, while user management remains admin-only.
- There are no backend routes for profile editing, password reset, or email
  verification in the audited API. Those should not be represented as
  frontend-only work until corresponding backend contracts exist.
- Background infrastructure (Kafka, outbox, analytics consumers, and worker
  internals) is not itself a frontend feature and is excluded unless a
  user-facing workflow is later specified.

## Proposed execution order

### 1. Align editorial access and navigation — complete

- Define the role matrix from the backend: members can use reading and
  preference journeys; editors and admins can manage content, topics, and
  publishers; only admins can manage users.
- Expose editorial navigation to editors and admins, keep user management
  admin-only, and update route guards accordingly.
- Acceptance: an editor can open content-management routes and members cannot;
  admins retain all existing capabilities.

### 2. Add editorial topic and publisher management — implemented

- Add typed topic and publisher API clients for their existing list/create/
  update routes.
- Add editor/admin screens to browse, create, and edit topics and publishers.
- Include backend validation behavior in the UI: duplicate name/slug conflicts,
  URL validation, and publisher active/inactive state.
- Acceptance: changes persist after reload; inactive publishers are not offered
  for new article assignment; API errors use the existing toast pattern.

### 3. Complete topic following and preferences — implemented

- Add follow and unfollow methods using the existing user-preference endpoints.
- Add a member-facing topic discovery and “followed topics” management flow;
  show current follow state and make it reversible.
- Make topic labels on stories/articles link to the corresponding filtered
  Discover view.
- Acceptance: follow state survives reload, followed-topic counts update, and
  the For you feed reflects followed topics while retaining the backend’s
  latest-articles fallback when none are followed.

### 4. Connect topics to editorial articles — implemented

- Load the topic catalog into the article form.
- Add a multi-select topic control, send `topic_ids` on create/update, and
  preselect the article’s current topics while editing.
- Acceptance: topic assignments and removals persist, render on the article
  reader/cards, and are respected by public topic filtering.

### 5. Finish discovery and global search — implemented

- Add Discover filters for topic, publisher, and language using the existing
  article-list query parameters.
- Keep filters and search in the URL so direct links, refreshes, clear/reset,
  and pagination behave predictably.
- Wire the topbar search field to Discover and implement its displayed
  `⌘ K` shortcut, or remove the shortcut affordance if it is not supported.
- Acceptance: combinations of filters return matching results; changing a
  filter resets pagination; search and filters can be shared as a URL.

### 6. Surface notification unread state globally — implemented

- Use the existing unread-count endpoint for a badge on the navigation entry.
- Refresh/update the badge after marking one or all notifications read.
- Acceptance: the badge remains correct across navigation and clears when
  unread notifications are marked read.

### 7. Add AI indexing progress — implemented

- Persist an authorized job state for each indexing task, including
  queued/running/succeeded/failed states, and update it from Celery workers.
- Expose the task state to editors/admins and poll it from the article reader.
- Acceptance: the UI reflects actual worker state and never treats “queued” as
  “indexed.”

## Cross-cutting completion checks

- Preserve the existing API client’s authentication, refresh, and CSRF behavior.
- Enforce backend-equivalent role access in both navigation and route guards.
- Every new screen has loading, empty, retryable error, and success states;
  mutations report errors through toasts and do not display false success.
- Verify persistence by reloading after topic follows, taxonomy edits, publisher
  state changes, and article-topic assignments.
- Add focused tests for new API request shapes, role gating, form serialization,
  URL/filter behavior, and unread badge updates.
- Frontend build and lint passed. Run backend API/worker tests and apply the
  migration against isolated services, then authenticated browser checks for
  member, editor, and admin roles.

## Existing capabilities not counted as remaining work

The audit found frontend integrations for authentication, article reading,
bookmarks, cursor-based feed pagination, password/session management, account
statistics, admin user management, article lifecycle actions, notifications,
digest preferences, semantic search, RAG questions, article intelligence, and
indexing queue submission. Existing tests and documentation identify some live
provider or mutation paths as not integration-verified; those are verification
items, not missing screens.
