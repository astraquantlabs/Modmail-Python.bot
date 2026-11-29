"""Advanced, deterministic programming tools for developer communities."""
from __future__ import annotations
import io
import os
import re
import discord
from discord.ext import commands
from bot.services.programming.code_review import review_python
from bot.services.programming.data_tools import format_json, format_yaml, test_regex
from bot.services.programming.dependencies import analyze_dependencies
from bot.services.programming.documentation import generate_python_docs
from bot.services.programming.learning import get_quiz, grade_quiz
from bot.services.programming.project import ProjectInputError, analyze_project_upload
from bot.utils.helpers import E

_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")

def _valid_repository(value: str) -> bool:
    if not isinstance(value, str) or not _REPOSITORY.fullmatch(value):
        return False
    owner, repository = value.split("/", 1)
    return owner not in {".", ".."} and repository not in {".", ".."}

def _safe_text(value: str, limit: int = 900) -> str:
    return discord.utils.escape_mentions(discord.utils.escape_markdown(str(value)))[:limit]

class AdvancedProgramming(commands.Cog, name="AdvancedProgramming"):
    """Static analysis, formatters, learning tools and read-only GitHub lookups."""
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Analyze a ZIP or Python project file")
    async def projectanalyze(self, ctx, attachment: discord.Attachment):
        if attachment.size > 1024 * 1024:
            return await ctx.reply("Project upload exceeds the 1 MB limit.", allowed_mentions=discord.AllowedMentions.none())
        await ctx.defer()
        try:
            raw = await attachment.read()
            report = analyze_project_upload(attachment.filename, raw)
        except (ProjectInputError, discord.HTTPException) as exc:
            return await ctx.reply(f"Project analysis failed: {_safe_text(exc, 300)}", allowed_mentions=discord.AllowedMentions.none())
        dependencies = ", ".join(report.dependencies) if report.dependencies else "None detected"
        findings = "\n".join(f"• {_safe_text(item, 220)}" for item in report.findings[:8]) or "No configured static-review findings."
        embed = E("Project analysis",
            f"Files inspected: **{report.file_count}**\nPython files: **{report.python_files}**\n"
            f"Dependencies: {_safe_text(dependencies, 500)}\n\n"
            f"Documentation: {_safe_text(report.documentation, 500)}\n\n"
            f"Static findings:\n{findings}\n\n"
            "This is bounded static inspection, not execution or a complete security audit.")
        await ctx.reply(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Review Python source for selected risky patterns")
    async def codereview(self, ctx, *, source: str):
        report = review_python(source)
        if not report.valid:
            return await ctx.reply(_safe_text(report.error, 900), allowed_mentions=discord.AllowedMentions.none())
        lines = [f"**{item.rule_id} · {item.severity.upper()} · line {item.line}** — {_safe_text(item.message, 300)}" for item in report.findings[:10]]
        body = "\n".join(lines) if lines else "No findings from the configured static checks."
        await ctx.reply(embed=E("Static code review", body + "\n\nThis is not a guarantee that code is bug-free."), allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Generate a README-style API draft from Python source")
    async def gendocs(self, ctx, *, source: str):
        try:
            output = generate_python_docs(source)
        except ValueError as exc:
            return await ctx.reply(_safe_text(exc, 900), allowed_mentions=discord.AllowedMentions.none())
        await ctx.reply("Generated documentation draft attached. Review it before publishing.",
            file=discord.File(io.BytesIO(output.encode("utf-8")), filename="README-draft.md"),
            allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Inspect requirements.txt or pyproject.toml dependencies")
    async def dependencycheck(self, ctx, filename: str, *, manifest: str):
        report = analyze_dependencies(filename, manifest)
        if report.message:
            return await ctx.reply(_safe_text(report.message, 900), allowed_mentions=discord.AllowedMentions.none())
        names = "\n".join(f"• {_safe_text(name, 100)}" for name in report.dependencies) or "No dependencies detected."
        await ctx.reply(embed=E("Dependency manifest", names), allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Validate a regex and test it against bounded sample text")
    async def regextest(self, ctx, pattern: str, *, sample: str = ""):
        result = test_regex(pattern, sample)
        await ctx.reply(embed=E("Regex tester", _safe_text(result.message, 900)), allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Validate and format JSON")
    async def jsonformat(self, ctx, *, source: str):
        result = format_json(source)
        if not result.valid:
            return await ctx.reply(_safe_text(result.message, 900), allowed_mentions=discord.AllowedMentions.none())
        await self._send_formatted(ctx, result.formatted, "formatted.json", "JSON")

    @commands.hybrid_command(description="Validate and format YAML using safe parsing")
    async def yamlformat(self, ctx, *, source: str):
        result = format_yaml(source)
        if not result.valid:
            return await ctx.reply(_safe_text(result.message, 900), allowed_mentions=discord.AllowedMentions.none())
        await self._send_formatted(ctx, result.formatted, "formatted.yaml", "YAML")

    async def _send_formatted(self, ctx, formatted: str, filename: str, label: str):
        if len(formatted) <= 1700:
            await ctx.reply(f"{label}:\n{formatted}", allowed_mentions=discord.AllowedMentions.none())
            return
        await ctx.reply(f"Formatted {label} attached.",
            file=discord.File(io.BytesIO(formatted.encode("utf-8")), filename=filename),
            allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Show a programming quiz")
    async def quiz(self, ctx, topic: str = "python-basics"):
        quiz = get_quiz(topic)
        if quiz is None:
            return await ctx.reply("Unknown quiz. Available topic: python-basics.", allowed_mentions=discord.AllowedMentions.none())
        lines = []
        for index, question in enumerate(quiz.questions):
            choices = "\n".join(f"{chr(65 + i)}. {choice}" for i, choice in enumerate(question.choices))
            lines.append(f"Q{index + 1}. {question.prompt}\n{choices}")
        await ctx.reply(embed=E(quiz.topic, "\n\n".join(lines) + "\n\nAnswer with /quizanswer <question number> <letter>."), allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Check a programming quiz answer")
    async def quizanswer(self, ctx, question_number: int, answer: str, topic: str = "python-basics"):
        result = grade_quiz(topic, question_number - 1, answer)
        if result is None:
            return await ctx.reply("Unknown quiz question. Use /quiz to see the question list.", allowed_mentions=discord.AllowedMentions.none())
        quiz = get_quiz(topic)
        question = quiz.questions[question_number - 1]
        message = ("Correct. " if result else "Not quite. ") + question.explanation
        await ctx.reply(message, allowed_mentions=discord.AllowedMentions.none())

    async def _github_get(self, ctx, path: str):
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "Programming-Bot"}
        token = os.getenv("GITHUB_TOKEN", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        await ctx.defer()
        try:
            async with self.bot.session.get(f"https://api.github.com{path}", headers=headers, timeout=8) as response:
                if response.status == 404:
                    await ctx.reply("GitHub resource not found or not publicly accessible.", allowed_mentions=discord.AllowedMentions.none())
                    return None
                if response.status == 403:
                    await ctx.reply("GitHub rate limit or access restriction reached. Try later or configure an optional GitHub token.", allowed_mentions=discord.AllowedMentions.none())
                    return None
                if response.status != 200:
                    await ctx.reply(f"GitHub returned HTTP {response.status}.", allowed_mentions=discord.AllowedMentions.none())
                    return None
                if response.content_length is not None and response.content_length > 256 * 1024:
                    await ctx.reply("GitHub response exceeded the size limit.", allowed_mentions=discord.AllowedMentions.none())
                    return None
                data = await response.json(content_type=None)
        except Exception:
            await ctx.reply("GitHub could not be reached. Try again later.", allowed_mentions=discord.AllowedMentions.none())
            return None
        return data

    @commands.hybrid_command(description="Look up a public GitHub repository")
    async def ghrepo(self, ctx, repository: str):
        if not _valid_repository(repository):
            return await ctx.reply("Use the owner/repository format.", allowed_mentions=discord.AllowedMentions.none())
        data = await self._github_get(ctx, f"/repos/{repository}")
        if not isinstance(data, dict):
            return
        title = _safe_text(data.get("full_name", repository), 200)
        description = _safe_text(data.get("description") or "No description.", 700)
        embed = E(title, description, url=f"https://github.com/{repository}")
        embed.add_field(name="Stars", value=str(data.get("stargazers_count", 0)))
        embed.add_field(name="Forks", value=str(data.get("forks_count", 0)))
        embed.add_field(name="Open issues", value=str(data.get("open_issues_count", 0)))
        embed.add_field(name="Language", value=_safe_text(data.get("language") or "Not specified", 100))
        await ctx.reply(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Look up a public GitHub issue")
    async def ghissue(self, ctx, repository: str, number: int):
        if not _valid_repository(repository) or number < 1:
            return await ctx.reply("Use owner/repository and a positive issue number.", allowed_mentions=discord.AllowedMentions.none())
        data = await self._github_get(ctx, f"/repos/{repository}/issues/{number}")
        if not isinstance(data, dict):
            return
        embed = E(_safe_text(data.get("title", "GitHub issue"), 250), _safe_text(data.get("body") or "No description.", 1200), url=f"https://github.com/{repository}/issues/{number}")
        embed.add_field(name="State", value=_safe_text(data.get("state", "unknown"), 30))
        embed.add_field(name="Comments", value=str(data.get("comments", 0)))
        await ctx.reply(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Look up a public GitHub pull request")
    async def ghpr(self, ctx, repository: str, number: int):
        if not _valid_repository(repository) or number < 1:
            return await ctx.reply("Use owner/repository and a positive pull request number.", allowed_mentions=discord.AllowedMentions.none())
        data = await self._github_get(ctx, f"/repos/{repository}/pulls/{number}")
        if not isinstance(data, dict):
            return
        embed = E(_safe_text(data.get("title", "GitHub pull request"), 250), _safe_text(data.get("body") or "No description.", 1200), url=f"https://github.com/{repository}/pull/{number}")
        embed.add_field(name="State", value=_safe_text(data.get("state", "unknown"), 30))
        embed.add_field(name="Merged", value="Yes" if data.get("merged") else "No")
        embed.add_field(name="Changed files", value=str(data.get("changed_files", 0)))
        await ctx.reply(embed=embed, allowed_mentions=discord.AllowedMentions.none())

async def setup(bot):
    await bot.add_cog(AdvancedProgramming(bot))
