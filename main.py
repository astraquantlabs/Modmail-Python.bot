"""Entry point: python main.py."""
import logging
import sys

from bot.config import ENV_REPORT, TOKEN, validate_configuration, validate_storage_paths
from bot.core import PyBot


def main() -> None:
    errors = validate_configuration()
    if not errors:
        errors.extend(validate_storage_paths())
    if errors:
        lines = ["Configuration error(s):", *(f"  - {error}" for error in errors)]
        lines.extend(["", "Check .env.example for supported settings.", "Where I looked:"])
        for path, exists, keys in ENV_REPORT:
            lines.append(
                f"  {path}: "
                + (
                    "found, keys with values: " + (", ".join(keys) or "NONE (file is empty or the value is blank)")
                    if exists
                    else "does not exist"
                )
            )
        sys.exit("\\n".join(lines))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        PyBot().run(TOKEN, log_handler=None)
    except KeyboardInterrupt:
        logging.getLogger(__name__).info("Shutdown requested by operator.")
    except Exception:
        logging.getLogger(__name__).exception("Bot startup or runtime failed.")
        raise


if __name__ == "__main__":
    main()
