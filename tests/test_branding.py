from bot.config import BOT_NAME
from bot.core import build_presence_text


def test_public_bot_name_is_programming_bot():
    assert BOT_NAME == "Programming Bot"


def test_discord_presence_uses_project_name_and_command_prefix():
    assert build_presence_text("!") == "Programming Bot • !help"
    assert build_presence_text("?") == "Programming Bot • ?help"
