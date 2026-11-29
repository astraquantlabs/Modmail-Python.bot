"""Discord commands and opt-in code-block submissions for the isolated runner."""
from __future__ import annotations

import discord
from discord.ext import commands

from bot.config import OWNER_IDS
from bot.services.programming.limits import ExecutionLimiter, has_execution_access
from bot.services.programming.providers.base import ProviderError, SUPPORTED_LANGUAGES, ExecutionRequest
from bot.services.programming.submissions import (
    MAX_ATTACHMENT_BYTES,
    language_for_attachment,
    parse_code_block,
    validate_submission,
)
from bot.utils.helpers import E


class CodeRunner(commands.Cog, name="CodeRunner"):
    """Submit source only to a configured remote/self-hosted isolated runner."""

    def __init__(self, bot):
        self.bot = bot
        self.limiter = ExecutionLimiter()

    def _programming_settings(self, guild_id: int) -> dict:
        return self.bot.settings(guild_id)["programming"]

    def _allowed(self, member: discord.Member, settings: dict) -> bool:
        is_staff = self.bot.has_staff_permission(member, "programming")
        return has_execution_access(
            settings.get("access_mode", "staff"),
            user_id=member.id,
            owner_ids=OWNER_IDS,
            is_guild_owner=member.id == member.guild.owner_id,
            is_admin=member.guild_permissions.administrator,
            is_staff=is_staff,
            member_role_ids=[role.id for role in member.roles],
            allowed_role_ids=settings.get("allowed_role_ids", []),
        )

    async def _resolve_source(
        self,
        language: str,
        source: str,
        attachment: discord.Attachment | None,
        message: discord.Message | None,
    ) -> str:
        attachments = list(message.attachments) if message is not None else []
        if (attachment is not None or attachments) and source:
            raise ValueError("Provide source text or one attachment, not both.")
        if attachment is not None:
            if attachments and attachment.id != attachments[0].id:
                raise ValueError("Provide only one source attachment.")
            attachments = [attachment]
        if len(attachments) > 1:
            raise ValueError("Provide only one source attachment.")
        if attachments:
            item = attachments[0]
            attachment_language = language_for_attachment(item.filename)
            if attachment_language is None or attachment_language != language:
                raise ValueError("Attachment extension must match the selected language (.py, .js, .c, .cpp or .java).")
            if item.size > MAX_ATTACHMENT_BYTES:
                raise ValueError("Source attachment exceeds the 32 KB limit.")
            raw = await item.read()
            if len(raw) > MAX_ATTACHMENT_BYTES:
                raise ValueError("Source attachment exceeds the 32 KB limit.")
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("Source attachment must be UTF-8 text.") from exc
        if not source:
            raise ValueError("Provide source code or one supported source attachment.")
        return source

    async def _submit(
        self,
        *,
        guild: discord.Guild,
        member: discord.Member,
        language: str,
        source: str,
        stdin: str,
        send,
    ) -> None:
        settings = self._programming_settings(guild.id)
        if not settings.get("runner_enabled", False):
            await send("Code execution is disabled in this server.", allowed_mentions=discord.AllowedMentions.none())
            return
        provider = getattr(self.bot, "execution_provider", None)
        if provider is None:
            await send("Code execution is not configured by the bot operator.", allowed_mentions=discord.AllowedMentions.none())
            return
        if language not in settings.get("enabled_languages", []):
            await send("That language is disabled in this server.", allowed_mentions=discord.AllowedMentions.none())
            return
        if not self._allowed(member, settings):
            await send("You do not have permission to run code in this server.", allowed_mentions=discord.AllowedMentions.none())
            return
        try:
            source, stdin = validate_submission(language, source, stdin)
        except ValueError as exc:
            await send(str(exc), allowed_mentions=discord.AllowedMentions.none())
            return

        decision = self.limiter.consume(guild.id, member.id, settings=settings)
        if not decision.allowed:
            if decision.reason == "cooldown":
                message = f"Please wait {decision.retry_after}s before running another submission."
            else:
                message = f"This server has reached its execution quota. Try again in about {decision.retry_after}s."
            await send(message, allowed_mentions=discord.AllowedMentions.none())
            return

        try:
            result = await provider.execute(ExecutionRequest(language, source, stdin))
        except ProviderError as exc:
            await send(str(exc), allowed_mentions=discord.AllowedMentions.none())
            return
        except Exception:
            await send("The execution provider failed unexpectedly. No source was run on the bot host.", allowed_mentions=discord.AllowedMentions.none())
            return

        duration = f"{result.duration_ms} ms" if result.duration_ms is not None else "unavailable"
        embed = E(f"Execution: {result.status.replace('_', ' ').title()}", f"Runtime: {duration}")
        embed.add_field(name="Standard output", value=(result.stdout[:1000] or "(empty)"), inline=False)
        if result.stderr:
            embed.add_field(name="Standard error", value=result.stderr[:1000], inline=False)
        if result.exit_code is not None:
            embed.add_field(name="Exit code", value=str(result.exit_code), inline=True)
        await send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(name="run", description="Run source in the isolated code runner")
    async def run_code(
        self,
        ctx: commands.Context,
        language: str,
        source: str = "",
        stdin: str = "",
        attachment: discord.Attachment | None = None,
    ):
        """Submit explicit source; prefix syntax accepts quoted source and stdin arguments."""
        if ctx.guild is None or not isinstance(ctx.author, discord.Member):
            return await ctx.reply("Code execution is available only inside servers.")
        if language not in SUPPORTED_LANGUAGES:
            return await ctx.reply("Supported languages: python, javascript, c, cpp and java.")
        message = ctx.message if ctx.interaction is None else None
        try:
            resolved = await self._resolve_source(language, source, attachment, message)
        except ValueError as exc:
            return await ctx.reply(str(exc), allowed_mentions=discord.AllowedMentions.none())
        await ctx.defer()
        await self._submit(
            guild=ctx.guild,
            member=ctx.author,
            language=language,
            source=resolved,
            stdin=stdin,
            send=ctx.reply,
        )

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None or not isinstance(message.author, discord.Member):
            return
        context = await self.bot.get_context(message)
        if context.valid:
            return
        parsed = parse_code_block(message.content)
        if parsed is None:
            return
        settings = self._programming_settings(message.guild.id)
        if not settings.get("runner_enabled", False) or not settings.get("code_blocks_enabled", False):
            return
        language, source = parsed
        await self._submit(
            guild=message.guild,
            member=message.author,
            language=language,
            source=source,
            stdin="",
            send=message.reply,
        )

    @commands.hybrid_group(name="runner", invoke_without_command=True, description="Configure this server's code runner")
    async def runner(self, ctx: commands.Context):
        await ctx.reply(
            "Use runner enable, runner access, runner role, runner languages, runner codeblocks or runner limits.",
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @runner.command(name="enable", description="Enable or disable code execution in this server")
    @commands.has_guild_permissions(manage_guild=True)
    async def runner_enable(self, ctx: commands.Context, enabled: bool):
        settings = self._programming_settings(ctx.guild.id)
        settings["runner_enabled"] = enabled
        self.bot.store.save()
        await ctx.reply(f"Code execution {'enabled' if enabled else 'disabled'}.", allowed_mentions=discord.AllowedMentions.none())

    @runner.command(name="access", description="Set runner access to staff, roles or everyone")
    @commands.has_guild_permissions(manage_guild=True)
    async def runner_access(self, ctx: commands.Context, mode: str):
        if mode not in {"staff", "roles", "everyone"}:
            return await ctx.reply("Choose staff, roles or everyone.")
        settings = self._programming_settings(ctx.guild.id)
        settings["access_mode"] = mode
        self.bot.store.save()
        await ctx.reply(f"Runner access mode set to {mode}.", allowed_mentions=discord.AllowedMentions.none())

    @runner.command(name="role", description="Allow or remove a role from runner access")
    @commands.has_guild_permissions(manage_guild=True)
    async def runner_role(self, ctx: commands.Context, role: discord.Role, allowed: bool):
        settings = self._programming_settings(ctx.guild.id)
        role_ids = settings["allowed_role_ids"]
        if allowed and role.id not in role_ids:
            role_ids.append(role.id)
        elif not allowed and role.id in role_ids:
            role_ids.remove(role.id)
        self.bot.store.save()
        await ctx.reply(f"Role {role.mention} {'allowed' if allowed else 'removed'} for code execution.", allowed_mentions=discord.AllowedMentions.none())

    @runner.command(name="languages", description="Set enabled languages as a comma-separated list")
    @commands.has_guild_permissions(manage_guild=True)
    async def runner_languages(self, ctx: commands.Context, *, languages: str):
        selected = [item.strip().lower() for item in languages.split(",") if item.strip()]
        if not selected or len(selected) != len(set(selected)) or any(item not in SUPPORTED_LANGUAGES for item in selected):
            return await ctx.reply("Use a unique comma-separated subset of: python, javascript, c, cpp, java.")
        settings = self._programming_settings(ctx.guild.id)
        settings["enabled_languages"] = selected
        self.bot.store.save()
        await ctx.reply(f"Enabled languages: {', '.join(selected)}.", allowed_mentions=discord.AllowedMentions.none())

    @runner.command(name="codeblocks", description="Enable or disable automatic fenced-code submissions")
    @commands.has_guild_permissions(manage_guild=True)
    async def runner_codeblocks(self, ctx: commands.Context, enabled: bool):
        settings = self._programming_settings(ctx.guild.id)
        settings["code_blocks_enabled"] = enabled
        self.bot.store.save()
        await ctx.reply(f"Automatic code-block submissions {'enabled' if enabled else 'disabled'}.", allowed_mentions=discord.AllowedMentions.none())

    @runner.command(name="limits", description="Set a cooldown and rolling hourly quota")
    @commands.has_guild_permissions(manage_guild=True)
    async def runner_limits(self, ctx: commands.Context, cooldown: int, quota: int):
        if not 5 <= cooldown <= 60 or not 1 <= quota <= 100:
            return await ctx.reply("Cooldown must be 5–60 seconds and quota must be 1–100 runs per hour.")
        settings = self._programming_settings(ctx.guild.id)
        settings["cooldown_seconds"] = cooldown
        settings["guild_quota"] = quota
        self.bot.store.save()
        await ctx.reply(f"Runner limits updated: {cooldown}s cooldown, {quota} runs/hour.", allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(CodeRunner(bot))
