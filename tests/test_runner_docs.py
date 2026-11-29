"""Documentation contract tests for the optional isolated code runner."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_runner_guide_documents_all_supported_languages_and_hard_limits():
    guide = read("runner/README.md")
    for language in ("Python", "JavaScript", "C (GCC)", "C++ (G++)", "Java 21"):
        assert language in guide
    for limit in ("256 MiB", "512 MiB", "10 seconds", "1 CPU core", "64 processes",
                  "16 KB", "32 KB", "No network access"):
        assert limit in guide


def test_runner_guide_documents_authentication_api_and_deployment():
    guide = read("runner/README.md")
    for required in ("RUNNER_API_TOKEN", "POST /v1/execute", "GET /health",
                     "Authorization: Bearer", "docker compose", "rootless",
                     "127.0.0.1", "TLS", "Docker socket"):
        assert required.lower() in guide.lower()


def test_bot_setup_documents_optional_runner_configuration_and_commands():
    setup = read("docs/SETUP.md")
    for required in ("RUNNER_PROVIDER", "RUNNER_ENDPOINT", "RUNNER_API_TOKEN",
                     "RUNNER_TIMEOUT", "runner/README.md", "!run", "/run",
                     "!runner enable", "!runner access", "!runner languages"):
        assert required.lower() in setup.lower()


def test_operations_and_security_docs_explain_runner_trust_boundaries():
    operations = read("docs/OPERATIONS.md")
    security = read("docs/SECURITY_MODEL.md")
    for required in ("runner/README.md", "network-disabled", "quota",
                     "restart", "Docker socket"):
        assert required.lower() in operations.lower()
    for required in ("submitted source", "never executes", "network-disabled",
                     "non-root", "read-only", "bearer token"):
        assert required.lower() in security.lower()


def test_feature_guide_links_runner_and_states_execution_is_optional():
    features = read("docs/FEATURES.md")
    assert "runner/README.md" in features
    assert "optional" in features.lower()
    assert "never runs submitted source" in features.lower()


def test_feature_guide_documents_runner_configuration_and_submission_commands():
    features = read("docs/FEATURES.md")
    for required in ("!run", "/run", "!runner enable", "!runner access",
                     "!runner role", "!runner languages", "!runner codeblocks",
                     "!runner limits", "defaults to staff", "reset on bot restart"):
        assert required.lower() in features.lower()


def test_external_provider_privacy_and_retention_are_documented():
    operations = read("docs/OPERATIONS.md")
    security = read("docs/SECURITY_MODEL.md")
    assert "retention" in operations.lower()
    assert "privacy" in operations.lower()
    assert "third-party" in security.lower()
