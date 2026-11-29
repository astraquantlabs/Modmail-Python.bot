"""Automod - everything is ON by default and needs no setup (staff and the optional 'trusted' role are exempt).

Pipeline (first match wins): bait channel, leaked secrets, @everyone, phishing/scams, blocked files, links & foreign
invites, custom words, mass mentions, formatting abuse, emoji spam, caps, multi-channel raid, duplicates, flooding.
Light violations delete the message and add a *strike*; per-server strike settings escalate to timeouts (configure with !security policy strikes).
Toggle any feature with `!automod toggle <feature> <on/off>`."""
from __future__ import annotations

import contextlib
import logging
import re
import time
from collections import defaultdict, deque
from typing import Literal
from urllib.parse import urlparse

import discord
from discord.ext import commands, tasks

from bot.config import (ALLOWED_EXTENSIONS, AUTOMOD_FEATURES, CAPS_MIN_LETTERS, CAPS_RATIO, DUP_COUNT, DUP_SECONDS,
                        EMOJI_LIMIT, INVITE, LINK_WHITELIST, MENTION_LIMIT, NEWCOMER_HOURS, NEWLINE_LIMIT, ORANGE,
                        RAID_CHANNELS, RAID_WINDOW, RED, SPAM_COUNT, SPAM_SECONDS)
from bot.services.filters import (SCAM_TEXT_RE, caps_ratio, count_emoji, find_blocked, find_secret, formatting_abuse,
                                  host_of, is_lookalike_host)
from bot.services.moderation import add_case, perform
from bot.services.security_policy import get_security_policy
from bot.utils.checks import staff_only
from bot.utils.helpers import E, dm, safe_delete

log = logging.getLogger(__name__)
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.I)
INVITE_RE = re.compile(r"discord(?:app)?\.(?:gg|com/invite)/([\w-]+)", re.I)
OWN_CODE = (INVITE_RE.search(INVITE).group(1).lower() if INVITE_RE.search(INVITE) else None)
FeatureName = Literal[AUTOMOD_FEATURES]  # type: ignore[valid-type]


def _ts(item) -> float:
    return item[0] if isinstance(item, tuple) else item


class AutoMod(commands.Cog, name="AutoMod"):
    def __init__(self, bot):
        self.bot = bot
        self.spam = defaultdict(lambda: deque(maxlen=SPAM_COUNT + 2))
        self.raid = defaultdict(deque)
        self.dups = defaultdict(deque)
        self.strikes = defaultdict(deque)
        self.levels: dict = {}
        self.last_notice: dict = {}
        self.invites: dict[int, tuple[float, set[str]]] = {}
        self.cleanup.start()

    def cog_unload(self):
        self.cleanup.cancel()

    @tasks.loop(minutes=10)
    async def cleanup(self):
        """Forget users who have been quiet, so memory use stays flat on busy servers."""
        now = time.time()
        for store, age in ((self.spam, 60), (self.raid, RAID_WINDOW * 3), (self.dups, DUP_SECONDS * 3)):
            for key in [k for k, dq in list(store.items()) if not dq or now - _ts(dq[-1]) > age]:
                store.pop(key, None)
        for key, dq in list(self.strikes.items()):
            policy = get_security_policy(self.bot.settings(key[0]))
            if not dq or now - _ts(dq[-1]) > policy["strike_window"]:
                self.strikes.pop(key, None)
                self.levels.pop(key, None)
        for key in [k for k, t in list(self.last_notice.items()) if now - t > 60]:
            self.last_notice.pop(key, None)

    # ---- helpers ---------------------------------------------------------------------------
    def on(self, guild, feature: str) -> bool:
        return self.bot.settings(guild.id)["automod"].get(feature, True)

    async def remove(self, message: discord.Message):
        if len(self.bot.suppressed_deletes) > 2000:
            self.bot.suppressed_deletes.clear()
        self.bot.suppressed_deletes.add(message.id)
        await safe_delete(message)

    async def notice(self, message: discord.Message, text: str):
        key, now = (message.guild.id, message.author.id), time.time()
        if now - self.last_notice.get(key, 0) < 10:       # never answer a spammer with spam
            return
        self.last_notice[key] = now
        with contextlib.suppress(discord.HTTPException):
            await message.channel.send(text, delete_after=8, allowed_mentions=discord.AllowedMentions(users=True))

    async def record(self, message: discord.Message, label: str, detail: str, case: bool = True):
        """Log an automod event. Pass case=False when a punishment follows (perform() creates that case itself)."""
        detail = (detail or "[no text]").replace("`", "'")
        if case:
            add_case(self.bot, message.guild.id, message.author.id, self.bot.user.id, f"automod: {label}", detail[:200])
        e = E(f"🤖 Automod: {label}", f"{message.author.mention} in {message.channel.mention}\n```{detail[:900]}```", color=ORANGE)
        e.set_footer(text=f"User ID {message.author.id}")
        await self.bot.log_to(message.guild, "mod_log", e)

    def purge_check(self, user_id: int, text: str | None = None):
        def check(m: discord.Message) -> bool:
            hit = m.author.id == user_id and (text is None or m.content.strip().lower()[:300] == text)
            if hit:
                self.bot.suppressed_deletes.add(m.id)
            return hit
        return check

    @staticmethod
    def is_newcomer(member: discord.Member) -> bool:
        return bool(member.joined_at) and (discord.utils.utcnow() - member.joined_at).total_seconds() < NEWCOMER_HOURS * 3600

    def add_strike(self, key, points: float = 1) -> tuple[float, int]:
        """Add strikes; returns (total, timeout seconds) - timeout is non-zero only when a new escalation level is reached."""
        policy = get_security_policy(self.bot.settings(key[0]))
        now, dq = time.time(), self.strikes[key]
        while dq and now - dq[0][0] > policy["strike_window"]:
            dq.popleft()
        if not dq:
            self.levels.pop(key, None)
        dq.append((now, points))
        total = sum(p for _, p in dq)
        level, secs = 0, 0
        for i, (need, duration) in enumerate(policy["strike_steps"], 1):
            if total >= need:
                level, secs = i, duration
        if level > self.levels.get(key, 0):
            self.levels[key] = level
            return total, secs
        return total, 0

    async def own_invites(self, guild: discord.Guild) -> set[str]:
        cached = self.invites.get(guild.id)
        if cached and time.time() - cached[0] < 300:
            return cached[1]
        codes = {OWN_CODE} if OWN_CODE else set()
        if guild.vanity_url_code:
            codes.add(guild.vanity_url_code.lower())
        with contextlib.suppress(discord.HTTPException):
            codes |= {i.code.lower() for i in await guild.invites()}
        self.invites[guild.id] = (time.time(), codes)
        return codes

    async def link_blocked(self, message: discord.Message) -> bool:
        text = message.content
        allow = LINK_WHITELIST | {d.lower() for d in self.bot.settings(message.guild.id)["link_allow"]}
        codes = INVITE_RE.findall(text)
        if codes:
            own = await self.own_invites(message.guild)
            if any(c.lower() not in own for c in codes):      # invites to *other* servers are advertising
                return True
        for url in URL_RE.findall(text):
            if INVITE_RE.search(url):
                continue
            host = (urlparse(url if "://" in url else "http://" + url).hostname or "").lower()
            if not any(host == d or host.endswith("." + d) for d in allow):
                return True
        return False

    # ---- reactions -------------------------------------------------------------------------
    async def flag(self, message: discord.Message, label: str, detail: str, text: str, points: float = 1) -> bool:
        """Delete + log + strike. Repeat offenders are timed out automatically."""
        g, m = message.guild, message.author
        await self.remove(message)
        await self.record(message, label, detail)
        total, secs = self.add_strike((g.id, m.id), points)
        if secs:
            res = await perform(self.bot, g, self.bot.user, m, "timeout", f"Automod: repeated violations ({total:g} strikes)", secs, auto=True)
            if not str(res).startswith("❌"):
                await self.notice(message, f"{m.mention} was timed out for repeated rule violations.")
                return True
        await self.notice(message, f"{m.mention} {text}")
        return True

    async def leak(self, message: discord.Message, kind: str) -> bool:
        g, m = message.guild, message.author
        await self.remove(message)
        await self.record(message, "leaked secret", f"Removed a message containing a {kind} (content hidden)", case=False)
        await dm(m, embed=E("🔐 Possible leaked secret",
                            f"I removed your message in **{g.name}** because it looked like a **{kind}**.\n"
                            "Anyone who saw it can use it. **Reset / regenerate it right now** (Developer Portal -> Bot -> Reset Token, or the "
                            "service's dashboard).", color=RED))
        await self.notice(message, f"{m.mention} that looked like a secret ({kind}) - I removed it. Reset it right away!")
        return True

    async def phish(self, message: discord.Message, detail: str) -> bool:
        g, m = message.guild, message.author
        await self.remove(message)
        await self.record(message, "phishing / scam link", f"{detail}\n{message.content[:300]}", case=False)
        if self.is_newcomer(m):
            await perform(self.bot, g, self.bot.user, m, "ban", "Automod: phishing / scam link (new member)", auto=True, delete_seconds=600)
            return True
        await perform(self.bot, g, self.bot.user, m, "timeout", "Automod: phishing / scam link", 86400, auto=True)
        with contextlib.suppress(discord.HTTPException):
            await message.channel.purge(limit=30, check=self.purge_check(m.id))
        await self.notice(message, f"{m.mention} posted a scam link and was timed out. If your account was hacked, change your password.")
        return True

    # ---- the pipeline ----------------------------------------------------------------------
    async def check(self, message: discord.Message, edited: bool = False) -> bool:
        g, m, s = message.guild, message.author, self.bot.settings(message.guild.id)
        if not isinstance(m, discord.Member):
            return False
        text = message.content or ""

        # 1. bait channel: anyone (non-staff) who writes there is a bot/raider
        if s["bait_channel"] and message.channel.id == s["bait_channel"]:
            await self.remove(message)
            await self.record(message, "bait channel ban", text, case=False)
            await perform(self.bot, g, self.bot.user, m, "ban", "Automod: posted in the bait channel", auto=True, delete_seconds=600)
            return True

        # 2. tokens / API keys
        if self.on(g, "secrets") and (kind := find_secret(text)):
            return await self.leak(message, kind)

        # 3. @everyone / @here from someone who isn't allowed to use it
        if self.on(g, "everyone") and ("@everyone" in text or "@here" in text) and not m.guild_permissions.mention_everyone:
            await self.remove(message)
            await self.record(message, "@everyone attempt", text, case=False)
            if self.is_newcomer(m):
                await perform(self.bot, g, self.bot.user, m, "ban", "Automod: mass-ping attempt by a new member", auto=True, delete_seconds=600)
            else:
                await perform(self.bot, g, self.bot.user, m, "timeout", "Automod: @everyone/@here attempt", 3600, auto=True)
                await self.notice(message, f"{m.mention} don't try to mass-ping.")
            return True

        # 4. phishing and scams (lookalike domains, "free nitro" links)
        if self.on(g, "phishing") and text:
            urls = URL_RE.findall(text)
            trusted = LINK_WHITELIST | {d.lower() for d in s["link_allow"]}
            bad = next((h for h in (host_of(u) for u in urls) if is_lookalike_host(h, trusted)), None)
            scam = bool(SCAM_TEXT_RE.search(text))
            if bad or (scam and urls):
                return await self.phish(message, bad or "scam message with a link")
            if scam:
                return await self.flag(message, "scam phrase", text, "that looks like a scam, so I removed it.", 2)

        # 5. blocked file types
        if self.on(g, "files") and message.attachments:
            bad = [a.filename for a in message.attachments if "." not in a.filename
                   or a.filename.rsplit(".", 1)[-1].lower() not in ALLOWED_EXTENSIONS]
            if bad:
                return await self.flag(message, "blocked file", ", ".join(bad),
                                       "that file type isn't allowed. Use a code block or a paste site / Gist instead.")

        # 6. links and foreign invites
        if self.on(g, "links") and await self.link_blocked(message):
            return await self.flag(message, "link", text, "links aren't allowed here.")

        # 7. custom word filter (!automod word add)
        if self.on(g, "words") and s["words"] and (word := find_blocked(text, s["words"])):
            return await self.flag(message, "blocked word", f"matched: {word}", "watch your language.", 2)

        # 8. mass mentions
        if self.on(g, "mentions") and len(set(message.mentions)) + len(set(message.role_mentions)) >= MENTION_LIMIT:
            await self.remove(message)
            await self.record(message, "mass mention", f"{len(message.mentions)} users / {len(message.role_mentions)} roles", case=False)
            await perform(self.bot, g, self.bot.user, m, "timeout", "Automod: mass mentions", 3600, auto=True)
            return True

        # 9. zalgo / invisible characters / wall of line breaks
        if self.on(g, "formatting") and (why := formatting_abuse(text, NEWLINE_LIMIT)):
            return await self.flag(message, why, text[:200], f"please don't use {why}.")

        # 10. emoji spam
        if self.on(g, "emoji") and count_emoji(text) >= EMOJI_LIMIT:
            return await self.flag(message, "emoji spam", f"{count_emoji(text)} emojis", "too many emojis.")

        # 11. shouting
        if self.on(g, "caps") and caps_ratio(text, CAPS_MIN_LETTERS) >= CAPS_RATIO:
            return await self.flag(message, "excessive caps", text, "please don't shout.", 0.5)

        if edited:        # the rate-based rules below only make sense for new messages
            return False

        # 12. same message in several channels from a new member = raid bot
        # (ignores empty/sticker-only and very short messages like "hi" so real newcomers aren't caught)
        if self.on(g, "raid") and self.is_newcomer(m) and (message.attachments or len(text.strip()) >= 12):
            now = time.time()
            content = (text.strip().lower() or f"[{len(message.attachments)} attachments]")[:200]
            dq = self.raid[(g.id, m.id)]
            dq.append((now, message.channel.id, content))
            while dq and now - dq[0][0] > RAID_WINDOW:
                dq.popleft()
            if len({cid for _, cid, c in dq if c == content}) >= RAID_CHANNELS:
                self.raid.pop((g.id, m.id), None)
                await self.remove(message)
                await self.record(message, "multi-channel spam ban", text or "[attachments]", case=False)
                await perform(self.bot, g, self.bot.user, m, "ban", "Automod: same message in multiple channels (new member)",
                              auto=True, delete_seconds=600)
                return True

        # 13. the same message over and over
        if self.on(g, "duplicates") and len(text.strip()) >= 4:
            now, same = time.time(), text.strip().lower()[:300]
            dq = self.dups[(g.id, m.id)]
            dq.append((now, same))
            while dq and now - dq[0][0] > DUP_SECONDS:
                dq.popleft()
            if sum(1 for _, x in dq if x == same) >= DUP_COUNT:
                dq.clear()
                await self.flag(message, "duplicate messages", text, "stop repeating the same message.", 2)
                with contextlib.suppress(discord.HTTPException):
                    await message.channel.purge(limit=30, check=self.purge_check(m.id, same))
                return True

        # 14. message flood
        if self.on(g, "spam"):
            now = time.time()
            dq = self.spam[(g.id, m.id)]
            dq.append(now)
            if len([t for t in dq if now - t <= SPAM_SECONDS]) >= SPAM_COUNT:
                dq.clear()
                await perform(self.bot, g, self.bot.user, m, "timeout", "Automod: spam", 600, auto=True)
                with contextlib.suppress(discord.HTTPException):
                    await message.channel.purge(limit=30, check=self.purge_check(m.id))
                await self.notice(message, f"{m.mention} was timed out for spamming.")
                return True
        return False

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        """Stops 'post something harmless, then edit in a link/ping' tricks."""
        if (after.guild is None or after.author.bot or before.content == after.content
                or not isinstance(after.author, discord.Member) or self.bot.is_exempt(after.author)):
            return
        try:
            await self.check(after, edited=True)
        except Exception:
            log.exception("automod crashed on an edited message")

    # ---- settings commands -----------------------------------------------------------------
    @commands.group(name="automod", invoke_without_command=True, description="Show automod settings")
    @commands.guild_only()
    @staff_only("automod")
    async def automod(self, ctx):
        s = self.bot.settings(ctx.guild.id)
        lines = [f"{'✅' if s['automod'].get(f, True) else '❌'} **{f}**" for f in AUTOMOD_FEATURES]
        e = E("Automod", "\n".join(lines))
        e.add_field(name="Allowed link domains", value=", ".join(sorted(LINK_WHITELIST | set(s["link_allow"])))[:1000], inline=False)
        e.add_field(name="Custom blocked words", value=str(len(s["words"])))
        e.add_field(name="Bait channel", value=f"<#{s['bait_channel']}>" if s["bait_channel"] else "not set ($setup)")
        e.set_footer(text="Everything is on by default. Staff and the trusted role are exempt. !automod toggle <feature> <on/off>")
        await ctx.reply(embed=e)

    @automod.command(name="toggle", description="Turn an automod feature on or off")
    @commands.guild_only()
    @staff_only("automod")
    async def toggle(self, ctx, feature: FeatureName, enabled: bool):
        self.bot.settings(ctx.guild.id)["automod"][feature] = enabled
        self.bot.store.save()
        await ctx.reply(f"{'✅ Enabled' if enabled else '❌ Disabled'} automod **{feature}**.")

    @automod.command(name="allow", description="Allow links to a domain, e.g. example.com")
    @commands.guild_only()
    @staff_only("automod")
    async def allow(self, ctx, domain: str):
        d = domain.lower().replace("https://", "").replace("http://", "").strip("/ ")
        lst = self.bot.settings(ctx.guild.id)["link_allow"]
        if d not in lst:
            lst.append(d)
            self.bot.store.save()
        await ctx.reply(f"✅ Links to `{d}` are now allowed.")

    @automod.command(name="disallow", description="Stop allowing links to a domain you added")
    @commands.guild_only()
    @staff_only("automod")
    async def disallow(self, ctx, domain: str):
        d = domain.lower().strip("/ ")
        lst = self.bot.settings(ctx.guild.id)["link_allow"]
        if d in lst:
            lst.remove(d)
            self.bot.store.save()
            return await ctx.reply(f"✅ Removed `{d}`.")
        await ctx.reply("That domain isn't in the custom allow list (built-in domains can be changed in `config.py`).")

    @automod.group(name="word", invoke_without_command=True, description="Manage the blocked-word list")
    @commands.guild_only()
    @staff_only("automod")
    async def word(self, ctx):
        await ctx.reply(f"Use `{ctx.prefix}automod word add <word>`, `remove <word>` or `list`.")

    @word.command(name="add", description="Block a word (matches l33t-speak and stretched letters too)")
    @commands.guild_only()
    @staff_only("automod")
    async def word_add(self, ctx, *, word: str):
        words = self.bot.settings(ctx.guild.id)["words"]
        word = word.strip().lower()[:50]
        if len(words) >= 300:
            return await ctx.reply("❌ The word list is full (300).")
        if word and word not in words:
            words.append(word)
            self.bot.store.save()
        with contextlib.suppress(discord.HTTPException):
            await ctx.message.delete()          # don't leave the word sitting in chat
        await ctx.send(f"✅ Added to the blocked words ({len(words)} total).", delete_after=6)

    @word.command(name="remove", description="Unblock a word")
    @commands.guild_only()
    @staff_only("automod")
    async def word_remove(self, ctx, *, word: str):
        words, word = self.bot.settings(ctx.guild.id)["words"], word.strip().lower()
        if word in words:
            words.remove(word)
            self.bot.store.save()
            return await ctx.reply("✅ Removed.")
        await ctx.reply("That word isn't in the list.")

    @word.command(name="list", description="Show the blocked words (sent to you privately)")
    @commands.guild_only()
    @staff_only("automod")
    async def word_list(self, ctx):
        words = self.bot.settings(ctx.guild.id)["words"]
        sent = await dm(ctx.author, "Blocked words: " + (", ".join(f"||{w}||" for w in words) or "none"))
        await ctx.reply("📬 Sent you a DM." if sent else "❌ I couldn't DM you - open your DMs first.")


async def setup(bot):
    await bot.add_cog(AutoMod(bot))
