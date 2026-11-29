"""Adapter for a self-hosted Programming Bot runner deployment.

The adapter deliberately shares the normalized HTTPS contract with the external
provider. Deploy the runner behind TLS; do not expose its bearer-token endpoint
over an untrusted network.
"""
from __future__ import annotations

from bot.services.programming.providers.external import ExternalAPIProvider


class SelfHostedRunnerProvider(ExternalAPIProvider):
    """Execution provider for an operator-managed runner API."""

    def __init__(self, session, endpoint: str, token: str, timeout: float = 20.0):
        super().__init__(session, endpoint, token, timeout)
