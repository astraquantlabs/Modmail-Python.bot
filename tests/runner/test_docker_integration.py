"""Opt-in smoke tests against locally built disposable runner images."""
import asyncio
import os
import shutil

import pytest

from runner.sandbox.engine import ContainerEngine


pytestmark = pytest.mark.skipif(
    os.environ.get("RUNNER_DOCKER_TESTS") != "1" or shutil.which("docker") is None,
    reason="Set RUNNER_DOCKER_TESTS=1 on a host with Docker to run isolation tests.",
)

CASES = [
    ("python", "print(input())", "runner-input\n"),
    ("javascript", "const fs=require('fs'); console.log(fs.readFileSync(0,'utf8').trim())", "runner-input\n"),
    ("c", "#include <stdio.h>\nint main(void){char s[64]; if(fgets(s,sizeof(s),stdin)) printf(\"%s\",s); return 0;}", "runner-input\n"),
    ("cpp", "#include <iostream>\n#include <string>\nint main(){std::string s; std::getline(std::cin,s); std::cout << s << std::endl;}", "runner-input\n"),
    ("java", "public class Main { public static void main(String[] a) { System.out.println(new java.util.Scanner(System.in).nextLine()); } }", "runner-input\n"),
]


@pytest.mark.parametrize("language,source,stdin", CASES)
def test_each_language_runs_with_separate_stdin(language, source, stdin):
    result = asyncio.run(ContainerEngine().run(language, source, stdin))

    assert result.status == "completed", result
    assert result.stdout.strip() == "runner-input"
    assert result.stderr == ""


def test_infinite_loop_hits_wall_clock_deadline():
    result = asyncio.run(ContainerEngine().run("python", "while True: pass", ""))

    assert result.status == "timeout", result


def test_excessive_output_is_truncated_inside_the_sandbox():
    result = asyncio.run(ContainerEngine().run("python", "print('x' * 20000)", ""))

    assert result.status == "resource_limit", result
    assert len((result.stdout + result.stderr).encode("utf-8")) <= 16 * 1024


def test_compiler_failure_is_reported_without_running_program():
    result = asyncio.run(ContainerEngine().run("c", "int main( {", ""))

    assert result.status == "compile_error", result
    assert result.exit_code not in (None, 0)
