import pytest

from runner.sandbox.languages import LANGUAGE_SPECS, get_language_spec, build_container_command


@pytest.mark.parametrize("language", ["python", "javascript", "c", "cpp", "java"])
def test_every_supported_language_has_a_fixed_image_and_adapter(language):
    spec = get_language_spec(language)

    assert spec.language == language
    assert spec.image == f"programming-runner-{language}:v1"
    assert spec.adapter_command == ("python3", "/opt/runner/adapter.py")


def test_unknown_languages_are_rejected():
    with pytest.raises(ValueError):
        get_language_spec("bash")


def test_source_never_appears_in_container_command():
    source = "import os; print(os.environ)"
    command = build_container_command(
        language="python",
        container_name="programming-runner-0123456789abcdef0123456789abcdef",
        source=source,
        stdin="",
    )

    assert source not in command
    assert "python3" in command
    assert "programming-runner-python:v1" in command
    assert "--interactive" in command
    assert "--network" in command
    assert "none" in command
    assert "--read-only" in command
    assert "--cap-drop" in command
    assert "ALL" in command
    assert "--pids-limit" in command


def test_container_command_uses_only_allowlisted_image_and_fixed_entrypoint():
    command = build_container_command(
        language="cpp",
        container_name="programming-runner-abcdef0123456789abcdef0123456789",
        source="malicious-looking ; $(touch /tmp/no)",
        stdin="input",
    )

    assert command[-3:] == [
        "programming-runner-cpp:v1",
        "python3",
        "/opt/runner/adapter.py",
    ]
    assert "malicious-looking" not in " ".join(command)
    assert "$(touch" not in " ".join(command)


def test_container_name_is_validated_before_command_construction():
    with pytest.raises(ValueError):
        build_container_command(
            language="python3", container_name=";docker rm -f", source="x", stdin=""
        )
