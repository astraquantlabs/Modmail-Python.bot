import asyncio
from pathlib import Path

import bot.core as core


def test_every_cog_loads_and_commands_are_unique():
    async def go():
        b = core.PyBot()
        names = sorted(p.stem for p in (Path(core.__file__).parent / "cogs").glob("*.py") if not p.stem.startswith("_"))
        for n in names:
            await b.load_extension(f"bot.cogs.{n}")
        assert {"automod", "housekeeping", "raidguard", "antinuke", "moderation", "modmail", "starboard"} <= set(names)
        for cog in b.cogs.values():          # background loops must not outlive the test
            if hasattr(cog, "cleanup"):
                cog.cleanup.cancel()
        count = len(b.commands)
        # This test never starts the gateway client, so do not call its network shutdown path.
        close_store = getattr(b.store, "close", None)
        if close_store:
            close_store()
        return count
    assert asyncio.run(go()) > 20
