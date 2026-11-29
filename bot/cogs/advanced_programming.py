"""Advanced programming utilities for developer communities."""
from __future__ import annotations
import io
import os
import discord
from discord.ext import commands
from bot.services.programming.advanced import (
    analyze_dependencies, analyze_project_archive, check_quiz_answer,
    format_json, format_yaml, generate_python_docs, get_quiz,
    review_python_source, validate_regex,
)
from bot.services.programming.github import github_lookup
from bot.utils.helpers import E

MAX_UPLOAD_BYTES = 2 * 1024 * 1024

class AdvancedProgramming(commands.Cog, name="AdvancedProgramming"):
    """Bounded project inspection and developer learning tools."""
    def __init__(self, bot):
        self.bot = bot

    async def _send_text(self, ctx, title: str, content: str, filename: str = "result.txt"):
        content = content[:12000]
        fence = chr(96) * 3
        if len(content) <= 1800 and fence not in content:
            await ctx.reply(embed=E(title, f"{fence}text\n{content}\n{fence}"), allowed_mentions=discord.AllowedMentions.none())
            return
        await ctx.reply(embed=E(title, "The result is attached as a text file."),
                        file=discord.File(io.BytesIO(content.encode("utf-8")), filename=filename),
                        allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Analyze a Python project ZIP without extracting or executing it")
    async def projectanalyze(self, ctx, attachment: discord.Attachment):
        if attachment.size > MAX_UPLOAD_BYTES:
            return await ctx.reply("Project ZIP must be no larger than 2 MB.")
        await ctx.defer()
        try:
            report = analyze_project_archive(await attachment.read(), attachment.filename.rsplit(".", 1)[0])
        except ValueError as exc:
            return await ctx.reply(str(exc), allowed_mentions=discord.AllowedMentions.none())
        lines = [f"Files inspected: {report.file_count}",
                 f"Python files analyzed: {report.python_files}",
                 f"Dependencies: {', '.join(report.dependencies) or 'none detected'}",
                 "", "Static review findings:"]
        lines.extend(f"- {item}" for item in report.findings)
        if not report.findings:
            lines.append("- No configured checks found an issue.")
        await self._send_text(ctx, "Project analysis", "\n".join(lines), "project-analysis.txt")

    @commands.hybrid_command(description="Review Python source using static AST checks")
    async def codereview(self, ctx, *, source: str):
        try:
            findings = review_python_source(source)
        except ValueError as exc:
            return await ctx.reply(str(exc))
        await self._send_text(ctx, "Static Python review",
                              "\n".join(findings) if findings else "No findings from the configured static checks.",
                              "code-review.txt")

    @commands.hybrid_command(description="Generate a Markdown API outline from Python source")
    async def gendocs(self, ctx, module_name: str = "module", *, source: str):
        try:
            result = generate_python_docs(source, module_name)
        except (SyntaxError, ValueError) as exc:
            return await ctx.reply(f"Could not generate documentation: {str(exc)[:250]}")
        await self._send_text(ctx, "Generated documentation draft", result, "API-DOCUMENTATION.md")

    @commands.hybrid_command(description="Inspect requirements.txt or pyproject.toml without installing packages")
    async def deps(self, ctx, attachment: discord.Attachment):
        filename = attachment.filename.lower()
        if not filename.endswith(("requirements.txt", "requirements-dev.txt", "pyproject.toml")):
            return await ctx.reply("Attach requirements.txt, requirements-dev.txt or pyproject.toml.")
        if attachment.size > 256 * 1024:
            return await ctx.reply("Dependency file must be no larger than 256 KB.")
        await ctx.defer()
        try:
            report = analyze_dependencies(filename, (await attachment.read()).decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            return await ctx.reply(str(exc), allowed_mentions=discord.AllowedMentions.none())
        lines = [f"Dependencies ({len(report.dependencies)}):", *(f"- {item}" for item in report.dependencies),
                 "", "Notes:", *(f"- {item}" for item in report.warnings)]
        await self._send_text(ctx, "Dependency analysis", "\n".join(lines), "dependencies.txt")

    @commands.hybrid_command(description="Validate and format JSON")
    async def jsonfmt(self, ctx, *, source: str):
        try:
            result = format_json(source)
        except ValueError as exc:
            return await ctx.reply(str(exc), allowed_mentions=discord.AllowedMentions.none())
        await self._send_text(ctx, "Formatted JSON", result, "formatted.json")

    @commands.hybrid_command(description="Validate and format YAML using safe parsing")
    async def yamlfmt(self, ctx, *, source: str):
        try:
            result = format_yaml(source)
        except ValueError as exc:
            return await ctx.reply(str(exc), allowed_mentions=discord.AllowedMentions.none())
        await self._send_text(ctx, "Formatted YAML", result, "formatted.yaml")

    @commands.hybrid_command(description="Compile-check a regex pattern without running matches")
    async def regexcheck(self, ctx, *, pattern: str):
        valid, message = validate_regex(pattern)
        await ctx.reply(embed=E("Regex check" if valid else "Regex error", message),
                        allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Show a Python quiz question by ID")
    async def pyquiz(self, ctx, question_id: int = 1):
        question = get_quiz(question_id)
        if question is None:
            return await ctx.reply("Available question IDs: 1–4.")
        choices = "\n".join(f"{letter.upper()}. {choice}" for letter, choice in zip("abcd", question.choices))
        await ctx.reply(embed=E(f"Python quiz #{question.question_id}",
                                f"{question.question}\n\n{choices}\n\nAnswer with !pyquizanswer {question.question_id} and a/b/c/d."),
                        allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Check your answer to a Python quiz question")
    async def pyquizanswer(self, ctx, question_id: int, answer: str):
        correct, message = check_quiz_answer(question_id, answer)
        await ctx.reply(embed=E("Correct" if correct else "Try again", message),
                        allowed_mentions=discord.AllowedMentions.none())

    async def _github_reply(self, ctx, kind: str, owner: str, repository: str, number: int | None = None):
        if self.bot.session is None or self.bot.session.closed:
            return await ctx.reply("GitHub lookup is temporarily unavailable.")
        await ctx.defer()
        try:
            data = await github_lookup(self.bot.session, kind, owner, repository, number,
                                       token=os.getenv("GITHUB_TOKEN", "").strip())
        except ValueError as exc:
            return await ctx.reply(str(exc), allowed_mentions=discord.AllowedMentions.none())
        if kind == "repo":
            title = data.get("full_name", f"{owner}/{repository}")
            body = (data.get("description") or "No description.")[:700]
            body += f"\n\nStars: {data.get('stargazers_count', 0)} · Forks: {data.get('forks_count', 0)} · Open issues: {data.get('open_issues_count', 0)}"
        else:
            title = f"#{number} {str(data.get('title', 'Untitled'))[:180]}"
            body = (data.get("body") or "No description.")[:700]
            body += f"\n\nState: {data.get('state', 'unknown')} · Comments: {data.get('comments', 0)}"
        url = data.get("html_url")
        embed = E(str(title)[:256], body, url=url if isinstance(url, str) and url.startswith("https://github.com/") else None)
        await ctx.reply(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.hybrid_command(description="Look up a public GitHub repository")
    async def ghrepo(self, ctx, owner: str, repository: str):
        await self._github_reply(ctx, "repo", owner, repository)

    @commands.hybrid_command(description="Look up a public GitHub issue")
    async def ghissue(self, ctx, owner: str, repository: str, number: int):
        await self._github_reply(ctx, "issue", owner, repository, number)

    @commands.hybrid_command(description="Look up a public GitHub pull request")
    async def ghpr(self, ctx, owner: str, repository: str, number: int):
        await self._github_reply(ctx, "pr", owner, repository, number)

async def setup(bot):
    await bot.add_cog(AdvancedProgramming(bot))
