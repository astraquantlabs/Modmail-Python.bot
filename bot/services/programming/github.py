"""Read-only GitHub API lookups with fixed endpoints and bounded responses."""
from __future__ import annotations
import re
from urllib.parse import quote
import aiohttp
_REPO_PART = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")

def validate_repository(owner: str, repository: str) -> tuple[str, str]:
    """Validate path components before constructing a fixed GitHub API URL."""
    if not _REPO_PART.fullmatch(owner) or not _REPO_PART.fullmatch(repository):
        raise ValueError("Use a valid GitHub owner and repository name.")
    if owner in {".", ".."} or repository in {".", ".."}:
        raise ValueError("Invalid GitHub repository path.")
    return owner, repository

async def github_lookup(session: aiohttp.ClientSession, kind: str, owner: str,
                        repository: str, number: int | None = None, token: str = "") -> dict:
    """Fetch repository metadata, an issue, or a pull request; never mutate GitHub."""
    owner, repository = validate_repository(owner, repository)
    if kind == "repo":
        path = f"repos/{quote(owner, safe='')}/{quote(repository, safe='')}"
    elif kind in {"issue", "pr"}:
        if not isinstance(number, int) or number < 1:
            raise ValueError("Issue or pull request number must be a positive integer.")
        resource = "issues" if kind == "issue" else "pulls"
        path = f"repos/{quote(owner, safe='')}/{quote(repository, safe='')}/{resource}/{number}"
    else:
        raise ValueError("Supported GitHub lookups are repo, issue and pr.")
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    timeout = aiohttp.ClientTimeout(total=8)
    try:
        async with session.get(f"https://api.github.com/{path}", headers=headers, timeout=timeout) as response:
            if response.status == 404:
                raise ValueError("GitHub resource not found or not publicly accessible.")
            if response.status in {403, 429}:
                raise ValueError("GitHub rate limit reached. Try later or configure a read-only GITHUB_TOKEN.")
            if response.status != 200:
                raise ValueError(f"GitHub returned HTTP {response.status}.")
            payload = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise ValueError("GitHub could not be reached right now.") from exc
    if not isinstance(payload, dict):
        raise ValueError("GitHub returned an unexpected response.")
    return payload
