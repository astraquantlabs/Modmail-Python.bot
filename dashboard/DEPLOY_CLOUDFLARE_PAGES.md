# Deploy the Programming Bot dashboard with Cloudflare Pages

This is the **central dashboard** deployment profile. Cloudflare Pages hosts the React frontend. One separately hosted FastAPI control-plane API serves the dashboard and maintains the installation registry. Each Discord bot process, regardless of its hosting provider, makes an outbound WebSocket connection directly to that API.

Do not deploy one separate control plane per bot host if you want one shared dashboard. All bot installations must register with the same control-plane API and shared database.

## Architecture

- **Cloudflare Pages:** static React frontend and same-origin HTTP proxy for `/api/*` and `/auth/*`.
- **Central FastAPI API:** Discord OAuth callback, dashboard sessions, installation registry, server authorization, remote agent RPC and WebSocket endpoint.
- **Bot hosts:** normal discord.py bot process plus the optional outbound dashboard agent. Bot hosts do not need public inbound ports.
- **Database:** PostgreSQL is supported for shared installation registry, replay protection, OAuth state and encrypted sessions. SQLite remains available for single-instance development. The live WebSocket connection registry is process-local, so run one API instance until a shared agent-connection broker is added.
- **WebSocket:** agent connections go directly to the API origin using WSS. The Pages Function currently proxies HTTP API requests, not WebSocket upgrades.

## 1. Prepare the central API host

Use one Python-capable host for the central control plane. It must provide a persistent writable disk and a public HTTPS origin reachable by both Cloudflare Pages and the bot hosts. A Cloudflare Tunnel or a reverse proxy can provide HTTPS and WebSocket forwarding.

Install dependencies:

```bash
python -m pip install -r dashboard/backend/requirements.txt
```

Configure the API host's private environment:

- `DASHBOARD_ENABLED=true`
- `DASHBOARD_MODE=standalone`
- `DASHBOARD_ENV=production`
- `DASHBOARD_HOST=127.0.0.1` when a local tunnel/reverse proxy runs on the same host; otherwise bind to `0.0.0.0` and firewall the port to the trusted proxy
- `DASHBOARD_PORT=8081`
- `DASHBOARD_PUBLIC_URL=https://YOUR-PAGES-DOMAIN`
- `DISCORD_CLIENT_ID=YOUR_DISCORD_APPLICATION_ID`
- `DISCORD_CLIENT_SECRET=YOUR_PRIVATE_DISCORD_CLIENT_SECRET`
- `DISCORD_REDIRECT_URI=https://YOUR-PAGES-DOMAIN/auth/discord/callback`
- `OWNER_ID=YOUR_DISCORD_USER_ID`
- `SESSION_SECRET=` a cryptographically random value of at least 32 bytes
- `CSRF_SECRET=` a different cryptographically random value of at least 32 bytes
- `DASHBOARD_DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require` — recommended for hosted deployments; keep the URL private and use a least-privilege database role
- `DASHBOARD_DATABASE_TABLE_PREFIX=dashboard` — optional table namespace when sharing a PostgreSQL database with other deployments
- `DASHBOARD_DATA_DIR=` a persistent private directory, for example `/var/lib/programming-bot-dashboard` (used by the SQLite fallback)

The API's `DASHBOARD_PUBLIC_URL` is the browser-facing Pages origin. It is not the API origin. Store OAuth secrets, session secrets and database files only on the API host. Never put them in Git, Pages variables prefixed with `VITE_`, or browser code.

Start the central API:

```bash
python -m dashboard.backend.run
```

Keep one API instance running for now: agent WebSocket connections are currently held in that process. With `DASHBOARD_DATABASE_URL`, installation credentials, replay nonces, OAuth state and encrypted sessions are stored in PostgreSQL and survive API restarts or process replacement. OAuth access tokens are encrypted using AES-GCM with a key derived from the server-side session secret; OAuth state is stored as a SHA-256 digest and consumed atomically once. If `DASHBOARD_DATABASE_URL` is omitted, SQLite files under `DASHBOARD_DATA_DIR` are used and that directory must be persistent. PostgreSQL persistence alone does not make WebSocket connections multi-instance; a shared connection broker and routing layer are still required before adding API replicas.


## Hosting the central dashboard API on a panel (including HeavenCloud)

The central API is a separate long-running Python web service. A hosting panel is suitable only if the selected plan supports all of the following:

- A persistent Python process and the dashboard's Python dependencies.
- A public HTTPS URL routed to the API process.
- An allocated application port that can be configured with `DASHBOARD_PORT`.
- WebSocket pass-through for the agent endpoint (HTTPS/WSS).
- Persistent writable storage, or a separately managed PostgreSQL database.

### HeavenCloud / Pterodactyl-style panels

HeavenCloud's published FAQ says its bot services use a Pterodactyl-based panel, support Python, and allow file upload through SFTP with a configurable startup command ([HeavenCloud FAQ](https://billing.heavencloud.in/faq)). The FAQ does **not** establish that every bot-hosting plan provides a public HTTPS web route, a usable inbound application allocation, or WebSocket proxying. Confirm those capabilities with the provider before choosing a plan. If they are unavailable, use a VPS or another Python web-service host for the central API; ordinary bot hosting can still run the Discord bot agent.

If the plan supports the requirements above:

1. Create a separate application/server for the **central dashboard API**. Do not replace the normal Discord bot's startup command with the API command.
2. Upload the complete repository while preserving its directory structure (SFTP is suitable).
3. Set the server's working directory to the repository root, where the top-level `dashboard/` directory exists.
4. Install the API dependencies from the repository root:

   ```bash
   python -m pip install -r dashboard/backend/requirements.txt
   ```

5. Set the panel's startup command to:

   ```bash
   python -m dashboard.backend.run
   ```

6. Add the private environment variables listed in [Prepare the central API host](DEPLOY_CLOUDFLARE_PAGES.md#1-prepare-the-central-api-host). Set `DASHBOARD_MODE=standalone`, `DASHBOARD_HOST=0.0.0.0`, and `DASHBOARD_PORT` to the exact port allocated by the panel. Keep `DASHBOARD_ENV=production`.
7. Attach persistent storage for the configured data directory if using SQLite, or configure PostgreSQL with `DASHBOARD_DATABASE_URL` (recommended). Do not rely on an ephemeral container filesystem for SQLite data.
8. Configure the provider's HTTPS domain/reverse proxy to forward requests to the allocated port and preserve WebSocket upgrades. The public API origin must be HTTPS; do not expose the raw application port without the provider's supported proxy/security controls.
9. Test the API directly, then set Cloudflare Pages `API_ORIGIN` to that public API origin and redeploy the Pages frontend.

**Important:** The API currently keeps live agent WebSocket connections in process memory. Run exactly one central API instance; do not enable multiple replicas. A free hosting tier that requires periodic manual renewal is not suitable for an unattended production control plane. Review the provider's current renewal and uptime terms before relying on it.

These instructions are panel-neutral where provider-specific controls differ. Menu names, port allocation, domain routing, persistent-volume setup and WebSocket support must be confirmed in the hosting provider's own documentation or support channel.
## 2. Create the Cloudflare Pages project

In Cloudflare:

1. Open **Workers & Pages → Create application → Pages → Connect to Git**.
2. Select `astraquantlabs/Modmail-Python.bot`.
3. Select the development branch `feature/universal-dashboard-control-plane` for a protected preview deployment. Do not point production traffic at this branch without review and explicit release approval.
4. Set **Root directory (path)** to `dashboard/frontend`.
5. Set **Build command** to `npm run build`.
6. Set **Build output directory** to `dist`.
7. Leave the deploy command blank; this is a Pages static build, not a Wrangler Worker deploy command.
8. Use Node.js 20 or a newer supported LTS version.

## 3. Configure the Pages HTTP proxy

In the Pages project, open **Settings → Variables and Secrets → Production** and add:

- Variable name: `API_ORIGIN`
- Value: the central API origin only, for example `https://dashboard-api.example.com` (no path, query or trailing route)

Add it to Preview only if preview deployments should use a separate test API. The Pages Function forwards browser HTTP requests under `/api/*` and `/auth/*` to this origin.

The Pages Function does not currently proxy agent WebSocket upgrades. This is intentional: configure bot hosts to connect directly to the central API origin using WSS.

## 4. Configure Discord OAuth2

In the Discord Developer Portal, add this exact redirect URL:

`https://YOUR-PAGES-DOMAIN/auth/discord/callback`

It must exactly match the API host's `DISCORD_REDIRECT_URI`. The dashboard uses the Discord OAuth2 scopes `identify` and `guilds`.

## 5. Register each bot installation

1. Open the Pages dashboard and sign in with Discord.
2. Open **Installations** and register one installation for each bot process.
3. Save the installation ID and one-time agent token.
4. On that bot's own hosting provider, set the following private environment variables:
   - `DASHBOARD_AGENT_URL=https://dashboard-api.example.com` — the **API origin**, not the Pages domain
   - `DASHBOARD_INSTALLATION_ID=` the registered installation ID
   - `DASHBOARD_AGENT_TOKEN=` the one-time token
5. Install the optional agent dependency on that bot host:
   
   ```bash
   python -m pip install -r dashboard/agent-requirements.txt
   ```
6. Start the bot normally with `python main.py`.

When the three agent variables are present, the bot opens an outbound WSS connection, reports its guild IDs and supports the allowlisted dashboard operations. No inbound port is required on the bot host.

## 6. Verify before inviting users

- Open the Pages URL and confirm the landing page and nested routes load.
- Confirm `/api/v1/health` returns `{"status":"ok"}` through the Pages hostname.
- Sign in with a test Discord account.
- Register a test bot installation and confirm its agent status changes to connected.
- Confirm only servers where the signed-in account currently has Manage Server, Administrator or ownership permission are accessible.
- Confirm the agent reports the bot's current guild list.
- Read settings, update one AutoMod toggle and confirm it persists after reloading.
- Confirm configuration history records the actor and changed field.
- Confirm logout revokes the session.
- Check API and bot logs for errors; never publish tokens or secret values.

## Current release limitations

- PostgreSQL-backed shared persistence is implemented and covered by CI integration tests. The API still requires one control-plane instance because live agent WebSocket connections are process-local; multi-instance routing needs a shared connection broker.
- The agent supports authenticated heartbeats and allowlisted operations for health snapshots, server settings reads, AutoMod updates and configuration history. Broader moderation, security, staff, modmail and programming dashboard modules are not yet exposed through remote RPC.
- The browser currently supports overview, server selection, foundational AutoMod controls, configuration history and installation management.
- Do not claim production readiness until the remaining modules, database scaling, session hardening, deployment checks and security review are complete.
