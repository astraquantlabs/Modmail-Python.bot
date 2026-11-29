import pytest

from bot.services.programming import (
    delete_snippet,
    get_snippet,
    list_snippets,
    npm_registry_url,
    parse_npm_metadata,
    save_snippet,
)


def test_snippet_save_and_get_are_guild_scoped():
    guild_a = {"snippets": {}}
    guild_b = {"snippets": {}}

    save_snippet(guild_a, "welcome", "print('hello')", 100)

    assert get_snippet(guild_a, "welcome")["content"] == "print('hello')"
    assert get_snippet(guild_b, "welcome") is None


def test_snippet_names_are_normalised_and_validated():
    settings = {"snippets": {}}
    save_snippet(settings, "  Hello_World ", "code", 100)

    assert get_snippet(settings, "hello_world")["content"] == "code"
    with pytest.raises(ValueError):
        save_snippet(settings, "../secret", "code", 100)


def test_snippet_owner_cannot_be_overwritten_by_another_member():
    settings = {"snippets": {}}
    save_snippet(settings, "shared", "first", 100)

    with pytest.raises(PermissionError):
        save_snippet(settings, "shared", "second", 200)


def test_snippet_limits_are_enforced():
    settings = {"snippets": {}}
    for index in range(10):
        save_snippet(settings, f"item{index}", "code", 100)

    with pytest.raises(ValueError, match="limit"):
        save_snippet(settings, "item10", "code", 100)


def test_snippet_content_is_bounded():
    with pytest.raises(ValueError, match="4000"):
        save_snippet({"snippets": {}}, "large", "x" * 4001, 100)


def test_snippet_delete_requires_owner_or_manager():
    settings = {"snippets": {}}
    save_snippet(settings, "owned", "code", 100)

    with pytest.raises(PermissionError):
        delete_snippet(settings, "owned", 200)
    assert delete_snippet(settings, "owned", 200, can_manage=True) is True
    assert get_snippet(settings, "owned") is None


def test_snippet_listing_is_sorted_and_does_not_expose_mutable_records():
    settings = {"snippets": {}}
    save_snippet(settings, "zeta", "z", 100)
    save_snippet(settings, "alpha", "a", 100)

    result = list_snippets(settings)
    result[0]["content"] = "changed"

    assert [item["name"] for item in list_snippets(settings)] == ["alpha", "zeta"]
    assert get_snippet(settings, "alpha")["content"] == "a"


def test_npm_registry_url_supports_scoped_packages_and_rejects_paths():
    assert npm_registry_url("@types/node") == "https://registry.npmjs.org/@types/node"
    with pytest.raises(ValueError):
        npm_registry_url("../../malicious")


def test_npm_metadata_extracts_version_description_and_repository():
    info = parse_npm_metadata({
        "name": "sample",
        "description": "A sample package",
        "dist-tags": {"latest": "2.4.0"},
        "license": "MIT",
        "homepage": "https://example.com",
        "repository": {"type": "git", "url": "git+https://github.com/example/sample.git"},
    })

    assert info == {
        "name": "sample",
        "version": "2.4.0",
        "description": "A sample package",
        "license": "MIT",
        "homepage": "https://example.com",
        "repository": "https://github.com/example/sample",
    }


def test_npm_metadata_handles_incomplete_registry_data():
    info = parse_npm_metadata({"name": "sample", "dist-tags": {}})

    assert info["name"] == "sample"
    assert info["version"] == "unknown"
    assert info["description"] == "No description."

def test_npm_metadata_discards_malformed_or_non_https_links():
    info = parse_npm_metadata({
        "name": "sample",
        "homepage": "javascript:alert(1)",
        "repository": "https://[",
    })

    assert info["homepage"] is None
    assert info["repository"] is None
