# Python D.S Bot

One bot built from three sources: your single-file `app.py` (Python-Discord style), the Tortoise bot, and the
Python D.S website (rules / FAQ wording). Every feature lives in its own file under `bot/cogs/` and is loaded
automatically - drop a new `.py` file with a `setup(bot)` function in that folder and it becomes a feature.

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env        # put your bot token in .env (DISCORD_TOKEN=...)
python main.py
```

1. In the Developer Portal enable **Server Members Intent** and **Message Content Intent**.
2. Invite the bot with these permissions: Manage Roles, Manage Channels, Kick, Ban, Moderate Members, Manage Messages,
   View Audit Log, Send Messages, Embed Links, Read History. Put the bot's role **above** the roles it should moderate.
3. In your server run `$setup` (server owner only) - see Setup below.

> Never commit `.env` or paste your token anywhere public. If it leaks, reset it in the Developer Portal.

## Setup

Put your bot token and your own Discord ID in `.env`. Then, in your server, the **server owner** (or the `OWNER_ID` user)
runs **`$setup`** and presses **Auto-create**: it makes the Staff role (or links your existing Staff/Moderator role), a
private **Bot Logs** category (`mod-log`, `message-log`, `modmail-logs`) and the **Modmail** category, and reports any missing
permissions. You can also pick your own roles/channels in the same panel. Nothing is created automatically.
Automod, anti-nuke and raid protection are enabled from the start. The balanced anti-nuke policy alerts at its threshold instead of automatically banning moderators. Server owners can explicitly enable high-confidence automatic bans or timeout containment.

## Complete setup and usage guide

This section explains how to create the Discord bot application, install the project, configure your server, and use its main features.

### Requirements

- Python 3.10–3.14; use a version supported by your hosting provider.
- A Discord account allowed to create applications and add bots to your server.
- Access to a terminal or a Python hosting panel.

### 1. Create the Discord bot

1. Open https://discord.com/developers/applications and select **New Application**.
2. Open the **Bot** page and add a bot user if one has not been created.
3. Under **Privileged Gateway Intents**, enable **Server Members Intent** and **Message Content Intent**.
4. Copy or reset the bot token. Keep it private; anyone with the token can control the bot.
5. Open **OAuth2 → URL Generator**. Select both the **bot** and **applications.commands** scopes.
6. Select the permissions listed below, generate the invite URL, and use it to add the bot to your server.

Required permissions depend on enabled features. Start with Manage Roles, Manage Channels, View Channels, Send Messages, Read Message History, Embed Links, Manage Messages, Kick Members, Ban Members, Moderate Members, and View Audit Log. Put the bot's role above the roles it must manage. Do not grant Administrator unless you intentionally want to give it broad access.

### 2. Download the project

Download the ZIP from https://github.com/astraquantlabs/Modmail-Python.bot and extract it, or clone it:

```bash
git clone https://github.com/astraquantlabs/Modmail-Python.bot.git
cd Modmail-Python.bot
```

Check that main.py, requirements.txt, .env.example, and the bot/ folder are together in the project root.

### 3. Configure the environment

1. Make a copy of .env.example and name the copy .env. It must be beside main.py.
2. Open .env and set DISCORD_TOKEN to your Developer Portal bot token.
3. Set OWNER_ID to your own Discord user ID. Enable **User Settings → Advanced → Developer Mode**, then use **Copy User ID** on your profile.
4. Keep PREFIX=! for the default prefix, or change it if needed. The setup command always uses $setup.
5. Save the file. Never upload your real .env file to a public repository.

Example .env values (replace the example token and ID):

```dotenv
DISCORD_TOKEN=your_real_bot_token
PREFIX=!
OWNER_ID=123456789012345678
DATA_FILE=data/pydis_data.json
```

Optional variables such as INVITE, APPEAL_URL, DISABLED_COGS, SHUTDOWN_AFTER_HOURS, HOSTING_URL, STORAGE_BACKEND, and SQLITE_FILE are explained in .env.example. JSON remains the default. To opt into SQLite, set STORAGE_BACKEND=sqlite; on first startup, the bot imports DATA_FILE into SQLITE_FILE without deleting or modifying the original JSON file.

### 4. Install and start

Run these commands from the project directory:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

Use python3 instead of python if that is the command installed on your system. Keep the process running. Check the console for the successful Discord login message. Slash commands are synced at startup and may take a short time to show.

### 5. Configure your Discord server

1. Confirm the bot is online and has the permissions listed above.
2. In your server, run **$setup**. Only the server owner or the user configured in OWNER_ID can open it.
3. Use the dropdowns to select your Staff role, Modmail category, transcript channel, moderation log, message log, trusted role, and optional welcome channel.
4. Use the arrow buttons to move between setup pages.
5. Press **Save** to store your selections, or **Auto-create** to create missing staff/modmail/log resources where the bot has permission.
6. Read the result message and resolve any missing-permission warnings.

Modmail will not work until a Modmail category is selected. If no Staff role is configured, only administrators and the server owner count as staff.

### 6. Use the commands

The default prefix is !. Slash commands are also available where supported. Begin with:

- **!help** or **/help** — open the three-page help menu (Public, Staff, Owner).
- **!help command** — show help for a command or cog; replace command with its actual name.
- **$setup** — open the server configuration panel (owner/server-owner only).
- **/mod** or **!mod** — open the moderation panel, subject to permissions.

Other common staff workflows:

- **!automod** — view automod controls; supported rules can be toggled with the command's subcommands.
- **!raidmode** — enable raid protection when needed.
- **!giveaway** — use the giveaway command group and its subcommands.
- **!welcomemsg** — manage the welcome message after choosing a welcome channel in $setup.
- **!staffperm** — configure separate staff roles for moderation, modmail, automod and community tools (Manage Server required).
- **!reply**, **!areply**, **!close**, **!block**, **!unblock**, and **!contact** — modmail staff commands.

Use !help or /help in Discord for the live command syntax and permission requirements. Some commands are staff-only or owner-only.

### 7. Set up and use Modmail

1. Run $setup and select a Modmail category and Staff role. Optionally select a transcript channel.
2. Save the settings, or use Auto-create to create missing resources.
3. A member who shares the server with the bot sends the bot a direct message.
4. The bot creates a private channel in the Modmail category. Staff can read and respond there.
5. Ordinary messages posted in the thread are internal staff notes; they are not sent to the member.
6. Use **!reply your message** to reply as yourself, or **!areply your message** to reply anonymously as Staff.
7. Use **!close optional reason** to close the thread. If a transcript channel is configured, the transcript is sent there.
8. Use **!contact @member** to open a thread with a member. Staff can use **!block @user** and **!unblock @user** to control modmail access.

### 8. Run it on a hosting panel

1. Upload the complete repository contents, not only main.py.
2. Install dependencies from requirements.txt.
3. Add DISCORD_TOKEN, OWNER_ID, PREFIX, and any other required settings in the panel's environment-variable section.
4. Set the startup command to **python main.py**.
5. Start the bot and check the console for a successful login.
6. Ensure the host keeps the data directory persistent between restarts.

### Storage, backups and troubleshooting

JSON remains the default storage backend. The default file is data/pydis_data.json; change it with DATA_FILE. For an optional SQLite backend, set STORAGE_BACKEND=sqlite and SQLITE_FILE=data/pydis_data.sqlite3. On first SQLite startup, the bot imports the existing DATA_FILE when present and leaves that JSON file untouched as a pre-migration copy. SQLite becomes the source of truth after import; the old JSON file is not kept in sync with later changes. Both backends store server settings, moderation cases, reminders, jail state, blocked modmail users, AFK data, and giveaways.

To back up data, stop the bot and copy the configured data file to a private location. To restore it, stop the bot and put the backup back at the configured path. Do not edit the data file while the bot is running.

| Problem | Check |
|---|---|
| Token missing | Confirm .env is beside main.py, named exactly .env, and contains DISCORD_TOKEN. |
| Prefix commands do not respond | Enable Message Content Intent, check PREFIX, and confirm the bot can read/send messages. |
| Member features fail | Enable Server Members Intent and restart the bot. |
| Slash commands are missing | Invite with applications.commands scope and check startup logs for sync errors. |
| $setup says owner only | Run it as the server owner or set your correct Discord ID in OWNER_ID. |
| Setup cannot create channels or roles | Check the bot's permissions and role hierarchy. |
| Modmail does not open | Configure a Modmail category and ensure the member shares the server with the bot. |
| Settings disappear after restart | Use persistent hosting storage and keep the DATA_FILE path between restarts. |

> **Security:** Never publish your bot token, .env file, private transcripts, or backup data. If the token is exposed, reset it in the Developer Portal.

---
## Automod (all on by default)

| Rule | What it does |
|---|---|
| secrets | removes Discord bot tokens / GitHub tokens / API keys and tells the user to reset them (never logged) |
| phishing | lookalike Discord/Steam domains and "free nitro" links: delete + 24h timeout (new members: ban) |
| @everyone | removes it; timeout (new members: ban) |
| files, links, invites | blocked file types, non-allowlisted links, other servers' invites |
| words | per-server blocked words (`!automod word add`), catches l33t-speak and stretched letters |
| mentions, formatting | mass mentions; zalgo, invisible characters, walls of line breaks |
| emoji, caps | 15+ emojis; shouting (code blocks and links are ignored) |
| raid | same message in 3 channels from a new member: ban |
| duplicates, spam | same message 4x in 30s; 6 messages in 5s |
| joinraid | 8 joins in 15s turns raid protection on for 10 min: brand-new accounts are kicked (`!raidmode`) |

Light violations delete the message and add a **strike**; strikes fade after 30 minutes and escalate automatically
(3 = 10 min timeout, 5 = 1 h, 8 = 24 h). Edited messages are re-checked. Staff, admins and the *trusted* role are exempt.
Every number lives in `bot/config.py`; any rule can be switched off with `!automod toggle <rule> off`.


## Security centre

The security cog adds per-server anti-nuke and raid settings. Existing JSON and SQLite installations receive safe defaults automatically; no external database or paid service is required.

- `!security` or `!security status` — view the current security policy.
- `!security mode monitor` — record and alert without automatic anti-nuke actions.
- `!security mode balanced` — use configured containment after verified thresholds.
- `!security threshold 3 10` — set the destructive-event threshold and time window.
- `!security trusted user add @member` / `remove @member` — manage trusted users.
- `!security trusted role add @role` / `remove @role` — manage trusted roles.
- `!security policy autoban on` — explicitly enable automatic bans for high-confidence, audit-correlated events. Use `off` to disable.
- `!security policy containment timeout` or `none` — configure threshold containment.
- `!security policy timeout 600` — configure the containment timeout in seconds.
- `!security policy raid 8 15` — configure the join-burst threshold and time window.
- `!security policy raidsettings 10 7` — set raid-mode duration in minutes and young-account screening age in days.
- `!security policy strikes 1800 3 600 5 3600 8 86400` — set strike expiry and threshold/duration escalation pairs.
- `!security logs 10` — view recent security events for this server.
- `!security test` — simulate a threshold decision; it never performs a Discord action.

Security configuration commands require **Manage Server**. Only the **server owner** can enable automatic permanent bans; any manager with Manage Server can disable them. Status, logs and simulations require the configured **Automod staff** permission. The balanced defaults are 3 verified destructive events in 10 seconds, no automatic bans, and no automatic timeout containment. Automatic bans require explicit owner opt-in and verified high-confidence attribution. Security trusted-user and trusted-role entries exempt those identities from anti-nuke and raid screening; the existing Automod trusted-role setting remains separate.

Anti-nuke correlates gateway events with exact audit-log targets before counting them. It detects channel creation/deletion bursts, role deletion, newly granted dangerous role permissions, mass bans/kicks and unauthorized bot additions. Webhook-change gateway events are logged for manual review only because Discord does not identify the actor in that event. If audit attribution or trusted-role membership cannot be verified, the bot does not automatically punish the actor.

Raid protection combines a server join burst with account age: account age alone never triggers a kick. The default is 8 joins in 15 seconds, 10 minutes of raid mode, and screening of accounts younger than 7 days while protection is active. Staff can also use `!raidmode on` and `!raidmode off`.

The security event history retains up to 1,000 events per server (with a 5,000-event global cap). Automatic punishments use the existing moderation service, so hierarchy checks, moderation cases and logs remain consistent.

## Optional starboard

The starboard is off until a server administrator configures it. It tracks the selected reaction and threshold per server, updates an existing post instead of creating duplicates, and removes a post if its reaction count falls below the threshold. The destination channel needs View Channel, Send Messages, Embed Links and Read Message History. The bot also needs Read Message History in source channels.

## Development

```bash
pip install -r requirements-dev.txt
python -m pyflakes bot main.py && python -m pytest -q
```

Contributions welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/OPERATIONS.md](docs/OPERATIONS.md). Each feature is one file in `bot/cogs/`; text analysis is in `bot/services/filters.py` (pure functions, unit-tested).

## Layout

```
main.py                    entry point
bot/config.py              rules, limits, allowed links/files, env settings
bot/core.py                bot class, auto-loads cogs, runs automod before commands
bot/store.py               JSON storage (reads your old pydis_data.json automatically)
bot/services/filters.py    pure text checks for automod (tested)
bot/services/provision.py  auto-creates roles/channels
bot/services/moderation.py cases, hierarchy checks, warn/timeout/kick/ban/jail ... (one shared code path)
bot/utils/                 helpers, permission checks, delete-button view
bot/cogs/
  help.py          dynamic paginated /help (built from the loaded commands)
  info.py          ping stats source branding invite rules server members user raw
  python_tools.py  pypi pep docs stackoverflow zen charinfo snowflake
  tags.py          tag tags (ask, markdown, token, bugreport, intents, venv, ...)
  reminders.py     remind reminders unremind
  subscribe.py     subscribe
  afk.py           afk (auto-clears, tells people who mention you)
  moderation.py    ONE command: /mod @user  (panel buttons: warn, timeout, kick, ban, jail, unjail, unmute, cases,
                   delete msgs, modmail) - /mod with no user = channel tools (clear, slowmode, say)
  modmail.py       DM-to-staff threads: reply areply close block unblock contact
  automod.py       secrets, phishing, links, words, mentions, emoji, caps, duplicates, flood, raid, bait channel + strikes
  housekeeping.py  forgets deleted log channels, hides new channels from the Jailed role
  raidguard.py     join-flood protection (!raidmode)
  antinuke.py      audit-correlated channel/role/ban/kick detection, trusted identities and configurable containment
  messagelog.py    deleted/edited/bulk-deleted messages, member join/leave
  welcome.py       welcome message + DM, welcomemsg
  giveaway.py      giveaway start/end/reroll with a persistent Join button
  starboard.py     optional per-server reaction starboard with persistent post tracking
  setup_panel.py   $setup (server owner only; Auto-create button)
  owner.py         load unload reload sync shutdown (+ optional scheduled shutdown reminder)
  errors.py        friendly error messages
```

Public commands work as both `/slash` and `!prefix`. The optional starboard is a prefix command group and requires Manage Server. Configure it with `!starboard set #channel 3 ⭐`, inspect it with `!starboard`, and disable it with `!starboard disable`. Existing starboard posts are not deleted when the feature is disabled. Staff tools are kept out of the slash menu on purpose:
`/mod` (also `!mod`) is the only staff slash command; modmail (`!reply`, `!areply`, `!close`, `!block`, `!unblock`, `!contact`),
`!automod ...`, `!raidmode`, `!giveaway ...` and `!welcomemsg` are prefix-only, and `$setup` + the owner tools are prefix-only too.
`/mod` is hidden from members without the *Moderate Members* permission (Server Settings -> Integrations can change that).

## What was taken from where

| Feature | Winner | Why |
|---|---|---|
| Moderation | app.py panel + jail + cases + role-hierarchy checks, plus Tortoise's ban-by-ID, unban, clear, appeal button, mod-log - all inside the single `/mod` panel | app.py had hierarchy safety; Tortoise had the extra actions/logging |
| Automod | app.py (links, mass-mention, spam) + Tortoise (raid detection, bait channel, @everyone, file-type filter, own-server invites allowed) | merged; each part can be toggled with `/automod toggle` |
| Modmail, setup panel, anti-nuke, reminders, subscribe, PyPI/PEP/docs | app.py | Tortoise had no equivalent |
| Message logs, AFK, tags, stats, welcome, giveaway | Tortoise (rebuilt without PostgreSQL) | app.py had none |
| `/help` | new: generated from real commands | the old hard-coded list went out of date |
| `/rules` | Python D.S website rules + 2 extra from app.py | edit them in `bot/config.py` |

## Not carried over (on purpose)

Tortoise's PostgreSQL features (role progression, challenges, teams, retention reports, DM cog), Reddit/GitHub/Advent of
Code, health/socket servers, the PyTorch spam model (needs weight files you don't have), the mass `dm_members` command, and
the timestamp mass-ban. Tell me if you want any of them back in a lightweight form.

## Behaviour notes (changed from the originals)

* **Multi-channel spam** bans only *new members* (joined < 72h, `NEWCOMER_HOURS`) who post the same text in 3 channels within
  20s. Tortoise did this to everyone with its "new member" role.
* **@everyone / @here** from someone without that permission: message removed + 1h timeout (new members: ban). Tortoise banned instantly.
* **Staff, admins, server owner and the "trusted" role** are exempt from automod. Anti-nuke ignores only the server owner and the bot owner.
* Old `pydis_data.json` is migrated automatically if you point `DATA_FILE` at it.
* `SHUTDOWN_AFTER_HOURS` (default off) keeps your old "DM me and shut down" cycle; set `HOSTING_URL` for the link in that DM.

## License

MIT - see `LICENSE`.


## Community toolkit

The optional Community cog adds two lightweight tools for discussion and programming servers:

- `!poll question | option 1 | option 2` or `/poll` — create a reaction poll with 2–5 unique choices.
- `!suggest idea text` or `/suggest` — send an idea to the configured suggestion inbox.
- `!suggestions set #channel` — configure the inbox (Manage Server required).
- `!suggestions` — show the configured inbox.
- `!suggestions disable` — turn off new submissions without deleting existing posts.

The suggestion channel needs View Channel, Send Messages, Embed Links and Add Reactions. The bot uses the existing JSON store and adds no required packages or database service.


## Self-assignable roles

Large communities can offer opt-in roles for programming languages, project areas or notification groups:

- Managers use `!selfroles add @role` and `!selfroles remove @role` to manage the allowlist (Manage Roles required).
- Members use `!iam @role` or `/iam` to opt in, and `!iamnot @role` or `/iamnot` to remove a role from themselves.
- Only explicitly allowlisted roles can be granted. The bot rejects @everyone, integration-managed roles and roles at or above its highest role.
- Removing a role from the allowlist prevents new assignments; existing members keep the role until they remove it or staff change it.

The bot needs Manage Roles, and its highest role must be above every role it manages.
