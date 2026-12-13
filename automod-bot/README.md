# Lightweight Automod Bot

A standalone, automod-only Discord bot inspired by the configurable moderation workflows found in ZEON Management, Turtle, Zipper and Red. This is an independent implementation; it does not copy proprietary source code or claim feature parity with those services.

## Features

- 14 independent filters, all OFF by default.
- Per-filter punishment, heat and detection settings.
- In-memory per-user heat with configurable decay; heat is never written to SQLite.
- Native Discord timeouts, kick, ban and escalating Auto Mute.
- Per-guild user, role, channel and per-filter whitelists.
- Per-guild blacklist with wildcard patterns and common obfuscation normalization.
- SQLite WAL persistence through aiosqlite, with cached guild settings, blacklist entries and premium flags.
- Message and message-edit moderation listeners.
- Moderation log embeds and rate-limited, auto-deleting warnings.
- Persistent Setup Automod and Automod Master Settings panels.
- Prefix and slash commands. All commands require Manage Server or Administrator.

## Requirements

Python 3.11 or newer, a Discord bot token, and runtime dependencies only: discord.py, aiosqlite and python-dotenv.

## Install

From the repository root:

~~~bash
cd automod-bot
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
~~~

Edit .env and set DISCORD_TOKEN and your numeric Discord user ID in OWNER_ID. Never commit .env.

## Discord application setup

1. Create an application in the Discord Developer Portal and add a bot user.
2. Enable Message Content Intent in the Bot settings. Presence Intent is not needed.
3. Invite the bot with the bot and applications.commands scopes.
4. Grant only the permissions you plan to use: View Channels, Read Message History, Send Messages, Manage Messages, Moderate Members, Embed Links, and optionally Kick Members / Ban Members.
5. Keep the bot's highest role above members it should moderate. It cannot moderate the server owner or members at/above its role.

Run:

~~~bash
python main.py
~~~

Slash commands synchronize on startup. Prefix defaults to !; change BOT_PREFIX to customize it.

## Commands

| Command | Purpose |
|---|---|
| automod | Paginated help |
| automod enable | Open the multi-select Setup Automod panel |
| automod disable | Disable all filters |
| automod settings | Open the master settings panel |
| automod manage FILTER [true/false] | Inspect or toggle one filter |
| automod whitelist add/remove user/role/channel ID [filter_key] | Manage global or per-filter exemptions |
| automod wlshow | Show whitelist entries |
| automod logging [channel] | Set a log channel; omit to disable |
| automod allowdomain add/remove example.com | Manage Anti link allowed domains |
| automod reset | Reset all automod settings after confirmation |
| blword add word,word,... | Add multiple blacklist entries |
| blword remove WORD | Remove one entry |
| blword show | Paginated blacklist list |
| blword guide | Explain wildcard and normalization rules |
| blword reset | Clear blacklist after confirmation |
| ping / status | Runtime latency and automod status |

Valid filter keys: spam, caps, links, invites, mentions, emoji, nsfw_link, attachments, zalgo, similar, characters, newlines, blacklist and image_mod.

## Heat and punishment

Each enabled filter adds its configured heat to the member's shared per-guild heat. Default decay is 1 heat every 3 seconds. When heat reaches 100, the punishment configured on the filter that crossed the threshold is applied and the member's heat resets to zero. A heat value of 100 triggers on the first violation. Caps and character-limit filters scale heat by offending uppercase characters or characters over the configured limit.

- Mute uses Discord's native timeout and the configured duration (10m, 1h, 1d; maximum 28 days).
- Kick and Ban require their corresponding Discord permissions.
- Auto Mute escalates across 5m, 15m, 1h, 6h and 24h. Its offense history expires after seven days.
- The default action for every filter is Auto Mute, but no filter is enabled by default.

The bot attempts to delete a violating message before applying heat or punishment. If Discord refuses deletion, enforcement stops for that message rather than punishing based on an undeleted message. Administrators, the configured owner, and whitelisted members bypass automod.

## Image moderation and premium flag

Image moderation is premium-gated in the database. No external image service or heavyweight model is bundled. The filter exposes an async local-classifier hook in filters/image_mod.py; its default implementation returns unknown and does not pretend to detect unsafe images. To enable actual classification, supply a local async detector that accepts a Discord attachment and returns True for a positive detection, False for a clean result, or None when uncertain.

The premium flag is operator-controlled. After the bot has created its SQLite database, grant a guild using Python and aiosqlite:

~~~python
import asyncio
import aiosqlite

async def grant():
    async with aiosqlite.connect("data/automod.sqlite3") as db:
        await db.execute(
            "INSERT INTO premium_servers(guild_id, enabled) VALUES(?, 1) "
            "ON CONFLICT(guild_id) DO UPDATE SET enabled=1",
            (YOUR_GUILD_ID,)
        )
        await db.commit()

asyncio.run(grant())
~~~

Restart the bot after changing the premium flag so its in-memory cache is refreshed.

## Storage, privacy and limits

- Database: data/automod.sqlite3; SQLite WAL is enabled.
- Guild settings, blacklist entries and premium flags are cached after their first read. Database writes occur only when an administrator changes configuration or blacklist data.
- Heat, spam windows, similar-message history, warning cooldowns and auto-mute offense windows are memory-only and reset on restart.
- Message content is included in moderation logs only when a log channel is configured. Restrict that channel to trusted staff and follow your server's privacy obligations.
- There is no Redis, web dashboard, telemetry, external moderation API or remote dependency.
- Unicode and leetspeak normalization is heuristic. It reduces simple evasion but cannot guarantee detection of every obfuscation and can create false positives; test your own wordlist carefully.

## Tests

Install pytest as a development-only dependency, then run:

~~~bash
python -m pip install pytest
python -m compileall -q .
python -m pytest -q
~~~

## License

MIT. See the repository root LICENSE file.
