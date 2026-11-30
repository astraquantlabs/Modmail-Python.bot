# Programming Bot Dashboard Implementation Plan

> **For agentic workers:** Use the host's available task-by-task implementation workflow. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a secure, self-hostable Programming Bot dashboard and public project website in the existing repository, preserving current bot installations while supporting integrated and separated deployments.

**Architecture:** Add a React/TypeScript/Vite frontend and a Python FastAPI dashboard API alongside the existing discord.py application. Keep each installation's Discord application credentials, session keys, database and bot token local to that installation; secrets are supplied through environment variables or the host's secret store. Preserve the existing JSON/SQLite snapshot stores for the compatible single-process profile; introduce a separately designed transactional persistence interface before enabling multi-service PostgreSQL deployments.

**Tech Stack:** Python 3.10+ (existing bot compatibility baseline), discord.py, FastAPI, Pydantic, React, TypeScript, Vite, Tailwind CSS, shadcn/ui/Radix, Lucide React, Recharts, pytest, frontend unit/component tests, Playwright, PostgreSQL, Redis-compatible queue, Docker Compose, Cloudflare Pages/Workers routing.

## Global Constraints

- Preserve existing bot commands, cogs, startup behavior, supported environment variables, JSON and SQLite data.
- Do not claim the current JSON/SQLite snapshot store is safe for multiple processes or writers.
- Do not expose bot tokens, OAuth client secrets, database URLs, HMAC keys, encryption keys or session secrets to browser code, public API responses, logs, telemetry or Git.
- Each self-hosted installation supplies and controls its own Discord application credentials and secrets. No shared central credentials or project-owner database is required.
- Discord OAuth2 uses `identify` and `guilds`; OAuth2 identity alone does not grant server administration.
- Enforce authorization server-side on every protected request, background job, SSE subscription, search result and guild-scoped data access. Deny by default and prevent cross-guild access.
- Keep global Bot Owner authority bound to the existing server-side `OWNER_ID`; server roles cannot grant global owner privileges.
- Keep the bot runtime on Python-compatible hosting. Cloudflare Pages/Workers may host the frontend and edge routing but do not replace the discord.py gateway process or FastAPI runtime.
- Preserve the root MIT license, copyright notices and third-party licenses. Do not claim website terms override MIT permissions.
- Public Rules, Terms of Service, Legal/Privacy pages and project links must be reachable without dashboard login.
- Public project links: GitHub `https://github.com/astraquantlabs/Modmail-Python.bot`; support server `https://discord.gg/P8jVhGmsnb`; Python D.S website `https://python.discordserver.workers.dev/`.
- Do not merge, close or otherwise alter existing pull request #4 without separate explicit permission.
- Each phase is gated by tests, review and the user's explicit approval before the next phase.
- Proposed paths below are new paths unless identified as existing. Confirm actual repository conventions before creating them.

---

## Repository baseline inspected

Observed existing paths and behavior:
- `main.py` starts `PyBot().run(TOKEN)`.
- `bot/core.py` defines `PyBot`, `setup_hook`, `close`, `health_snapshot()`, `runtime_stats()`, and the existing storage lifecycle.
- `bot/config.py` loads `.env` values and exposes bot configuration; `.env.example` documents current bot and runner variables.
- `bot/store.py` and `bot/sqlite_store.py` implement a state-dictionary snapshot interface. SQLite uses a single `bot_state` row and is documented as single-process.
- `requirements.txt` contains the bot runtime dependencies. `requirements-dev.txt`, `tests/`, and `.github/workflows/ci.yml` are existing development/CI conventions.
- `docs/SETUP.md`, `docs/SECURITY_MODEL.md`, `docs/OPERATIONS.md`, and the root `README.md` describe current self-hosting, security and persistence.
- `bot/config.py` currently contains the bot's community rules as a Python constant. Those rules must not be silently presented as legal terms for use of the software.
- The dashboard, OAuth2 integration, FastAPI service, React frontend and dashboard deployment configuration are not present in the inspected baseline.

## Task 1: Dashboard foundation, configuration isolation and secure OAuth2

**Files:**
- Create: `dashboard/backend/app/main.py`
- Create: `dashboard/backend/app/config.py`
- Create: `dashboard/backend/app/security/oauth.py`
- Create: `dashboard/backend/app/security/sessions.py`
- Create: `dashboard/backend/app/security/csrf.py`
- Create: `dashboard/backend/app/api/v1/health.py`
- Create: `dashboard/backend/tests/test_config.py`
- Create: `dashboard/backend/tests/test_oauth.py`
- Create: `dashboard/backend/tests/test_sessions.py`
- Create: `dashboard/backend/tests/test_csrf.py`
- Create: `dashboard/backend/requirements.txt`
- Create: `dashboard/backend/pyproject.toml` or an equivalent pinned backend dependency manifest, selected to match repository CI conventions.
- Modify: `.gitignore`
- Modify: `.env.example`
- Modify: `docs/SETUP.md`

**Interfaces:**
- Consumes per-installation environment settings: `DASHBOARD_HOST`, `DASHBOARD_PORT`, `DASHBOARD_PUBLIC_URL`, `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `DISCORD_REDIRECT_URI`, `SESSION_SECRET`, `CSRF_SECRET`, and `OWNER_ID`.
- Produces a FastAPI application factory `create_app(settings, services)`, OAuth callback/session service, and authenticated `GET /api/v1/health`.
- Reuses the existing `OWNER_ID` meaning; dashboard OAuth credentials are distinct from `DISCORD_TOKEN`.

- [ ] **Step 1: Add focused failing tests**

Test missing OAuth credentials, malformed redirect URI, invalid/expired/mismatched OAuth state, rejected callback errors, session expiry, logout invalidation, CSRF mismatch, missing CSRF token on state-changing requests, and health responses that contain no secrets.

- [ ] **Step 2: Verify the relevant failure**

Run: `python -m pytest dashboard/backend/tests/test_config.py dashboard/backend/tests/test_oauth.py dashboard/backend/tests/test_sessions.py dashboard/backend/tests/test_csrf.py -q`

Expected: tests fail because the dashboard modules and behavior do not exist.

- [ ] **Step 3: Implement the minimum behavior**

Create typed settings loaded from environment variables; reject missing production secrets and unsafe public URLs; implement Discord OAuth2 state validation, code exchange and identity retrieval; issue HttpOnly, Secure-in-production, SameSite cookies; enforce expiry, logout and CSRF validation; configure trusted proxy/origin handling explicitly. Do not log authorization codes, cookies, tokens or secret values. Add dashboard-specific keys to `.env.example` as blank placeholders and ensure `.env`, local databases, session stores, build output and generated secrets are ignored by Git.

- [ ] **Step 4: Verify the focused pass**

Run the same pytest command. Expected: all focused security/configuration tests pass, including assertions that no secret appears in responses or captured logs.

- [ ] **Step 5: Run the affected integration check**

Run: `python -m pytest -q` and the existing compile/lint commands from README. Expected: existing bot tests remain green and importing dashboard modules does not start Discord or bind a network port.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add dashboard/backend .gitignore .env.example docs/SETUP.md
git commit -m "feat(dashboard): add secure backend and Discord OAuth"
```

## Task 2: Authorization, guild isolation and bot integration contract

**Files:**
- Create: `dashboard/backend/app/security/authorization.py`
- Create: `dashboard/backend/app/security/service_auth.py`
- Create: `dashboard/backend/app/services/bot_adapter.py`
- Create: `dashboard/backend/app/api/v1/servers.py`
- Create: `dashboard/backend/tests/test_authorization.py`
- Create: `dashboard/backend/tests/test_guild_isolation.py`
- Create: `dashboard/backend/tests/test_service_auth.py`
- Create: `dashboard/backend/tests/test_bot_adapter.py`
- Modify: `bot/core.py` only after lifecycle integration tests demonstrate a safe, non-breaking seam.
- Modify: `docs/SECURITY_MODEL.md`
- Modify: `docs/SETUP.md`

**Interfaces:**
- Consumes authenticated Discord identity, current guild membership/permissions, bot guild presence, server-side `OWNER_ID`, and HMAC-signed internal service requests.
- Produces `AuthorizationService.require_guild_permission(user_id, guild_id, permission)`, `ServiceAuthenticator.verify(method, path, timestamp, nonce, body, signature)`, and a bot adapter contract for health, guild listing and explicitly allowlisted settings operations.
- The bot adapter must not write directly to JSON/SQLite files from another process.

- [ ] **Step 1: Add focused failing tests**

Cover global owner recognition, server owner access, authorized administrator access, moderator denial by default, Viewer read-only access, stale Discord permission denial, bot-not-installed behavior, cross-guild read/write denial, forged HMAC, altered body, stale timestamp, duplicate nonce, secret rotation overlap and unavailable bot service.

- [ ] **Step 2: Verify the relevant failure**

Run: `python -m pytest dashboard/backend/tests/test_authorization.py dashboard/backend/tests/test_guild_isolation.py dashboard/backend/tests/test_service_auth.py dashboard/backend/tests/test_bot_adapter.py -q`

Expected: tests fail before the authorization and adapter services exist.

- [ ] **Step 3: Implement the minimum behavior**

Define a permission matrix with deny-by-default defaults and document each operation. Re-check Discord permissions and bot installation on protected operations. Scope every repository/service query by authorized guild ID. Implement HMAC signing with method, canonical path, timestamp, nonce and body digest; reject stale and replayed requests. Keep the integrated single-process adapter separate from the future remote adapter. Determine exact FastAPI/discord.py lifecycle startup and shutdown using a testable adapter; do not block the bot event loop or start duplicate API servers. Keep service secrets installation-specific.

- [ ] **Step 4: Verify the focused pass**

Run the same pytest command. Expected: every unauthorized, cross-guild, replayed or forged request is denied; permitted requests return only the caller's authorized guild data.

- [ ] **Step 5: Run the affected integration check**

Run: `python -m pytest -q`. Expected: current bot startup, storage and command tests pass; adapter lifecycle tests prove clean startup/shutdown and no second writer is opened against the same data file.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add dashboard/backend bot/core.py docs/SECURITY_MODEL.md docs/SETUP.md
git commit -m "feat(dashboard): enforce RBAC and secure bot integration"
```

## Task 3: Frontend shell, public information pages and project navigation

**Files:**
- Create: `dashboard/frontend/package.json`
- Create: `dashboard/frontend/vite.config.ts`
- Create: `dashboard/frontend/tsconfig.json`
- Create: `dashboard/frontend/src/main.tsx`
- Create: `dashboard/frontend/src/app/App.tsx`
- Create: `dashboard/frontend/src/config/links.ts`
- Create: `dashboard/frontend/src/components/layout/PublicLayout.tsx`
- Create: `dashboard/frontend/src/components/layout/DashboardLayout.tsx`
- Create: `dashboard/frontend/src/pages/RulesPage.tsx`
- Create: `dashboard/frontend/src/pages/TermsPage.tsx`
- Create: `dashboard/frontend/src/pages/LegalPage.tsx`
- Create: `dashboard/frontend/src/pages/PrivacyPage.tsx`
- Create: `dashboard/frontend/src/pages/LoginPage.tsx`
- Create: `dashboard/frontend/src/pages/NotFoundPage.tsx`
- Create: `dashboard/frontend/src/styles/`
- Create: `dashboard/frontend/src/**/__tests__/`
- Create: `dashboard/frontend/index.html`
- Modify: `README.md`
- Create: `docs/website-content-review.md`

**Interfaces:**
- Consumes the versioned backend auth/session/health contract and centralized external link configuration.
- Produces public routes `/rules`, `/terms`, `/legal`, `/privacy`, `/login` and an authenticated dashboard route shell.
- External links are exactly: GitHub `https://github.com/astraquantlabs/Modmail-Python.bot`; Support Server `https://discord.gg/P8jVhGmsnb`; Python D.S Website `https://python.discordserver.workers.dev/`.

- [ ] **Step 1: Add focused failing tests**

Test all public routes load without login, the footer/navigation exposes all three exact external URLs with accessible labels, external links are clearly identified, unknown routes show a not-found page, mobile navigation is keyboard operable, and legal pages do not assert unsupported company/address/jurisdiction/compliance facts.

- [ ] **Step 2: Verify the relevant failure**

Run: `cd dashboard/frontend && npm ci && npm test -- --run`

Expected: test runner reports the missing frontend project/tests or failing route/link assertions before implementation.

- [ ] **Step 3: Implement the minimum behavior**

Build a responsive React/TypeScript shell with dark/light/system themes, accessible navigation, focus states, reduced-motion support and public pages. Keep the three external URLs in one typed config module. Rules must distinguish community conduct from software-use guidance. Terms must distinguish self-hosted MIT-licensed software from any future separately hosted service. Legal/privacy copy must distinguish operator-controlled self-hosted data from data collected by any central website/service. Reuse verified project rules as source material only after review; do not automatically repurpose the bot's Discord rules as software license terms. Mark legal copy for maintainer review before public release.

- [ ] **Step 4: Verify the focused pass**

Run: `cd dashboard/frontend && npm test -- --run`. Expected: route, exact-link, keyboard and content-boundary tests pass.

- [ ] **Step 5: Run the affected integration check**

Run: `cd dashboard/frontend && npm run build` and `python -m pytest -q`. Expected: production frontend assets build successfully and existing bot tests remain green.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add dashboard/frontend README.md docs/website-content-review.md
git commit -m "feat(dashboard): add public site and project information pages"
```

## Task 4: Overview and core server-management experience

**Files:**
- Create: `dashboard/backend/app/api/v1/overview.py`
- Create: `dashboard/backend/app/api/v1/settings.py`
- Create: `dashboard/backend/app/schemas/`
- Create: `dashboard/backend/tests/test_overview_api.py`
- Create: `dashboard/backend/tests/test_settings_api.py`
- Create: `dashboard/frontend/src/pages/OverviewPage.tsx`
- Create: `dashboard/frontend/src/pages/ServersPage.tsx`
- Create: `dashboard/frontend/src/pages/ServerSettingsPage.tsx`
- Create: `dashboard/frontend/src/components/charts/`
- Create: `dashboard/frontend/src/api/`
- Create: `dashboard/frontend/src/pages/__tests__/`

**Interfaces:**
- Consumes authenticated, guild-scoped bot adapter methods and typed Pydantic API schemas.
- Produces overview status, uptime, latency, shard/guild health where exposed; server listing; validated settings read/update; configuration change history.
- The TypeScript API client must derive from or be checked against the OpenAPI contract.

- [ ] **Step 1: Add focused failing tests**

Cover unavailable bot, starting/degraded status, unavailable host metrics, user with zero manageable guilds, bot absent from a guild, stale permission, malformed setting, forbidden setting, invalid channel/role reference, and configuration save failure without partial success.

- [ ] **Step 2: Verify the relevant failure**

Run focused backend pytest files and frontend page tests. Expected: API/client assertions fail before route and page implementations.

- [ ] **Step 3: Implement the minimum behavior**

Expose only non-sensitive metrics already available from `PyBot.health_snapshot()` and `runtime_stats()`; never show filesystem paths or secrets. Label unsupported host metrics as unavailable instead of fabricating values. Validate configuration against Discord permissions and existing bot setting schemas before applying. Persist changes only through the owning bot process in the integrated profile; return explicit restart-required state where relevant.

- [ ] **Step 4: Verify the focused pass**

Run focused pytest and frontend test commands. Expected: API and UI agree on success, validation failure, unavailable metrics and permission-denied states.

- [ ] **Step 5: Run the affected integration check**

Run: `python -m pytest -q`, `cd dashboard/frontend && npm test -- --run && npm run build`. Expected: backend regression suite and frontend production build pass.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add dashboard/backend dashboard/frontend
git commit -m "feat(dashboard): add overview and server management"
```

## Task 5: Phase 2 bot-management features, audit and moderation safety

**Files:**
- Create: `dashboard/backend/app/api/v1/moderation.py`
- Create: `dashboard/backend/app/api/v1/security.py`
- Create: `dashboard/backend/app/api/v1/modmail.py`
- Create: `dashboard/backend/app/api/v1/programming.py`
- Create: `dashboard/backend/app/api/v1/staff.py`
- Create: `dashboard/backend/app/services/audit.py`
- Create: corresponding backend tests under `dashboard/backend/tests/`
- Create: corresponding frontend pages/components under `dashboard/frontend/src/pages/` and `src/components/`
- Modify: existing bot service/cog files only through narrowly scoped adapters with regression tests.

**Interfaces:**
- Consumes the permission matrix and guild-scoped adapter from Tasks 1–4.
- Produces dashboard operations for moderation/AutoMod, anti-nuke/raid protection, modmail/tickets, programming tools, staff permissions, audit search/filter/export and configuration history.

- [ ] **Step 1: Add focused failing tests**

For every operation test authorized and unauthorized users, missing Discord permission, role hierarchy conflict, missing bot capability, invalid setting, duplicate request/idempotency, audit event creation, private transcript access, and cross-guild isolation. Destructive actions must require explicit confirmation and must not proceed after stale authorization.

- [ ] **Step 2: Verify the relevant failure**

Run the new focused backend test modules. Expected: tests fail until endpoint and adapter behavior is implemented.

- [ ] **Step 3: Implement the minimum behavior**

Expose only existing bot capabilities that have safe, testable interfaces. Do not execute submitted source code on the dashboard host. Re-check permissions immediately before mutation. Record actor, guild, action, outcome and timestamp without storing tokens or unnecessary private content. Keep transcript access private and retention-aware. Provide filtered audit exports only to authorized roles.

- [ ] **Step 4: Verify the focused pass**

Run all Task 5 focused tests. Expected: every guild-bound operation is isolated, every mutation is audited and denied operations have no side effects.

- [ ] **Step 5: Run the affected integration check**

Run full Python tests, frontend tests/build, and existing Discord staging checklist in `docs/TESTING.md`. Expected: existing commands behave as before and staged dashboard operations match the bot's Discord-side permission outcomes.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add dashboard/backend dashboard/frontend bot docs
git commit -m "feat(dashboard): add bot management and audit controls"
```

## Task 6: Phase 3 enterprise persistence, jobs, backup, monitoring, notifications, search and secrets

**Files:**
- Create: `dashboard/backend/app/persistence/`
- Create: `dashboard/backend/migrations/`
- Create: `dashboard/backend/app/jobs/`
- Create: `dashboard/backend/app/services/backup.py`
- Create: `dashboard/backend/app/services/monitoring.py`
- Create: `dashboard/backend/app/services/notifications.py`
- Create: `dashboard/backend/app/services/search.py`
- Create: `dashboard/backend/app/services/secrets.py`
- Create: matching tests under `dashboard/backend/tests/`
- Create: `dashboard/backend/Dockerfile`
- Create: `docker-compose.dashboard.yml`
- Create: `docs/DATABASE.md`, `docs/BACKUP_RECOVERY.md`, `docs/OPERATIONS_DASHBOARD.md`, `docs/SECRETS.md`

**Interfaces:**
- Consumes the Task 2 adapter contract and an explicitly versioned persistence interface.
- Produces transactional PostgreSQL repositories, optional Redis-compatible job queue, migration/backup/restore commands, monitoring/notification providers, permission-aware search, and encrypted secret storage.

- [ ] **Step 1: Add focused failing tests**

Cover migration from valid and malformed legacy data, unknown-field preservation, pre-migration backup, transaction rollback, concurrent writes, job retry/idempotency/dead-letter behavior, duplicate scheduler prevention, backup integrity/restore, notification deduplication, search permission filtering/deletion sync, key rotation and recovery failure.

- [ ] **Step 2: Verify the relevant failure**

Run focused persistence, migration, job, backup, search and secrets tests against disposable SQLite/PostgreSQL/Redis test services. Expected: tests expose missing transactional and recovery behavior before implementation.

- [ ] **Step 3: Implement the minimum behavior**

Do not adapt the snapshot store as if it were row-level concurrent storage. Design transactional tables and explicit transaction boundaries; use a migration tool with schema versioning and pre-migration backups. Keep JSON/SQLite single-instance profile supported. Make PostgreSQL/Redis optional dependencies for distributed deployments. Add bounded retries, idempotency and dead-letter handling. Backups must be consistent and restores must verify integrity before replacing live data. Encrypt secrets using a documented algorithm and key hierarchy; key loss/recovery risks must be explicit. Select and document SQLite-compatible and PostgreSQL-compatible search indexing without bypassing authorization.

- [ ] **Step 4: Verify the focused pass**

Run all focused service tests. Expected: migration/restore preserves source data, concurrent writes are consistent, retry behavior is bounded, and secret rotation/recovery tests pass.

- [ ] **Step 5: Run the affected integration check**

Run full Python tests and deployment integration tests using disposable PostgreSQL and Redis services. Expected: integrated JSON/SQLite deployment works without those services; distributed profile starts only when required services and credentials are configured.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add dashboard/backend docker-compose.dashboard.yml docs
git commit -m "feat(dashboard): add enterprise data and operations services"
```

## Task 7: Phase 4 advanced UX, SSE, accessibility, i18n and plugin trust

**Files:**
- Create: `dashboard/backend/app/api/v1/events.py`
- Create: `dashboard/backend/app/plugins/`
- Create: matching backend tests under `dashboard/backend/tests/`
- Create: `dashboard/frontend/src/i18n/`
- Create: `dashboard/frontend/src/hooks/useEventStream.ts`
- Create: plugin and customization UI under `dashboard/frontend/src/`
- Create: `docs/PLUGINS.md`, `docs/ACCESSIBILITY.md`, `docs/TRANSLATIONS.md`

**Interfaces:**
- Consumes the authenticated API, job status, search service and plugin manifests.
- Produces authorized SSE events with polling fallback, saved layouts/preferences, translation and RTL support, plugin lifecycle and signature/permission verification.

- [ ] **Step 1: Add focused failing tests**

Cover unauthorized SSE connection, cross-guild event leakage, reconnect limits, polling fallback, reduced motion, keyboard/screen-reader semantics, RTL layout, localized date/time/number formatting, invalid plugin signatures, revoked signer, undeclared permission, incompatible plugin version and plugin execution failure.

- [ ] **Step 2: Verify the relevant failure**

Run focused backend/frontend tests and accessibility automation. Expected: missing stream/plugin/accessibility behavior fails before implementation.

- [ ] **Step 3: Implement the minimum behavior**

Use SSE only for authorized event streams; use polling for metrics and fallback; retain REST for mutations. Verify plugin signatures and manifests before enable/update, require explicit administrator approval and clearly state that in-process Python plugins are trusted code, not sandboxed. Persist UI preferences separately from security policy. Add translation keys, RTL support and accessible chart summaries.

- [ ] **Step 4: Verify the focused pass**

Run stream/plugin tests, frontend tests and automated accessibility checks. Expected: no cross-guild event leakage, unverified plugins rejected, and critical keyboard/accessibility checks pass.

- [ ] **Step 5: Run the affected integration check**

Run complete backend/frontend tests and manual keyboard, screen-reader and RTL review. Expected: fallback behavior works when SSE disconnects and user preferences never change authorization.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add dashboard/backend dashboard/frontend docs
git commit -m "feat(dashboard): add live updates and extensible accessible UI"
```

## Task 8: Phase 5 deployment, documentation, hardening and release gates

**Files:**
- Create: `dashboard/frontend/public/_headers` or the supported Cloudflare headers configuration selected during deployment validation.
- Create: `wrangler.toml` or `wrangler.jsonc` only if required by the chosen Cloudflare deployment model.
- Create: `Dockerfile.dashboard` or service-specific Dockerfiles where needed.
- Create: `docs/DASHBOARD_DEPLOYMENT.md`
- Create: `docs/DASHBOARD_OAUTH.md`
- Create: `docs/DASHBOARD_USER_GUIDE.md`
- Create: `docs/RELEASES.md`
- Modify: `.github/workflows/ci.yml`
- Modify: `README.md`, `docs/SETUP.md`, `docs/SECURITY_MODEL.md`, `docs/OPERATIONS.md`
- Create: deployment, security and browser tests under `dashboard/`

**Interfaces:**
- Consumes all preceding phase deliverables and supported deployment profiles.
- Produces documented Cloudflare Pages frontend deployment, Python API/bot deployment, Docker Compose and manual self-hosting instructions, release checks and verified operational runbooks.

- [ ] **Step 1: Add focused failing tests**

Cover clean installation, missing/invalid environment variables, wrong OAuth redirect, insecure cookie/proxy configuration, secret leakage scans, dependency/security checks, build artifact routing, static asset fallback, API CORS/origin policy, backup restore, health checks, and end-to-end login/server access in a disposable Discord test setup.

- [ ] **Step 2: Verify the relevant failure**

Run deployment and browser tests against a clean environment. Expected: tests fail for missing deployment artifacts or misconfigured security headers/routing.

- [ ] **Step 3: Implement the minimum behavior**

Provide separate Cloudflare frontend and Python-compatible API/bot deployment paths; include environment templates with placeholders only; document each self-hoster's own Discord application setup and OAuth redirect configuration. Include Docker Compose and manual Python deployment. Keep Cloudflare Access optional and off by default for the public dashboard; application authentication remains mandatory. Add CI gates for backend tests, frontend tests/build, lint, dependency checks, secret scanning and selected coverage/performance thresholds. Do not publish legal copy until maintainer review is complete.

- [ ] **Step 4: Verify the focused pass**

Run all deployment and browser tests. Expected: clean setup succeeds using test-only credentials, public pages load, protected dashboard routes require Discord OAuth, and no private credential appears in built frontend assets or logs.

- [ ] **Step 5: Run the affected integration check**

Run repository CI locally where supported: `python -m compileall -q bot runner main.py dashboard/backend`, `python -m pyflakes bot runner main.py dashboard/backend`, `python -m pytest -q`, `cd dashboard/frontend && npm ci && npm test -- --run && npm run build`. Run Playwright end-to-end tests and disposable PostgreSQL/Redis integration checks in CI. Expected: all required gates pass; unsupported host metrics or optional services are reported as unavailable rather than fabricated.

- [ ] **Step 6: Commit the passing deliverable**

```bash
git add .github README.md docs dashboard Dockerfile.dashboard docker-compose.dashboard.yml
git commit -m "release(dashboard): harden deployment and publish self-hosting docs"
```

## Unresolved product/operational decisions

These decisions change externally observable behavior and must be settled before the affected task is implemented:

1. **Public legal copy:** the maintainer must approve the final Rules, Terms, Legal and Privacy text; the plan does not invent legal entity details, governing law, warranty disclaimers or compliance claims.
2. **Dashboard domain and OAuth redirect:** choose a stable public URL before registering exact Discord OAuth redirect URIs. A free provider subdomain can be used initially.
3. **Deployment target:** choose Cloudflare Pages plus Python hosting, Python-hosted frontend/API, or support both as first-class deployment paths. The architecture supports both, but initial release prioritization affects CI and deployment scope.
4. **Integrated API lifecycle:** validate whether the FastAPI app should run in the bot's asyncio lifecycle or as a coordinated local service; the current entry point is blocking and the selected integration must not create duplicate storage writers.
5. **Discord application model:** each self-hoster may use one Discord application for bot and OAuth2 or separate applications. The setup guide must document the chosen supported configuration without sharing the maintainer's credentials.
6. **SQLite search implementation:** select the built-in FTS option or a maintained dependency after testing the actual searchable record shapes; PostgreSQL search must have equivalent permission filtering.
7. **Secrets recovery custody:** choose whether the operator retains a recovery key, uses an external secret manager, or accepts documented unrecoverability if keys are lost.
8. **Release quality thresholds:** set exact coverage, performance budgets and supported Python/Node/PostgreSQL/Redis versions after baseline measurements and CI runtime review.
9. **Legal page publication gate:** decide who performs final legal review and whether the initial release ships with reviewed basic notices or with the Legal/Privacy pages marked as draft and not promoted as authoritative.

## Approval gates

- Approve this implementation plan before any dashboard implementation begins.
- After approval, implement Task 1 and present its tests, diff and deployment/security implications for review.
- Obtain explicit user approval at the end of each approved phase before proceeding to the next phase.
- Existing bot behavior, data and pull request #4 remain protected throughout.

## Additional approved requirement — AI helper footer and legal notice

The public dashboard shell must render a low-emphasis footer at the bottom of every public dashboard page, after the page content and public navigation links. Use small, readable text (do not make it hidden or inaccessible):

`AI helpers: ChatGPT (OpenAI) · Claude (Anthropic)`

Implementation constraints:
- Use text-only attribution; do not use OpenAI or Anthropic logos or copy their brand styling.
- Do not imply sponsorship, endorsement, certification, partnership, or official affiliation.
- The Legal page must contain the non-affiliation, trademark ownership, and no-guarantee-against-claims notice in Section 28.6 of the dashboard design specification.
- Clearly distinguish a product-name mention from a live integration. Do not claim either provider is integrated unless the code actually implements and documents it.
- The notice must not promise immunity from fines, takedowns, legal notices, or lawsuits. Final legal text requires review before public launch.

Acceptance checks:
- Footer appears at the bottom of public pages on desktop and mobile, in both light and dark themes.
- Text remains readable and keyboard/screen-reader accessible.
- Footer attribution is present once (no duplicate footer components).
- Legal page contains both the non-affiliation notice and the explicit no-guarantee clause.
- No third-party logos, misleading affiliation language, or unsupported integration claims appear.


### Additional requirement — Cloudflare footer credit

- Add `Powered by Cloudflare` as the final footer line, below the AI-helper attribution.
- Render only when the public site is actually deployed/served through Cloudflare; provide a setting or documented override for non-Cloudflare self-hosting.
- Text-only, accessible, and no implication of endorsement or sponsorship.
- Verify footer order and responsive behavior in desktop/mobile and light/dark themes.
