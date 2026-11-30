# Setup and deployment

This guide covers creating the Discord application, installing Programming Bot, configuring it, inviting it to a server and running it on a host.

## 1. Requirements

- Python 3.10 or newer. Use a Python version supported by your host and the project's dependencies.
- A Discord account allowed to create applications and add bots.
- A terminal or a Python hosting panel.
- Persistent storage for the bot's data file or SQLite database.

## 2. Create the Discord application

1. Open the [Discord Developer Portal](https://discord.com/developers/applications).
2. Select **New Application** and choose any application name you prefer. Programming Bot is the project's default branding; the source code does not rename your Discord application or bot username.
3. Open the **Bot** page and create the bot user if necessary.
4. Under **Privileged Gateway Intents**, enable:
   - **Server Members Intent**
   - **Message Content Intent**
5. Copy the bot token and store it privately. Anyone with this token can control the bot. If it is exposed, reset it in the Developer Portal.

## 3. Invite the bot

1. Open **OAuth2 → URL Generator** in the Developer Portal.
2. Select the `bot` and `applications.commands` scopes.
3. Select only the permissions required by the features you plan to use. Common permissions include:
   - View Channels
   - Send Messages
   - Read Message History
   - Embed Links
   - Add Reactions
   - Manage Messages
   - Manage Roles
   - Manage Channels
   - Moderate Members
   - Kick Members
   - Ban Members
   - View Audit Log
4. Generate the invite URL and add the bot to your server.
5. Put the bot's role above the roles it must manage, but do not place it above trusted senior staff unnecessarily.

Do not grant Administrator merely to avoid configuring permissions. Some features will be unavailable if the corresponding permission is missing.

## 4. Download the project

Clone the repository:

```bash
git clone https://github.com/astraquantlabs/Modmail-Python.bot.git
cd Modmail-Python.bot
```

Alternatively, download the repository ZIP from GitHub and extract it. Keep the project structure intact; `main.py`, `requirements.txt`, `.env.example` and the `bot/` directory must remain together.

## 5. Configure environment variables

Create a file named `.env` in the same directory as `main.py`. Copy the contents of `.env.example` and edit the values:

```dotenv
DISCORD_TOKEN=your_real_bot_token
PREFIX=!
OWNER_ID=123456789012345678
DATA_FILE=data/pydis_data.json
STORAGE_BACKEND=json
SQLITE_FILE=data/pydis_data.sqlite3
```

Replace the example token and ID with your own values. To copy your Discord user ID, enable **User Settings → Advanced → Developer Mode**, then use **Copy User ID** on your profile.

Important settings:

| Variable | Purpose |
|---|---|
| `DISCORD_TOKEN` | Required Discord bot token |
| `OWNER_ID` | Your Discord user ID for owner-only bot controls |
| `PREFIX` | Prefix for prefix commands; defaults to `!` |
| `DATA_FILE` | JSON data file and legacy SQLite import source |
| `STORAGE_BACKEND` | `json` (default) or `sqlite` |
| `SQLITE_FILE` | SQLite database path |
| `DISABLED_COGS` | Comma-separated optional cogs to skip |
| `SHARDING_ENABLED` | `false` (default) runs one shard; `true` lets Discord.py request Discord's recommended shard count |
| `APPEAL_URL` | Optional appeal link for moderation messages |
| `INVITE` | Optional bot invite URL used by information commands |
| `SHUTDOWN_AFTER_HOURS` | Optional scheduled shutdown; `0` disables it |
| `HOSTING_URL` | Optional hosting/control URL used with scheduled shutdown |
| `GITHUB_TOKEN` | Optional read-only GitHub token for higher API rate limits; leave blank for public lookups |

The complete variable list and comments are in [.env.example](../.env.example). Do not upload your real `.env` file. Sharding is optional: keep `SHARDING_ENABLED=false` for ordinary hosting. Set it to `true` only when your bot has a reason to shard and your host can keep the additional gateway connections running. Auto-sharding uses Discord's recommended shard count; it is not a multi-process cluster and does not distribute the bot's in-memory state across machines. Startup validation checks the token placeholder, storage backend, owner ID, shutdown interval, URL settings and required file paths before attempting Discord login. Validation errors are printed without displaying secret values.

## Platform-specific setup

### Linux

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
git clone https://github.com/astraquantlabs/Modmail-Python.bot.git
cd Modmail-Python.bot
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

Keep the virtual environment and configured data directory on persistent storage. For production, use your operating system's service manager or a reputable process supervisor rather than relying on an open terminal.

### Windows

Install Python 3.10 or newer and Git. In PowerShell:

```powershell
git clone https://github.com/astraquantlabs/Modmail-Python.bot.git
cd Modmail-Python.bot
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py main.py
```

If PowerShell blocks virtual-environment activation, use Command Prompt and run `.venv\\Scripts\\activate.bat`, or invoke `.venv\\Scripts\\python.exe` directly.

### Android with Termux

Termux is suitable for experimentation, but Android may stop background processes and is not a reliable always-on production host.

```bash
pkg update
pkg install python git
git clone https://github.com/astraquantlabs/Modmail-Python.bot.git
cd Modmail-Python.bot
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

Keep the project and its `data/` directory in Termux's private home directory. Do not put the bot token in a public shared-storage folder. Android battery and background-process restrictions can interrupt the bot even when the code is healthy.

## 6. Install and start

From the project directory:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

If your system uses `python3`, substitute that command. Keep the process running and check the console for the successful login message. Slash commands are synced during startup and may take a short time to appear.

## 7. Configure the Discord server

1. Confirm the bot is online and has the permissions required by the features you want.
2. Run `$setup` in your server. The server owner or configured bot owner can open the setup panel.
3. Select the Staff role, Modmail category, transcript channel, moderation log, message log, trusted role and optional welcome channel as needed.
4. Use the panel's navigation controls to move between pages.
5. Save your selections, or use **Auto-create** to create supported roles and channels.
6. Read the result message and fix any missing-permission warnings.

Modmail requires a configured Modmail category. If no Staff role is configured, the bot uses its documented administrator/server-owner access rules.

## 8. Storage selection

JSON is the default and preserves compatibility with existing installations.

To use SQLite on a new or existing installation, stop the bot and set:

```dotenv
STORAGE_BACKEND=sqlite
SQLITE_FILE=data/pydis_data.sqlite3
```

On first startup, if the SQLite database has no state and the configured JSON file exists, the bot imports that JSON state. The original JSON file is left untouched as a pre-migration copy. After import, SQLite becomes the active source of truth; later SQLite changes are not written back to the old JSON file. Do not switch back to JSON expecting it to contain newer data.

Both storage backends preserve the existing state-dictionary API and are intended for one bot process per data file. On startup, the bot creates a timestamped backup in `data/backups/` (or beside your configured storage path) and keeps the newest seven. SQLite also runs an integrity check at startup. Review [Operations](OPERATIONS.md#data-safety-and-backups) for backup retention, manual backup, verification and restore guidance.

## 9. Hosting panel deployment

1. Upload the complete repository contents, not only `main.py`.
2. Install dependencies from `requirements.txt`.
3. Add environment variables in the host's configuration panel. Do not upload a public copy of your real token.
4. Set the startup command to `python main.py`.
5. Configure persistent storage for the `data/` directory or the path configured by `DATA_FILE` / `SQLITE_FILE`.
6. Start the process and inspect the logs for successful login and extension loading.

A host that deletes local files on restart is not suitable unless you attach persistent storage or use a supported external persistence design.

## 10. Developer toolkit

The programming toolkit commands do not execute submitted source:

- `!codecheck <python source>` or `/codecheck` — parse Python source and report syntax errors.
- `!formatcode <python source>` or `/formatcode` — format Python using Black when installed.
- `!explainerror <error text>` or `/explainerror` — explain common Python exceptions.
- `!snippet hello-python` or `/snippet` — show a reviewed reusable snippet.
- `!snippets` or `/snippets` — list available snippets.

Black is optional. Install it in the bot's active Python environment to enable formatting:

```bash
python -m pip install black
```

If Black is absent, the formatter command reports that it is unavailable; all other toolkit commands continue working.

Advanced commands include `!projectanalyze` (attach a ZIP), `!codereview`, `!gendocs`, `!dependencycheck`, `!regextest`, `!jsonformat`, `!yamlformat`, `!quiz`, `!quizanswer`, `!ghrepo`, `!ghissue` and `!ghpr`. These commands are documented in [Advanced programming toolkit](ADVANCED_PROGRAMMING.md). GitHub lookups are read-only. Set `GITHUB_TOKEN` only if you need a higher public API rate limit; use a token with read-only access and keep it private. YAML formatting is optional and requires `python -m pip install PyYAML`.

## 11. First commands to try

- `!help` or `/help` — open the help menu.
- `$setup` — configure server resources.
- `!mod` or `/mod` — open moderation tools, subject to permissions.
- `!automod` — inspect automod controls.
- `!raidmode` — manage raid mode.
- `!security` — inspect the security policy.
- `!poll question | option 1 | option 2` — create a poll.
- `!suggest idea text` — submit a suggestion.
- `!selfroles` — inspect self-assignable role commands.

Use `!help` for the command syntax currently loaded by your bot. Some commands are restricted to staff, managers or the bot owner.

## Troubleshooting

| Problem | What to check |
|---|---|
| Token missing | Ensure `.env` is beside `main.py` and contains a non-empty `DISCORD_TOKEN`, or set it in the host panel. |
| Prefix commands do not respond | Enable Message Content Intent in the Developer Portal, verify `PREFIX`, and check channel permissions. |
| Member and join events do not work | Enable Server Members Intent in the Developer Portal. |
| Slash commands are missing | Confirm the invite included `applications.commands`; inspect startup logs for sync errors. |
| `$setup` says owner only | Run it as the server owner or set the correct `OWNER_ID`. |
| Roles or channels cannot be created | Check Manage Roles / Manage Channels and the bot's role hierarchy. |
| Modmail does not open | Configure a Modmail category and check category permissions. |
| Settings disappear after restart | Configure persistent storage and keep the data path unchanged. |
| Anti-nuke cannot identify an actor | Grant View Audit Log. The bot intentionally avoids punishment when attribution cannot be verified. |

## Security checklist

- Never commit `.env`, tokens, database files, backups or private transcripts.
- Reset the bot token immediately if it is exposed.
- Grant only the Discord permissions required by enabled features.
- Keep moderation logs and Modmail transcripts private.
- Restrict access to data files and backups.
- Tell server members what information your server logs and define a retention policy.


## 12. Optional isolated code execution

Code execution is disabled by default and is not required to run the bot. Submitted programs are sent to a separately operated runner; the Discord bot process never executes user source code. Read the [self-hosted runner deployment guide](../runner/README.md) before enabling this feature.

The bot operator configures the provider in the bot host's environment:

| Variable | Purpose |
|---|---|
| `RUNNER_PROVIDER` | `disabled` (default), `external`, or `self_hosted` |
| `RUNNER_ENDPOINT` | HTTPS base URL of the runner API |
| `RUNNER_API_TOKEN` | Dedicated bearer secret shared with the runner; never reuse the Discord bot token |
| `RUNNER_TIMEOUT` | Provider request timeout in seconds (1–60; default 20) |

For a self-hosted runner, deploy it separately on a Linux host with Docker Engine. Do not deploy the runner on Android Termux, do not mount the Docker socket into the Discord bot, and do not expose an unauthenticated/plain-HTTP API to the public internet. Prefer rootless Docker and a private network or TLS reverse proxy. The runner guide explains image builds, resource ceilings, authentication and operational security.

Example bot environment (replace the URL and secret with your own values):

```dotenv
RUNNER_PROVIDER=self_hosted
RUNNER_ENDPOINT=https://runner.example.com
RUNNER_API_TOKEN=replace_with_a_random_secret_of_at_least_32_characters
RUNNER_TIMEOUT=20
```

After the provider is configured, a server manager must explicitly enable execution and choose the server policy. Examples using the default `!` prefix:

```text
!runner enable true
!runner access staff
!runner languages python,javascript,c,cpp,java
!runner role @PythonDevs true
!runner limits 10 50
!run python "print('hello')"
```

Equivalent slash commands are available where Discord has synced the hybrid command group: `/runner enable`, `/runner access`, `/runner languages`, `/runner limits`, and `/run`. Runner access defaults to staff; supported modes are `staff`, `roles`, and `everyone`. Role mode requires an explicit role allowlist. Code-block auto-submission is off by default and must be opted into with `!runner codeblocks true`. Only one complete fenced block with an allowlisted language label is considered; ordinary messages and attachments are not auto-executed.

Each server can enable a subset of Python, JavaScript, C, C++ and Java. Hard runner ceilings cannot be raised by server settings: 10 seconds, one CPU core, 64 processes, 16 KB combined output, 32 KB source, 16 KB stdin, 256 MiB memory for Python/JavaScript/C/C++, and 512 MiB for Java. The runner API also limits concurrent jobs. Per-user cooldown and per-guild hourly quota counters are in memory and reset when the bot restarts; they are not distributed quotas.

If the runner is unavailable or not configured, normal bot features continue to work. Do not enable execution until you have reviewed the trust boundary and host requirements in the runner guide.


## Optional dashboard (Phase 1 foundation)

The dashboard is a separate, opt-in service. Existing bot-only installations remain unchanged when `DASHBOARD_ENABLED=false` (the default). The dashboard frontend is in `dashboard/frontend`; the FastAPI service is in `dashboard/backend`. Keep the bot process running on a Python-compatible host. Cloudflare Pages/Workers can serve the built frontend and route API traffic, but they do not run the Discord gateway bot.

### Discord OAuth2 application

Each self-hosted installation must create or select its own Discord application in the [Discord Developer Portal](https://discord.com/developers/applications). Under OAuth2, add the exact callback URL:

`https://YOUR-DASHBOARD-HOST/auth/discord/callback`

Use the application's OAuth2 Client ID and Client Secret for the dashboard. These are separate from the bot token. Never publish or send the client secret, bot token, session secret or CSRF secret.

### Backend configuration

Set these values in the host's private environment configuration (not in Git):

```dotenv
DASHBOARD_ENABLED=true
DASHBOARD_MODE=integrated
DASHBOARD_ENV=production
DASHBOARD_HOST=127.0.0.1
DASHBOARD_PORT=8081
DASHBOARD_PUBLIC_URL=https://YOUR-DASHBOARD-HOST
DISCORD_CLIENT_ID=YOUR_APPLICATION_CLIENT_ID
DISCORD_CLIENT_SECRET=YOUR_APPLICATION_CLIENT_SECRET
DISCORD_REDIRECT_URI=https://YOUR-DASHBOARD-HOST/auth/discord/callback
SESSION_SECRET=GENERATE_AT_LEAST_32_RANDOM_BYTES
CSRF_SECRET=GENERATE_AT_LEAST_32_RANDOM_BYTES
OWNER_ID=YOUR_DISCORD_USER_ID
```

Generate independent random values for `SESSION_SECRET` and `CSRF_SECRET`. Keep the service behind HTTPS and a trusted reverse proxy. The current Phase 1 session and OAuth state stores are process-local; run one API process only. Multiple API replicas and persistent session storage are deferred to the later distributed-services phase.

Install the backend dependencies:

```bash
python -m pip install -r dashboard/backend/requirements.txt
```

With `DASHBOARD_MODE=integrated` (the default), start the bot normally using `python main.py`. The FastAPI dashboard starts inside the bot's asyncio process and reads the real `PyBot.health_snapshot()` data. Only the configured global Bot Owner can see global bot diagnostics; server-level access remains separately permission-checked.

For a separately hosted API, set `DASHBOARD_MODE=standalone` on the API host and run:

```bash
python -m dashboard.backend.run
```

Standalone mode does not share the bot process and therefore reports bot runtime metrics as not connected. Do not run both modes on the same host and port. The dashboard API binds to `DASHBOARD_HOST:DASHBOARD_PORT`. Keep it behind HTTPS and a trusted reverse proxy; do not expose the API directly to the public internet without a deployment-specific security review.

### Frontend development and build

```bash
cd dashboard/frontend
npm install
npm run test
npm run build
npm run dev
```

The production frontend build is written to `dashboard/frontend/dist`. Configure your edge/reverse proxy to serve the frontend and route `/api/v1/*` and `/auth/*` to the Python API. Set `VITE_CLOUDFLARE_HOSTED=true` at frontend build time only when the public frontend is actually deployed through Cloudflare. This controls the final text-only footer credit; self-hosted deployments should leave it unset or false.

### Current Phase 1 limits

- The dashboard supports Discord OAuth2 sign-in, profile retrieval, and discovery of servers where the user is owner or has Manage Server/Administrator permission.
- Server selection, live Discord permission rechecks, bot-installation detection and the integrated runtime overview are available.
- Server administrators can update the explicitly allowlisted AutoMod feature toggles. Every write requires the session CSRF token, a fresh Discord permission check, an installed bot runtime, strict boolean validation and a successful storage save.
- Dashboard AutoMod changes are recorded in a bounded, guild-scoped configuration history. The history stores actor IDs and changed field names, not OAuth credentials, bot tokens, message contents or Modmail transcripts.
- Other server settings remain read-only in this phase; do not assume that every setting shown in the snapshot can be edited from the dashboard.
- OAuth access tokens and sessions are held in process memory. Restarting the API signs users out.
- The public Rules, Terms and Privacy routes now contain project-specific baseline notices. A self-hosting operator must still adapt them to the actual hosting provider, enabled bot features, local legal requirements and retention practices before public production use. If `DISCORD_TOKEN` is configured in the bot/API host's private environment, the dashboard verifies bot installation through Discord; the credential is never returned to the browser. If it is absent, the dashboard reports `not_configured` rather than guessing.
- OAuth access is not proof that the bot is installed. The dashboard checks bot membership separately using the private `DISCORD_TOKEN` when available.

## Cloudflare Pages frontend deployment

The dashboard frontend is a Vite static site. Deploy it to Cloudflare Pages while keeping the Discord bot and FastAPI dashboard API on a Python-capable host. Pages Functions in `dashboard/frontend/functions/` proxy only `/api/*` and `/auth/*` requests to the API host. Browser cookies and CSRF headers are forwarded through the same-origin Pages URL; the bot token and OAuth client secret remain on the backend host.

### Cloudflare Pages project settings

Create a Pages project connected to this repository and use these exact build settings:

| Setting | Value |
|---|---|
| Framework preset | Vite |
| Root directory | `dashboard/frontend` |
| Build command | `npm run build` |
| Build output directory | `dist` |
| Node.js version | 20 |\n| Build variable | `VITE_CLOUDFLARE_HOSTED=true` |

In **Settings → Environment variables**, add the non-secret runtime variable `API_ORIGIN` for both Preview and Production environments. Also set the build-time variable `VITE_CLOUDFLARE_HOSTED=true` so the site displays its Cloudflare hosting credit. Its value must be the HTTPS origin of the publicly reachable FastAPI service, for example `https://dashboard-api.example.com`. Do not include a path, credentials, query string or trailing route. The Pages proxy rejects non-HTTPS public origins. HTTP localhost is accepted only for local development.

The API host must expose the FastAPI service through HTTPS, normally using a trusted reverse proxy in front of the bot host. Configure the proxy to forward `/api/*` and `/auth/*` requests to the integrated dashboard port. If the hosting panel requires the Python process to listen on all interfaces, set `DASHBOARD_HOST=0.0.0.0` and restrict direct access to that port at the host firewall; the public entry point should remain the HTTPS reverse proxy. Do not expose the raw Uvicorn port directly.

### Backend environment

On the Python bot host, set the dashboard public URL and Discord callback to the Pages domain (not the API origin):

```dotenv
DASHBOARD_ENABLED=true
DASHBOARD_MODE=integrated
DASHBOARD_ENV=production
DASHBOARD_HOST=127.0.0.1
DASHBOARD_PORT=8081
DASHBOARD_PUBLIC_URL=https://YOUR-PAGES-DOMAIN.pages.dev
DISCORD_REDIRECT_URI=https://YOUR-PAGES-DOMAIN.pages.dev/auth/discord/callback
```

Keep the existing per-installation `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `SESSION_SECRET`, `CSRF_SECRET`, `OWNER_ID` and private `DISCORD_TOKEN` values in the backend host's environment. In the Discord Developer Portal, register the exact Pages callback URL shown above. Never add bot credentials or OAuth secrets to Cloudflare Pages frontend variables, Vite `VITE_*` variables, repository files or browser code.

If you use a custom domain, replace the Pages domain consistently in `DASHBOARD_PUBLIC_URL`, `DISCORD_REDIRECT_URI` and the Discord OAuth2 redirect URL. Keep `API_ORIGIN` pointed at the backend HTTPS origin.

### Deploy and verify

1. Push the approved branch to GitHub and connect the repository to Cloudflare Pages.
2. Set the root directory and build settings from the table above.
3. Add `API_ORIGIN` to the Pages environment settings.
4. Configure the Python host and HTTPS reverse proxy as described above.
5. Deploy a Pages preview first. Check that `/` loads, static assets return successfully, and `/api/v1/health` returns `{"status":"ok"}` through the Pages domain.
6. Check `/auth/discord` redirects to Discord and that the callback returns to the Pages domain. Complete a sign-in test before inviting other users.
7. Confirm browser developer tools show no bot token, OAuth client secret, session secret or CSRF secret in frontend assets or responses.

Do not enable public production use until OAuth, session cookies, CSRF-protected settings updates, server permission checks, and backend availability have been verified on the actual hosting provider. Cloudflare Pages hosts the frontend and proxy functions; it does not host or keep the Discord gateway bot online.
