"""Run the optional dashboard API as a separate Python service."""
from __future__ import annotations

import uvicorn

from .app.config import DashboardSettings


def main() -> None:
    settings = DashboardSettings.from_env()
    if not settings.enabled:
        raise SystemExit(
            "Dashboard is disabled. Set DASHBOARD_ENABLED=true in the private environment."
        )
    if settings.mode != "standalone":
        raise SystemExit(
            "DASHBOARD_MODE is integrated. Start the bot with python main.py, or set DASHBOARD_MODE=standalone to run this API separately."
        )
    uvicorn.run(
        "dashboard.backend.app.main:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        proxy_headers=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
