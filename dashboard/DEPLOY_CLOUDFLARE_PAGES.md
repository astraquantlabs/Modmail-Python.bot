# Deploy the Programming Bot frontend to Cloudflare Pages

This deployment hosts the React frontend on Cloudflare Pages and keeps the Discord bot,
FastAPI dashboard API, bot token, OAuth client secret, and session secrets on your own
server. A Pages Function proxies only `/api/*` and `/auth/*` to that API, so browser
requests and the Discord OAuth callback remain on one origin.

## 1. Prepare the API host

Run the Discord bot on a Python-capable server you control. In integrated mode, the FastAPI
API starts in the same process as the bot, preserving the runtime bridge required for live
bot metrics and server settings. Make the dashboard port reachable from Cloudflare Pages
through HTTPS (for example, a Cloudflare Tunnel or a reverse proxy). Do not expose the
API's private environment file or bot token.

Configure the API environment:

- `DASHBOARD_ENABLED=true`
- `DASHBOARD_MODE=integrated`
- `DASHBOARD_ENV=production`
- `DASHBOARD_HOST=127.0.0.1` when a local reverse proxy or tunnel runs on the same host; otherwise use `0.0.0.0` and firewall the port so only the trusted proxy can reach it
- `DASHBOARD_PORT=8081`
- `DASHBOARD_PUBLIC_URL=https://YOUR-PAGES-DOMAIN`
- `DISCORD_CLIENT_ID=YOUR_DISCORD_APPLICATION_ID`
- `DISCORD_CLIENT_SECRET=YOUR_PRIVATE_DISCORD_CLIENT_SECRET`
- `DISCORD_REDIRECT_URI=https://YOUR-PAGES-DOMAIN/auth/discord/callback`
- `DISCORD_TOKEN=YOUR_BOT_TOKEN`
- `OWNER_ID=YOUR_DISCORD_USER_ID`
- `SESSION_SECRET=` a cryptographically random value of at least 32 bytes
- `CSRF_SECRET=` a different cryptographically random value of at least 32 bytes

Keep the two secrets distinct. Store them in the host's private environment/secrets manager,
never in Git, the Pages frontend, or a Vite `VITE_*` variable. The API host must use HTTPS
in production. The dashboard currently uses process-local sessions; run one API process
and understand that restarting it signs dashboard users out.

Start the bot normally so the integrated dashboard API starts with it:

```bash
python main.py
```

The API origin must be reachable from Cloudflare's edge. It must not be the Pages domain
itself, or the proxy would loop back to itself. Keep the bot process running; Pages does not
run the Discord gateway bot.

## 2. Create the Cloudflare Pages project

In the Cloudflare dashboard:

1. Open **Workers & Pages** and choose **Create application → Pages → Connect to Git**.
2. Select `astraquantlabs/Modmail-Python.bot`.
3. For a temporary test deployment, use the `feature/dashboard-phase-1` branch and protect the Pages site with Cloudflare Access or equivalent access controls. After the dashboard PR is approved and merged, use `main` as the production branch.
4. Set **Root directory (path)** to `dashboard/frontend`.
5. Set **Build command** to `npm run build`.
6. Set **Build output directory** to `dist`.
7. Save and deploy.

After the PR is approved and merged, change the production branch to `main`. Do not deploy
the draft branch as a public production dashboard before reviewing the PR and legal text.

## 3. Configure the Pages Function

In the Pages project, open **Settings → Variables and Secrets → Production** and add:

- Variable name: `API_ORIGIN`
- Value: the API origin only, such as `https://dashboard-api.example.com` (no path or trailing route)

Add the same variable to Preview only if you intentionally want preview deployments to
connect to a test API. Prefer a separate test bot and Discord application for previews.

The function forwards only `/api/*` and `/auth/*`. It does not proxy frontend assets or
ordinary React routes. Cookies and redirect responses are passed through, allowing the API
to set the dashboard session cookie on the Pages hostname.

## 4. Configure the Discord application

In the Discord Developer Portal, add this exact OAuth2 redirect URL:

`https://YOUR-PAGES-DOMAIN/auth/discord/callback`

The redirect URL must exactly match `DISCORD_REDIRECT_URI` on the API host. OAuth scopes used
by the dashboard are `identify` and `guilds`.

## 5. Verify before inviting users

- Open the Pages URL and confirm the landing page and nested routes load.
- Confirm `/api/v1/health` returns `{"status":"ok"}` through the Pages hostname.
- Sign in with a test Discord account.
- Confirm only servers where that account has Manage Server, Administrator, or ownership
  permission appear.
- Confirm the bot is installed in the test server before testing settings.
- Change one AutoMod toggle and confirm it persists after reloading.
- Confirm configuration history records the actor and changed field.
- Confirm logout revokes the session.
- Inspect browser and API logs for errors; never publish tokens or secret values.

## Architecture and limitations

Cloudflare Pages hosts the static frontend and runs the small same-origin proxy function.
The Python bot and FastAPI API remain self-hosted. Pages does not run the Python bot.
The API currently keeps OAuth sessions in process memory, so use one API instance and
expect sessions to expire on restart. Multi-instance/shared sessions, durable OAuth state,
and broader dashboard modules remain separate hardening work.
