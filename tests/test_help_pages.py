"""Regression tests for the five-page role-based help menu."""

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


def test_help_has_three_public_pages_one_staff_and_one_owner_page():
    bot = FakeBot(
        AFK=FakeCog(command("afk")),
        **{
            "Programming Tools": FakeCog(command("snippet")),
            "Extra Public": FakeCog(command("serverinfo")),
            "Moderation": FakeCog(command("warn")),
            "Owner": FakeCog(command("health", hidden=True)),
        },
    )

    pages = build_pages(bot, is_owner=True)

    assert len(pages) == 5
    assert [page.footer.text for page in pages] == [
        "Page 1/5 • Public Commands • Community",
        "Page 2/5 • Public Commands • Programming",
        "Page 3/5 • Public Commands • More",
        "Page 4/5 • Staff Commands",
        "Page 5/5 • Owner Commands",
    ]
    assert "afk" in page_text(pages[0])
    assert "snippet" in page_text(pages[1])
    assert "serverinfo" in page_text(pages[2])
    assert "warn" in page_text(pages[3])
    assert "health" in page_text(pages[4])


def test_non_owner_sees_owner_page_placeholder_not_owner_commands():
    bot = FakeBot(Owner=FakeCog(command("health", hidden=True)))

    pages = build_pages(bot, is_owner=False)

    assert len(pages) == 5
    assert "hidden from non-owners" in page_text(pages[4]).lower()
    assert "health" not in page_text(pages[4]).lower()


def test_public_commands_are_not_duplicated_across_three_pages():
    bot = FakeBot(
        AFK=FakeCog(command("afk")),
        **{
            "Programming Tools": FakeCog(command("snippet")),
            "Extra Public": FakeCog(command("serverinfo")),
        },
    )

    pages = build_pages(bot, is_owner=True)
    public = [page_text(page) for page in pages[:3]]

    for name in ("afk", "snippet", "serverinfo"):
        assert sum(name in text for text in public) == 1


def test_code_runner_execution_is_public_but_configuration_is_staff_only():
    bot = FakeBot(
        CodeRunner=FakeCog(command("run"), command("runner")),
    )

    pages = build_pages(bot, is_owner=True)

    assert "run" in page_text(pages[1])
    assert "runner" not in page_text(pages[1])
    assert "runner" in page_text(pages[3])
