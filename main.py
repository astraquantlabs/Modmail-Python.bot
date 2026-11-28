"""Entry point:  python main.py"""
import logging
import sys

from bot.config import ENV_REPORT, TOKEN
from bot.core import PyBot


def main() -> None:
    if not TOKEN or TOKEN.startswith("your_bot_token"):
        lines = ["No bot token found. Create a file named .env (exactly) next to main.py containing one line:",
                 "    DISCORD_TOKEN=paste_your_token_here",
                 "(no quotes, no spaces around the = sign), or add DISCORD_TOKEN as a variable in the host panel.",
                 "", "Where I looked:"]
        for path, exists, keys in ENV_REPORT:
            lines.append(f"  {path}: " + (("found, keys with values: " + (", ".join(keys) or "NONE (file is empty or the value is blank)"))
                                           if exists else "does not exist"))
        sys.exit("\n".join(lines))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    PyBot().run(TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
