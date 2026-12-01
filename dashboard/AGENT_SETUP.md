# Connecting a self-hosted bot to the dashboard

The dashboard API and the Discord bot may run on different providers. The bot-side agent makes an outbound WebSocket connection, so the bot host does not need a public inbound port.

## 1. Start the control-plane API

Install the backend dependencies:

```bash
python -m pip install -r dashboard/backend/requirements.txt
```

Configure the dashboard API using the variables in the dashboard deployment guide. At minimum, set:

- `DASHBOARD_ENABLED=true`
- `DASHBOARD_MODE=standalone`
- `DASHBOARD_PUBLIC_URL=https://your-dashboard.example`
- `DISCORD_CLIENT_ID` and `DISCORD_CLIENT_SECRET`
- `DISCORD_REDIRECT_URI=https://your-dashboard.example/auth/discord/callback`
- `SESSION_SECRET` and `CSRF_SECRET` (each at least 32 random bytes)
- `DASHBOARD_DATABASE_URL` to a private PostgreSQL connection URL for shared persistence (recommended for hosted control planes); if omitted, SQLite is used and the API must remain single-instance
- `DASHBOARD_DATABASE_TABLE_PREFIX` to a lowercase namespace for this dashboard deployment (optional; defaults to `dashboard`)
- `DASHBOARD_DATA_DIR` to a persistent writable directory when using SQLite

Run the API:

```bash
python -m dashboard.backend.run
```

With `DASHBOARD_DATABASE_URL`, installation credentials (as hashes), replay-protection nonces, digest-only OAuth login states and encrypted browser sessions are stored in PostgreSQL and shared across API process restarts. Without it, those stores use SQLite files under `DASHBOARD_DATA_DIR`, which must be persistent. OAuth access tokens are encrypted with AES-GCM; keep the session secret stable and private. Back up the database or SQLite data directory securely.

## 2. Register an installation

1. Sign in to the dashboard with Discord.
2. Open **Installations** and choose **Register installation**.
3. Copy the installation ID and agent token when they are shown. The token is displayed only once.
4. Store the token as a private environment secret on the host running the bot. Never paste it into a public channel, repository, screenshot or browser-side configuration.

The API endpoints are:

- `POST /api/v1/installations` — register; requires a session and CSRF token.
- `GET /api/v1/installations` — list only the signed-in user's installation metadata.
- `POST /api/v1/installations/{id}/rotate` — rotate the token; the new token is shown once.
- `DELETE /api/v1/installations/{id}` — revoke the installation.

## 3. Connect the bot process

Set these private environment variables on the machine/container that runs the bot:

- `DASHBOARD_AGENT_URL` — central API origin (not the Pages frontend URL), e.g. `https://dashboard-api.example.com`
- `DASHBOARD_INSTALLATION_ID` — installation ID from registration
- `DASHBOARD_AGENT_TOKEN` — one-time token from registration

Install the lightweight agent dependency on the bot host:

```bash
python -m pip install -r dashboard/agent-requirements.txt
```

Then start the bot normally:

```bash
python main.py
```

When all three agent variables are present, the bot starts its outbound WebSocket task automatically. It reports the guild IDs currently cached by discord.py, sends signed heartbeats, stays connected and reconnects with bounded exponential backoff. The token is sent only in the Authorization header, never in the URL. If the variables are absent, normal bot startup is unchanged.

For a transport-only connectivity check without a running bot runtime, `python -m dashboard.backend.agent_runner` can be used as a standalone heartbeat client. That standalone process reports no guild list and does not provide dashboard control actions.

## 4. Security and current limits

- Use HTTPS in production. Do not expose the bot token, Discord OAuth client secret, agent token, session secret or CSRF secret to the browser.
- Rotate the agent token immediately if it may have been exposed. The previous token becomes invalid.
- Revoke installations that are no longer in use.
- PostgreSQL persistence is available through `DASHBOARD_DATABASE_URL`; SQLite remains suitable for a single control-plane instance or processes sharing the same suitable SQLite file. The live WebSocket connection registry is still process-local, so keep one API instance until a shared agent-connection broker and multi-instance routing are implemented.
- The agent protocol supports signed heartbeats and a narrow allowlist of remote operations: health snapshots, server settings reads, AutoMod updates and configuration history. It does not execute arbitrary code or arbitrary Discord commands. Moderation actions, anti-nuke policy controls, staff administration, tickets and the remaining dashboard modules are not yet exposed through remote RPC.
- The agent reports the guilds currently cached by discord.py; the dashboard still rechecks the signed-in user's live Discord Manage Server/Administrator/owner permission on every server request. Registration alone does not grant a dashboard user access to a server.
