"""Regression tests for the seven-page role-based help menu."""

from discord.ext import commands

from bot.cogs.help import build_pages


class FakeCog:
    def __init__(self, *items):
        self.items = list(items)

    def get_commands(self):
        return self.items


class FakeBot:
    def __init__(self, **cogs):
        self.cogs = cogs


def command(name, *, hidden=False):
    async def callback(ctx):
        return None

    return commands.Command(callback, name=name, description=f"{name} description", hidden=hidden)


def page_text(embed):
    return "\n".join(
        [embed.author.name or "", embed.description or ""]
        + [field.name + "\n" + field.value for field in embed.fields]
    )


def test_help_has_four_public_two_staff_and_one_owner_page():
    bot = FakeBot(
        AFK=FakeCog(command("afk")),
        **{
            "Programming Tools": FakeCog(command("snippet")),
            "Extra Public": FakeCog(command("serverinfo")),
            "Community": FakeCog(command("poll")),
            "Moderation": FakeCog(command("warn")),
            "Security": FakeCog(command("security")),
            "Owner": FakeCog(command("health", hidden=True)),
        },
    )

    pages = build_pages(bot, is_owner=True)

    assert len(pages) == 7
    assert [page.footer.text for page in pages] == [
        "Page 1/7 • Public Commands",
        "Page 2/7 • Public Commands",
        "Page 3/7 • Public Commands",
        "Page 4/7 • Public Commands",
        "Page 5/7 • Staff Commands",
        "Page 6/7 • Staff Commands",
        "Page 7/7 • Owner Commands",
    ]
    assert "warn" in page_text(pages[4]) + page_text(pages[5])
    assert "security" in page_text(pages[4]) + page_text(pages[5])
    assert "health" in page_text(pages[6])


def test_non_owner_sees_owner_page_placeholder_not_owner_commands():
    bot = FakeBot(Owner=FakeCog(command("health", hidden=True)))

    pages = build_pages(bot, is_owner=False)

    assert len(pages) == 7
    assert "hidden from non-owners" in page_text(pages[6]).lower()
    assert "health" not in page_text(pages[6]).lower()


def test_public_commands_are_not_duplicated_and_are_evenly_distributed():
    bot = FakeBot(
        AFK=FakeCog(command("afk"), command("away")),
        **{
            "Programming Tools": FakeCog(command("snippet")),
            "Extra Public": FakeCog(command("serverinfo"), command("invite")),
            "Community": FakeCog(command("poll")),
        },
    )

    pages = build_pages(bot, is_owner=True)
    public = [page_text(page) for page in pages[:4]]
    counts = [sum(text.count(name + " description") for name in (
        "afk", "away", "snippet", "serverinfo", "invite", "poll"
    )) for text in public]

    for name in ("afk", "away", "snippet", "serverinfo", "invite", "poll"):
        assert sum(name in text for text in public) == 1
    assert max(counts) - min(counts) <= 1


def test_code_runner_execution_is_public_but_configuration_is_staff_only():
    bot = FakeBot(
        CodeRunner=FakeCog(command("run"), command("runner")),
    )

    pages = build_pages(bot, is_owner=True)

    assert any("run" in page_text(page) for page in pages[:4])
    assert all("runner" not in page_text(page) for page in pages[:4])
    assert any("runner" in page_text(page) for page in pages[4:6])
