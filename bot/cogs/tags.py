"""Quick answer tags for common questions (Tortoise's /tag, expanded with the Python D.S FAQ/rules topics)."""
from __future__ import annotations

from discord import app_commands
from discord.ext import commands

from bot.utils.helpers import E
from bot.utils.views import DeleteView

TAGS: dict[str, tuple[str, str]] = {
    "ask": ("Don't ask to ask, just ask",
            "Just post your question directly.\n• You get an answer faster\n• Helpers don't need to pull the question out of you\n\n"
            "Include what you tried, what you expected and what actually happened.\nMore info: https://dontasktoask.com/"),
    "markdown": ("Formatting code",
                 "Put code between triple backticks and add the language after the opening ones:\n"
                 "\\`\\`\\`python\nprint('Hello world')\n\\`\\`\\`\n"
                 "The character is a backtick, not a quote. For large files use a paste site or a GitHub Gist."),
    "spoiler": ("Hiding code behind a spoiler",
                "Wrap text in `||` on both sides, e.g. `||spoiler||`. For code: `||` + fenced block + `||`."),
    "paste": ("Sharing long code", "Don't upload files. Post a **GitHub Gist** or a paste-site link instead so everyone can read it quickly."),
    "bugreport": ("Reporting a bug / asking for debugging help",
                  "Please include:\n• Expected behaviour\n• Actual behaviour\n• A minimal code example\n• The **full** error message / traceback\n\n"
                  "Remove tokens, passwords and private data first."),
    "token": ("Never share your bot token",
              "Your bot token is a password. If you posted it anywhere, **reset it now** in the Discord Developer Portal. "
              "Keep it in an environment variable or a `.env` file that is not committed to git."),
    "intents": ("Privileged intents",
                "Bots can't see message content or member lists unless you enable the **Message Content** and **Server Members** intents "
                "in the Developer Portal *and* in your code (`intents.message_content = True`)."),
    "venv": ("Virtual environments",
             "Create one per project:\n```\npython -m venv .venv\nsource .venv/bin/activate   # Windows: .venv\\Scripts\\activate\npip install -r requirements.txt\n```"),
    "blocking": ("Don't block the event loop",
                 "In async bots avoid `time.sleep()` and the `requests` library. Use `await asyncio.sleep()` and `aiohttp` so the bot stays responsive."),
}


class Tags(commands.Cog, name="Tags"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Send a quick-answer tag (ask, markdown, token, ...)")
    @app_commands.describe(name="Tag name")
    async def tag(self, ctx, name: str):
        key = name.lower().strip()
        if key not in TAGS:
            return await ctx.reply(f"No such tag. Available: {', '.join(f'`{t}`' for t in TAGS)}", ephemeral=True)
        title, text = TAGS[key]
        view = DeleteView(self.bot, ctx.author.id)
        view.message = await ctx.reply(embed=E(title, text), view=view)

    @tag.autocomplete("name")
    async def tag_autocomplete(self, interaction, current: str):
        return [app_commands.Choice(name=t, value=t) for t in TAGS if current.lower() in t][:25]

    @commands.hybrid_command(description="List all tags")
    async def tags(self, ctx):
        await ctx.reply(embed=E("Tags", "\n".join(f"`{t}` - {v[0]}" for t, v in TAGS.items())))


async def setup(bot):
    await bot.add_cog(Tags(bot))
