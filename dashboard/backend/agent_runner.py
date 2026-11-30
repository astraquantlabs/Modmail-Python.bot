"""Run the optional outbound dashboard agent as a separate process."""
from __future__ import annotations

import asyncio
import os
import sys

from .app.agent_client import run_agent_forever


def main() -> None:
    dashboard_url = os.environ.get("DASHBOARD_AGENT_URL", "").strip()
    installation_id = os.environ.get("DASHBOARD_INSTALLATION_ID", "").strip()
    agent_token = os.environ.get("DASHBOARD_AGENT_TOKEN", "")
    if not dashboard_url or not installation_id or len(agent_token) < 32:
        raise SystemExit(
            "Set DASHBOARD_AGENT_URL, DASHBOARD_INSTALLATION_ID and "
            "DASHBOARD_AGENT_TOKEN in the private environment."
        )
    try:
        asyncio.run(
            run_agent_forever(dashboard_url, installation_id, agent_token)
        )
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
