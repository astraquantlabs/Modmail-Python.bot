# Programming Bot Dashboard — Design Specification

- **Status:** Approved design; implementation in progress on `feature/universal-dashboard-control-plane`
- **Date:** 2026-11-30
- **Repository:** `astraquantlabs/Modmail-Python.bot`
- **Target path:** `docs/specs/2026-11-30-dashboard-design.md`
- **Product:** Programming Bot Dashboard

## 1. Purpose

Design a secure, accessible, extensible management dashboard for Programming Bot. The dashboard will expose approved bot and server-management capabilities through a web interface while preserving the existing self-hosted Discord bot and its installations.

This document records the approved product and architecture decisions and the implementation scope. Implementation is underway on `feature/universal-dashboard-control-plane`; this specification is not evidence that the complete dashboard, every module, or production deployment is finished. Implemented behavior and remaining gaps are recorded in Section 26.

## 2. Goals

1. Give server owners and explicitly authorized administrators a responsive interface for managing supported bot features.
2. Provide one consistent API contract for integrated and separately deployed services.
3. Preserve current JSON and SQLite installations and support a safe path to PostgreSQL for distributed deployments.
4. Enforce authentication, authorization, server isolation, auditability and secret protection on the backend.
5. Support small self-hosted deployments without requiring every enterprise infrastructure component.
6. Provide a scalable path for independent bot, API, worker and database services.
7. Deliver accessible, localizable interfaces and a maintainable plugin extension model.
8. Implement in phases with explicit review and verification checkpoints.

## 3. Non-goals and boundaries

- The dashboard does not replace the Discord bot runtime. The discord.py bot must continue to run on a Python-compatible host.
- Cloudflare Workers are not a replacement for the continuously running Discord gateway client.
- The browser must never receive the Discord bot token, database credentials, HMAC signing secrets, encryption keys, or other server-side credentials.
- Dashboard access does not imply Discord Administrator permission and must not grant privileges the authenticated user does not possess.
- Plugin signatures establish package authenticity, not safety. Python plugins run as trusted code unless a separate sandboxing design is implemented.
- No particular guild count, throughput, uptime or performance level is guaranteed without measured benchmarks.
- The design does not authorize copying source code or assets from other projects. Existing licenses and third-party notices must be reviewed and preserved.

## 4. Current repository baseline and compatibility constraints

The repository currently contains a modular Python/discord.py bot. The inspected documentation describes:

- Python 3.10+ and a discord.py-based bot runtime.
- A single-process bot using an in-memory state-dictionary interface.
- JSON as the default persistence backend and an optional standard-library SQLite backend.
- SQLite transactional snapshot updates and JSON atomic writes.
- One bot process per JSON/SQLite data file; the current storage abstraction is not a multi-process or row-level ORM architecture.
- Existing cogs, services, optional isolated code runner, tests, setup instructions and operations documentation.
- An existing MIT license.

The dashboard, FastAPI API, React frontend, PostgreSQL backend, Redis queue, OAuth2 integration, Docker Compose dashboard stack and Cloudflare dashboard deployment are not established by this baseline. They are proposed additions.

Compatibility requirements:

1. Existing commands, cogs, bot startup behavior and supported environment variables must continue to work.
2. Existing JSON and SQLite data must not be silently discarded, overwritten or reinterpreted.
3. Migrations must validate source data, create recoverable backups and report failures honestly.
4. Existing storage paths and configuration defaults must remain compatible unless an explicit migration is approved.
5. The current snapshot persistence model must not be represented as safe for concurrent multi-process access.
6. PostgreSQL support must use an explicitly designed transactional persistence model with concurrency controls; it must not merely wrap the current snapshot API and claim distributed safety.
7. Preserve the repository's MIT license, copyright notice and all applicable third-party licenses and notices.
8. Do not merge, close or otherwise alter existing pull request #4 without separate explicit permission.

## 5. Users, access and roles

### 5.1 Eligible dashboard users

- The global Bot Owner, identified by the existing `OWNER_ID` configuration.
- Discord server owners.
- Server administrators and other users explicitly authorized for dashboard access by the server owner or an authorized administrator.

Being a moderator in Discord does not automatically grant dashboard access. Section-level roles can be delegated only within the eligible server authorization boundary.

### 5.2 Authentication

Use Discord OAuth2 as the sole normal-user login mechanism. No local passwords are planned.

Initial scopes:
- `identify`
- `guilds`

The backend must validate OAuth2 state, redirect URI, token exchange and session creation. OAuth2 scopes do not themselves prove that a user may administer a guild. The backend must evaluate the user's current guild ownership/permissions and bot installation state, and re-check authorization for every protected operation.

### 5.3 Global owner

The backend compares the authenticated Discord user ID with the server-side `OWNER_ID`. Only the matching identity receives global Bot Owner privileges.

- The owner identity is not editable through the browser.
- Server roles cannot grant global owner privileges.
- The owner may delegate limited permissions but cannot create another global Bot Owner through ordinary RBAC.
- The owner ID and related secrets must not be exposed to frontend code or public API responses.

### 5.4 RBAC

Provide customizable role-based access control with these default role templates:

- Bot Owner
- Server Administrator
- Moderator
- Viewer

Permissions are granular and may be customized by dashboard section and operation. All authorization is enforced server-side, regardless of whether a navigation item or control is hidden in the frontend.

Server-level permissions must never escalate to global privileges. Deny access by default. Every server-specific query, mutation, background task and search result must be scoped to the authorized guild.

## 6. Product sections and capabilities

The dashboard contains seven primary sections.

### 6.1 Overview

- Bot status, uptime, latency and shard health.
- Recent activity and security events.
- Health indicators and resource metrics when exposed by the host.
- Configurable dashboard widgets and historical charts.

### 6.2 Server management

- Prefix and supported server configuration.
- Welcome settings, logs, roles and channels.
- Server-specific configuration validation and change history.
- Clear indication of missing Discord permissions and unavailable features.

### 6.3 Moderation and AutoMod

- Moderation configuration and supported filters.
- Automation and punishment policy settings.
- Moderation history and relevant audit events.
- Permission checks and confirmations for sensitive actions.

### 6.4 Security

- Anti-nuke and raid-protection settings.
- Suspicious-activity events and security history.
- Security configuration and alert thresholds.
- No automatic attribution or punishment when the underlying evidence is insufficient.

### 6.5 Modmail and tickets

- Ticket and support configuration.
- Categories, staff settings and routing configuration.
- Ticket status and permitted transcript access.
- Private data access subject to role checks and retention policy.

### 6.6 Programming tools

- Supported programming utilities and developer-tool settings.
- Read-only project or GitHub integrations where supported by the bot.
- Clear separation between code analysis tools and the separately deployed isolated code runner.
- Dashboard operations must not execute untrusted submitted code on the bot or API host.

### 6.7 Staff and permissions

- Dashboard access grants and role assignments.
- Section-level permission management.
- Server-scoped access review.
- Audit history for permission changes.

## 7. Frontend and user experience

### 7.1 Technology

- React
- TypeScript
- Vite
- Tailwind CSS
- shadcn/ui and Radix UI
- Lucide React icons
- Recharts for data visualizations
- Custom components where needed

### 7.2 Visual and responsive design

- Professional blue/purple accent palette and subtle gradients.
- Dark and light themes, with dark as the initial default.
- System theme support.
- Responsive mobile, tablet and desktop layouts.
- Collapsible and searchable sidebar.
- Permission-aware navigation.
- Mobile navigation.
- Searchable settings, pinned pages, shortcuts and configurable navigation groups.
- Clear loading, empty, success and error states.
- Confirmation for dangerous or irreversible operations.

### 7.3 Personalization

- Custom accent colors.
- Rearrangeable widgets.
- Multiple saved layouts.
- Per-server dashboard presets.
- Administrator-defined default layouts.
- Per-user display preferences.
- Reset-to-default controls.

Personalization must not alter authorization or server security policy.

## 8. Accessibility and internationalization

Target WCAG 2.2 AA conformance.

Required capabilities:
- Keyboard navigation and visible focus.
- Screen-reader support and semantic controls.
- Accessible contrast and status announcements.
- Text alternatives and accessible data representations for charts.
- Reduced-motion support.
- Accessible forms, errors and confirmation dialogs.
- Translation-ready interface strings and a translation contribution workflow.
- Language selection and per-user language preferences.
- Right-to-left (RTL) layout support.
- Localized dates, times and number formats.

Conformance is a test target, not an assumed property of the selected component library. Validate with automated checks and manual keyboard and assistive-technology testing. Document known exceptions rather than claiming compliance without evidence.

## 9. Backend and API

### 9.1 Backend stack

Use Python FastAPI with Pydantic validation.

### 9.2 API contract

- Versioned REST API under `/api/v1/`.
- OpenAPI documentation.
- Type-safe TypeScript client generated or maintained from the API contract.
- Consistent response and error formats.
- Request size limits and input validation.
- Rate limits per user and per server, with stricter limits for sensitive operations.
- IP abuse detection and temporary throttling.
- Backend authorization on every protected endpoint.
- Security events for relevant abuse and denial events.

REST is responsible for commands and configuration mutations. Do not expose privileged bot operations through unprotected frontend-to-Discord calls.

### 9.3 Bot/API communication

The dashboard communicates through an authenticated backend API, not by directly editing database files.

Use HMAC-signed service-to-service requests with:
- Request signatures.
- Timestamps.
- Unique nonces.
- Replay protection.
- Secret rotation.

The bot and API may run together or separately. Define a stable internal API contract and explicit service ownership in the implementation plan. Do not assume that sharing a filesystem or database file is a safe service integration mechanism.

## 10. Live updates

Use a shared dashboard frontend with a central control plane and independently hosted bot agents.

- Bot agents initiate authenticated outbound WebSocket connections to the control plane. Self-hosted installations must not need publicly exposed inbound ports.
- WebSocket agent messages use HMAC authentication, timestamps, unique nonces, persistent replay prevention and per-installation credentials.
- The control plane routes requests to the correct installation and verifies guild authorization before dispatch.
- REST remains the browser-facing API for login, installation management, configuration and commands.
- The control plane may use polling or server-sent events for browser updates; this does not replace the required bot-agent WebSocket transport.
- Reconnects use bounded backoff, credential rotation and explicit connection state.
- No browser receives agent credentials, bot tokens or signing secrets.
- Every event and command is scoped to an authorized installation and guild.

## 11. Data and persistence architecture

### 11.1 Storage choices

- Preserve JSON for existing compatible installations.
- Preserve SQLite for single-instance deployments.
- Add PostgreSQL for shared and distributed deployments.
- Use one storage interface with backend-specific implementations and migrations.

### 11.2 Required redesign for PostgreSQL

The current JSON/SQLite snapshot store is not a safe shared multi-service persistence architecture. PostgreSQL support requires a deliberate transactional data model, including:

- Normalized or otherwise appropriately structured records for concurrent access.
- Transaction boundaries and isolation decisions.
- Concurrency/version handling for configuration updates.
- Database constraints and indexes.
- Migration versioning and rollback/recovery strategy.
- Process-safe access and explicit ownership of writes.
- Tested behavior under concurrent API, bot and worker activity.

Do not claim multi-service PostgreSQL support until these behaviors are implemented and tested.

### 11.3 Server isolation

- Every server-owned record and job must carry an explicit server/guild ownership relationship where applicable.
- Enforce authorization and guild scoping in application services.
- Use PostgreSQL row-level security where supported and appropriate.
- Add database constraints against invalid cross-server relationships.
- Provide equivalent application-level isolation for SQLite.
- Add automated cross-server isolation tests.
- Deny access by default.

## 12. Migrations, backups and recovery

### 12.1 Migrations

- Detect schema versions.
- Create a pre-migration backup.
- Validate source and destination data.
- Preserve unknown configuration fields; never silently discard them.
- Never overwrite a database without explicit authorization.
- Abort safely on invalid input or incomplete migration.
- Report migration outcome and provide recovery instructions.
- Test migration from supported JSON and SQLite installations to the new storage architecture.

### 12.2 Backups

- Scheduled and manual backups.
- Download capability for authorized users.
- Configurable retention.
- Integrity checks.
- Database-consistent backup procedures.
- Restore with explicit confirmation.
- Audit events for backup and restore operations.
- Private storage and restricted access.
- Secrets excluded by default unless a separately protected and explicitly enabled secret-recovery backup is designed.

Recovery must be tested for both SQLite and PostgreSQL. SQLite restore should follow a safe stopped-process procedure or a documented online backup mechanism. PostgreSQL backup consistency and restore verification must be documented.

## 13. Monitoring, logs and notifications

### 13.1 Monitoring

Expose, when the host makes them available:
- Bot readiness, uptime, latency and shard health.
- CPU, memory, disk and database health.
- Application errors and operational logs.
- Historical metrics and configurable retention.
- Configurable thresholds and alert severity.

Some hosting panels and restricted containers do not expose all host metrics. Display unavailable metrics as unavailable; do not invent or infer values.

### 13.2 Notifications

Support:
- Dashboard notifications.
- Discord webhooks.
- Email.
- Custom external webhooks.
- Escalation rules.
- Alert grouping and deduplication.
- Maintenance windows.
- Configurable thresholds and severity.

Notification credentials must be stored as secrets and redacted from logs.

### 13.3 Audit logs

Provide searchable audit records with filters by user, server, event type and date, plus CSV and JSON export.

Record, where relevant:
- Login/logout and session revocation.
- Permission changes.
- Configuration changes, including safe old/new values.
- Security events.
- Migrations.
- Backup and restore.
- Service configuration changes.

Never log access tokens, bot tokens, passwords, HMAC keys, encryption keys, session credentials or other raw secrets. Sensitive audit records require restricted access. Ordinary users cannot modify or delete audit events.

## 14. Sessions and application security

Use:
- HttpOnly and Secure cookies in production.
- Appropriate SameSite policy.
- CSRF protection for state-changing browser requests.
- Session expiration and secure logout.
- Active-session viewing.
- Individual and global session revocation.
- OAuth2 state validation and safe redirect handling.
- Rate limits and request-size limits.
- Server-side authorization for every protected operation.
- Safe error responses that do not disclose secrets or internal stack traces.

Session and cookie configuration must account for Cloudflare proxy and self-hosted deployment profiles without weakening production defaults.

## 15. Secrets management

Provide enterprise-oriented secrets management:

- Encrypted storage for sensitive credentials.
- Versioned encryption keys and key identifiers.
- Planned key rotation.
- Audit trails for secret access and administrative changes.
- Optional external secret-manager integration.
- Environment-variable and secret-file support for simple deployments.
- Redaction from logs, traces, error messages and API responses.
- Recovery procedures and protected key backups.

Encryption key management must be designed so that rotation can re-encrypt or safely unwrap existing secrets. Recovery must be tested. Losing the required encryption keys can make encrypted data unrecoverable; this risk must be clearly documented. External secret managers are optional, not mandatory for small self-hosted deployments.

## 16. Background task processing

Support enterprise distributed background processing for scheduled and long-running work:

- Redis-compatible task queue.
- Independent workers.
- Scheduled jobs.
- Job priorities.
- Retries with bounded backoff.
- Dead-letter queues.
- Distributed coordination.
- Job status, monitoring and recovery.
- Idempotency for jobs that may be retried.

Redis and distributed workers should remain optional for lightweight integrated deployments where practical. Do not run duplicate schedulers or workers without a coordination strategy. Job handlers must re-check authorization and preserve guild ownership context.

## 17. Enterprise search

Provide global, permission-aware search across supported dashboard content, including settings, tickets, moderation records and audit logs.

Capabilities:
- Indexed search.
- Advanced operators.
- Filters by server, date, category and status.
- Saved queries.
- Keyboard shortcut to open search.
- Search history where enabled.
- Configurable search retention.
- Authorization checks before returning every result.
- Index updates and deletion synchronization when source records change or expire.

Search indexing must not become an alternate path around access control. The implementation plan must select concrete indexing technologies that fit SQLite-only and PostgreSQL deployments; this specification does not mandate a separate search cluster.

## 18. Plugin architecture and trust

Provide a public plugin API with:
- Registration and lifecycle hooks.
- Version and dependency compatibility declarations.
- Permission declarations.
- Configuration schemas.
- Enable, disable and update controls.
- Error reporting and logging.

Plugin installation must support:
- Signed packages.
- Permission manifests.
- Explicit administrator approval.
- Allowlisting.
- Compatibility checks.
- Signature verification on updates.
- Rejection of unverified packages by default.

A valid signature does not automatically grant permissions. Python plugin code executing in-process is trusted code and may have access to the bot's privileges. This design does not claim that in-process plugins are sandboxed. Any future sandbox requirement needs a separate threat model and implementation design.

## 19. Privacy and telemetry

- Telemetry is disabled by default.
- Anonymous diagnostics may be sent only after administrator consent.
- Never transmit Discord message content, member data or private transcripts automatically as telemetry.
- Never include secrets, tokens or credentials in telemetry.
- Document data collected by each feature.
- Provide configurable retention.
- Provide data export and deletion controls where applicable.
- Keep dashboard analytics separate from diagnostic telemetry.

Retention and deletion behavior must be consistent across primary storage, audit logs, search indexes, backups and notification payloads. Legal and community-specific retention obligations must be configurable and documented rather than assumed.

## 20. Deployment architecture

Support three deployment profiles under one API contract.

### 20.1 Integrated profile — default for small installations

- FastAPI runs alongside the Discord bot in one Python application or coordinated process environment.
- SQLite is supported for a single-instance deployment.
- Background work can use lightweight local mechanisms where safe.
- Redis is optional.
- The integrated profile must not start multiple writers against the same JSON/SQLite data file.

### 20.2 Separate-services profile — larger deployments

- Discord bot, FastAPI API and background workers run as independent services.
- PostgreSQL provides shared transactional persistence.
- Redis-compatible queue supports distributed jobs.
- Services scale and restart independently.
- Service-to-service requests use the approved HMAC authentication model.

### 20.3 Hosting options

- Cloudflare-hosted frontend and edge routing/protection.
- Self-hosted frontend and API.
- Docker Compose deployment.
- Manual Python installation.
- Cloudflare configuration and deployment documentation.

Cloudflare Workers may provide routing, edge protection and HTTPS proxying. The discord.py gateway bot and FastAPI services remain on Python-compatible hosting. Do not expose bot tokens or database credentials to the browser.

Planned deployment artifacts include a Dockerfile, Docker Compose configuration, environment example, Cloudflare configuration, migrations and setup/upgrade/backup documentation. These artifacts do not currently exist solely because they are listed here.

## 21. Testing, quality and release gates

Require comprehensive testing across:
- Frontend components and interactions.
- Backend API and validation.
- Authentication and authorization.
- Database backends and migrations.
- Cross-server isolation.
- Backup and restore.
- Background jobs and retries.
- Search indexing and permission filtering.
- Plugin verification and permission enforcement.
- SSE authorization and reconnect behavior.
- Accessibility and localization.
- Deployment profiles and service integration.
- Security regression and abuse limits.
- Performance and load benchmarks.

Enforce code-coverage thresholds and performance budgets selected in the implementation plan. Critical security, migration, isolation or recovery failures block release. Do not weaken thresholds merely to make CI pass.

Use mandatory CI release gates and structured GitHub releases with Semantic Versioning, changelogs, migration notes, stable/prerelease channels, security advisories and a supported-version policy.

## 22. Documentation deliverables

Provide documentation for:
- Installation and deployment profiles.
- Environment variables and secret setup.
- Discord OAuth2 configuration.
- Dashboard user guide.
- RBAC and server isolation.
- API contract and service authentication.
- Database schema and migrations.
- Backup, restore and recovery.
- Plugin development, signing and trust.
- Monitoring, alerting and operations.
- Security model and privacy.
- Accessibility and translation contributions.
- Development, testing and contributing.
- Upgrades, rollback and troubleshooting.
- Release and supported-version policy.

Keep existing bot documentation accurate. Update it only as implementation makes new features available.

## 23. Phased implementation and approval gates

The complete approved scope is retained. Implementation is phased; each phase requires its own tests, review and explicit approval checkpoint before the next phase proceeds.

### Phase 1 — Universal control plane and authentication
- Shared dashboard frontend and central control-plane API.
- Discord OAuth2, persistent sessions and CSRF protection.
- RBAC and live server authorization.
- Multi-installation registry with owner-scoped registration, credential rotation and revocation.
- Outbound WebSocket agent protocol with HMAC authentication, timestamps, unique nonces and persistent replay prevention.
- Installation-to-guild mapping and strict tenant isolation.
- Official hosted control plane plus a self-hostable control-plane deployment profile.
- SQLite adapter for single-node/self-hosted use; PostgreSQL adapter for shared and distributed deployments.
- Reconnect handling, connection status and agent protocol version negotiation.
- Initial API contract and bot integration.
- Overview and foundational server management.
- Backward-compatible JSON/SQLite bot storage integration.

**Gate:** authentication, authorization, credential rotation, replay protection, installation ownership, guild isolation, session security, existing bot regression and data compatibility tests pass.

### Phase 2 — Core bot management
- Moderation and AutoMod.
- Security and anti-raid.
- Modmail and tickets.
- Programming tools.
- Staff and permissions.
- Audit events and configuration history.

**Gate:** feature tests, permission checks, guild isolation and audit coverage pass.

### Phase 3 — Enterprise infrastructure
- PostgreSQL transactional persistence.
- Distributed task processing and Redis integration.
- Backups and recovery.
- Monitoring and notifications.
- Search indexing.
- Secrets management.

**Gate:** concurrency, migration, recovery, key rotation, job reliability and data-isolation tests pass.

### Phase 4 — Advanced dashboard experience
- Browser live updates using SSE or polling where useful; bot-agent transport remains WebSocket.
- Accessibility and localization.
- Plugin management and trust controls.
- Advanced customization.
- Enterprise search features.

**Gate:** accessibility, translation, RTL, stream authorization, search authorization and plugin security tests pass.

### Phase 5 — Production hardening and release
- Security and privacy review.
- Load and performance testing.
- Deployment verification.
- Documentation completion.
- Release packaging and migration notes.

**Gate:** all critical CI, security, recovery, compatibility and deployment checks pass; release readiness is reviewed and approved.

Do not begin a later phase while a critical gate in the current phase is failing. The user must be given a clear checkpoint and asked to approve progression.

## 24. Decisions intentionally deferred to the implementation plan

The product architecture is approved, but detailed engineering choices still require repository-aware design and validation. The implementation plan must resolve at least:

1. Exact FastAPI lifecycle and process integration for the integrated deployment.
2. Internal bot/API command and event contract, including ownership and idempotency.
3. Concrete PostgreSQL schema, transaction boundaries, isolation and migration tooling.
4. Concrete Redis queue and scheduler implementation, including optional-dependency behavior.
5. Search indexing technology for SQLite and PostgreSQL profiles.
6. Encryption algorithm, key-encryption hierarchy, rotation procedure and recovery-key custody.
7. OAuth2 callback, allowed origins, session domain and reverse-proxy configuration.
8. Metrics storage and retention strategy.
9. Exact RBAC permission matrix and safe default role grants.
10. Data retention/deletion semantics across source records, audit records, indexes and backups.
11. CI coverage thresholds, performance budgets and supported deployment matrix.

These are not reasons to weaken the approved requirements. They are implementation details that must be decided with evidence, tested and documented before coding the affected components.

## 25. Acceptance criteria for the overall product

The dashboard is not considered production-ready until:

- Existing bot installations and data remain compatible or have a tested, documented migration path.
- OAuth2, sessions, CSRF and server-side authorization are verified.
- Cross-server access tests demonstrate isolation.
- The PostgreSQL implementation is safe for concurrent service access.
- JSON and SQLite single-instance behavior remains supported.
- Secrets are never exposed to browser code or logs.
- Key rotation and recovery are tested.
- Backups and restores are verified.
- Background tasks are recoverable and safe to retry.
- Search results and live events enforce authorization.
- Plugins are verified and permission-gated, with trust limitations documented.
- Accessibility and localization are tested against the stated targets.
- Deployment profiles and documentation are verified.
- Critical CI and security release gates pass.

## 26. Approval and implementation status

This specification records the user's approval of the complete dashboard design through Step 43. Implementation is authorized on the isolated development branch.

**Current branch:** `feature/universal-dashboard-control-plane`.

**Implemented on this branch:**
- HMAC-signed agent messages with timestamp checks, nonce replay prevention, persistent SQLite nonce storage and protocol version 1.
- Owner-scoped installation registration, hashed agent credentials, one-time token display, credential rotation and revocation.
- A versioned WebSocket gateway and outbound bot-side agent integrated into the discord.py bot lifecycle.
- Signed request/response RPC with correlation IDs, per-installation connections and reconnect backoff.
- Agent-reported guild mapping; server operations re-check the signed-in user's live Discord guild permissions.
- Tenant-routing safeguards: agent dispatch re-checks the exact installation/guild authorization pair, and duplicate guild reports are treated as ambiguous instead of selecting an arbitrary installation; regression tests cover both cases.
- Allowlisted remote operations for health snapshots, server settings reads, AutoMod updates and configuration history. Arbitrary code and arbitrary Discord command execution are not exposed.
- Persistent SQLite and PostgreSQL dashboard sessions with AES-GCM-encrypted OAuth access tokens, signed session identifiers and CSRF tokens.
- Persistent, digest-only OAuth login state with atomic one-time consumption across SQLite and PostgreSQL; PostgreSQL state is shared across API processes.
- Installation-management UI, remote-agent status, foundational overview/server settings screens and configuration history.
- Seven-page Discord command help layout: four balanced public pages, two staff pages and one owner page.
- PostgreSQL adapters for installation registry, guild authorization, replay protection, OAuth state and encrypted sessions, with live PostgreSQL integration tests in CI.
- Configurable, validated PostgreSQL table namespaces so multiple dashboard deployments can share one database without colliding.
- Cloudflare Pages central-control-plane deployment instructions and bot-agent setup documentation.

**Still required before the Phase 1 gate can pass:**
- Shared agent-connection broker and multi-instance WebSocket routing; live agent connections are currently process-local, so the API must run as one instance.
- Broader RBAC/tenant-isolation integration coverage and end-to-end tests exercising the real WebSocket server and bot client together.
- Protocol negotiation beyond the current fixed protocol-version check.
- Security review of credential lifecycle, session behavior, proxy configuration and RPC authorization.
- Multi-host deployment verification after the shared agent-connection broker is implemented.

**Later phases still outstanding:** broad moderation controls, security/anti-raid controls, Modmail/ticket management, programming dashboard modules, staff permission management, distributed jobs, backups/recovery, monitoring/notifications, search, plugin management, accessibility/localization hardening and production load testing.

**Release status:** not production-ready and not deployed. The Cloudflare deployment guide is documentation only; no Pages project or API host has been deployed or changed in this work.

Changes remain isolated from `main`. Main remains untouched. Existing PR #14 remains open, draft and unmerged; it has not been modified by this implementation.

## 27. Project usage, attribution and anti-misrepresentation policy

This section records the project maintainer's intended-use guidance. It is not a replacement for, amendment to, or additional restriction on the repository's MIT License.

### 27.1 Intended uses

Programming Bot is provided as an open-source project for purposes including:
- Learning how a Discord bot is structured and how its features work.
- Programming assistance and developer-community support.
- Community management, moderation and member support.
- Self-hosting and operating the bot in a community.
- Contributing meaningful improvements to the upstream project.

Users are encouraged to retain project attribution and to contribute substantial improvements back where practical.

### 27.2 Attribution and honest representation

Users and redistributors must comply with the existing MIT License, including retaining the required copyright and permission notice in copies or substantial portions of the software.

Do not falsely claim to be the original creator or maintainer of Programming Bot. Do not imply that a fork, rebrand, derivative project or commercial offering is officially maintained, approved, sponsored or supported by AstraQuant Labs unless written authorization has been given.

When publishing a fork or derivative, clearly identify it as a fork or derivative, preserve applicable notices, and describe material changes honestly. Merely renaming the project, changing its appearance, or making superficial edits does not make someone the original author of the upstream project.

### 27.3 Commercial use and modification — MIT License clarification

The repository currently uses the MIT License. The MIT License expressly permits use, copying, modification, publication, distribution, sublicensing and sale, subject to its conditions. Therefore, this project guidance cannot prohibit commercial use, resale, modification or redistribution of MIT-licensed copies, and it must not be presented as doing so.

The maintainer does not endorse misleading repackaging, false authorship claims, removal of required notices, or claims of official affiliation without permission. Those concerns must be distinguished from activities that the MIT License permits.

If the project owner wants future releases to prohibit commercial use, prohibit modification, or impose other restrictions, that requires a deliberate licensing change for future contributions and releases, confirmation of rights in all included contributions and dependencies, and appropriate legal review. A new policy document cannot retroactively remove permissions already granted under the MIT License.

### 27.4 Scope

This guidance does not override:
- The root `LICENSE` file.
- Third-party licenses and notices.
- Rights already granted to recipients under applicable licenses.
- Any separate written agreement that is validly entered into by the relevant rights holders.

Do not describe this section as a new software license or as a legally enforceable non-commercial/no-modification clause. Its purpose is to communicate intended use, attribution expectations and the prohibition on misleading claims of authorship or official affiliation.


## 28. Public website pages, policies and project links

The public-facing website must include a clear public information area, accessible without dashboard login. Provide dedicated pages/routes for the following:

### 28.1 Rules

Publish a readable project/community rules page covering respectful conduct, lawful use, anti-abuse expectations, moderation boundaries, responsible use of bot features and support-server conduct. Rules for the Discord support community must be clearly distinguished from technical rules governing use of the software.

### 28.2 Terms of Service

Provide a Terms of Service page describing the terms applicable to use of the hosted dashboard, if a hosted service is ever offered, and the self-hosted software separately. Clearly distinguish the project software's open-source license from any terms governing a separately operated hosted service. Do not imply that website terms revoke permissions granted by the repository's MIT License.

### 28.3 Legal and privacy information

Provide a Legal page or legal-information hub with links or sections for:
- Project license and third-party notices.
- Privacy policy and data-handling disclosures.
- Attribution and trademark/affiliation clarification.
- Contact/support route for legal or security concerns.
- Any additional notices required by the actual deployment and jurisdiction.

Do not invent legal entity details, addresses, governing law, warranties, or regulatory compliance claims. Draft policy text must be reviewed before publication. The privacy policy must accurately describe what a self-hosted operator controls versus what the project website or any centrally operated service collects. The public site must not claim that telemetry, analytics, cookies or data collection are absent unless verified in the implementation.

### 28.4 Project and community links

Display the following links in an accessible site navigation/footer area, with clear labels and appropriate external-link behavior:

- **GitHub repository:** https://github.com/astraquantlabs/Modmail-Python.bot
- **Support server:** https://discord.gg/P8jVhGmsnb
- **Python D.S website:** https://python.discordserver.workers.dev/

The support server and Python D.S website are external community/project resources, not authentication providers or required dependencies of the dashboard. Their availability must not be required for core dashboard functionality.

### 28.5 Link configuration and verification

Keep external destinations in a centralized site configuration where practical so maintainers can update them without editing multiple components. Validate links during release checks. Clearly identify external destinations and do not embed third-party pages in a way that leaks dashboard credentials or private data.

These public pages and links are part of the website scope and must be included in the frontend navigation/footer, responsive layouts, accessibility checks and documentation. They are public information pages; they do not require dashboard login.

### 28.6 AI-tool attribution and non-affiliation notice

At the very bottom of every public dashboard page, display a subtle, small-print footer line:

**AI helpers:** ChatGPT (OpenAI) · Claude (Anthropic)

The footer is an informational attribution only. It must not use either company's logo, trade dress, or visual identity in a way that implies sponsorship, partnership, certification, or endorsement. Link to official product/company pages only if those destinations are verified and the links are clearly external.

The Legal page must include a plain-language notice substantially equivalent to:

> **Third-party AI names and trademarks.** ChatGPT is a product name associated with OpenAI, and Claude is a product name associated with Anthropic. These names and any related trademarks belong to their respective owners. Programming Bot is an independent, community-developed project. It is not owned, operated, sponsored, endorsed, certified, or officially affiliated with OpenAI or Anthropic. Mentioning these products identifies optional AI helper tools or integrations only; it does not imply that either company has reviewed, approved, or supports this project.

> **No guarantee against legal claims or platform action.** This notice is intended to avoid confusion about affiliation and trademark ownership. It does not grant permission to use third-party marks, override another party's rights or terms, or guarantee that a rights holder will never raise a concern, send a notice, request a change, or take legal action. The project maintainer will review credible rights-holder concerns and make appropriate corrections where warranted.

Do not claim that adding a disclaimer makes the site immune from fines, takedowns, lawsuits, or other legal action. Do not state that OpenAI or Anthropic has approved the project. Do not claim the project uses either service unless an actual integration is implemented and documented. Distinguish a product mention from an active integration. Have the final legal text reviewed for the jurisdictions and deployment model before public launch.

### 28.7 Hosting platform footer credit

At the absolute bottom of the public site footer, after the AI-helper attribution, display the exact text **Powered by Cloudflare**. Treat this as a factual hosting/platform credit only when the deployed site is actually served through Cloudflare. Do not use Cloudflare logos or imply sponsorship, endorsement, certification, or partnership. If an installation is self-hosted without Cloudflare, omit this credit or allow the operator to disable it; never make a false hosting claim.
