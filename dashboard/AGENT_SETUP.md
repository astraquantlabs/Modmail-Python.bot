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
- `DASHBOARD_DATA_DIR` to a persistent writable directory

Run the API:

```bash
python -m dashboard.backend.run
```

Keep the data directory persistent. It stores installation credentials (as hashes) and replay-protection nonces. Back it up securely.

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

## 3. Run the outbound agent on the bot host

Set these private environment variables on the machine/container that runs the bot:

- `DASHBOARD_AGENT_URL` — dashboard origin, e.g. `https://your-dashboard.example`
- `DASHBOARD_INSTALLATION_ID` — installation ID from registration
- `DASHBOARD_AGENT_TOKEN` — one-time token from registration

Install backend dependencies on the bot host, then run:

```bash
python -m dashboard.backend.agent_runner
```

The agent connects using WSS for HTTPS dashboards, signs heartbeat messages with HMAC-SHA256, uses a fresh nonce for each message, and reconnects with bounded exponential backoff. It never puts the token in the URL.

## 4. Security and current limits

- Use HTTPS in production. Do not expose the bot token, Discord OAuth client secret, agent token, session secret or CSRF secret to the browser.
- Rotate the agent token immediately if it may have been exposed. The previous token becomes invalid.
- Revoke installations that are no longer in use.
- The current SQLite registry and nonce store are for a single control-plane instance or processes sharing the same suitable SQLite file. Do not horizontally scale this API until a shared transactional PostgreSQL adapter is implemented.
- The agent protocol currently accepts authenticated heartbeat messages only. It does not yet execute dashboard commands or stream full bot state. A successful WebSocket acknowledgement means the agent authenticated and reached the control plane; it does not mean every dashboard module is connected.
- Server-to-installation guild authorization and the browser installation-management screens are still being completed. Do not treat installation registration alone as authorization to manage a Discord server.
