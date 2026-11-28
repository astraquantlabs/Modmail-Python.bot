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
Automod, anti-nuke and raid protection are on from the start with no setup.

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

## Development

```bash
pip install -r requirements-dev.txt
python -m pyflakes bot main.py && python -m pytest -q
```

Contributions welcome. Each feature is one file in `bot/cogs/`; text analysis is in `bot/services/filters.py` (pure functions, unit-tested).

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
  antinuke.py      bans mass channel/role deleters and mass bans, kicks unauthorised bots
  messagelog.py    deleted/edited/bulk-deleted messages, member join/leave
  welcome.py       welcome message + DM, welcomemsg
  giveaway.py      giveaway start/end/reroll with a persistent Join button
  setup_panel.py   $setup (server owner only; Auto-create button)
  owner.py         load unload reload sync shutdown (+ optional scheduled shutdown reminder)
  errors.py        friendly error messages
```

Public commands work as both `/slash` and `!prefix`. Staff tools are kept out of the slash menu on purpose:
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
