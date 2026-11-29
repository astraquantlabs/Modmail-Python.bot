"""In-container adapter. User source is data, never a command argument."""
from __future__ import annotations

import json
import os
import selectors
import signal
import subprocess
import sys
import time

MAX_SOURCE = 32 * 1024
MAX_STDIN = 16 * 1024
MAX_OUTPUT = 16 * 1024
WALL_SECONDS = 10


def _kill_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _run(command: list[str], stdin: str, deadline: float):
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd="/work",
        start_new_session=True,
    )
    try:
        process.stdin.write(stdin.encode("utf-8"))
        process.stdin.close()
    except BrokenPipeError:
        pass

    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ, "stdout")
    selector.register(process.stderr, selectors.EVENT_READ, "stderr")
    output = {"stdout": bytearray(), "stderr": bytearray()}
    status = None
    total = 0

    while selector.get_map():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            status = "timeout"
            _kill_group(process)
            break
        for key, _ in selector.select(min(0.1, remaining)):
            chunk = os.read(key.fileobj.fileno(), 4096)
            if not chunk:
                selector.unregister(key.fileobj)
                continue
            allowed = max(0, MAX_OUTPUT - total)
            output[key.data].extend(chunk[:allowed])
            total += min(len(chunk), allowed)
            if len(chunk) > allowed:
                status = "resource_limit"
                _kill_group(process)
                break
        if status:
            break

    selector.close()
    if status:
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            _kill_group(process)
            process.wait()
    else:
        try:
            process.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            status = "timeout"
            _kill_group(process)
            process.wait()
    return process.returncode, bytes(output["stdout"]), bytes(output["stderr"]), status


def _response(status, stdout=b"", stderr=b"", exit_code=None, started=None):
    return {
        "status": status,
        "stdout": stdout.decode("utf-8", errors="replace"),
        "stderr": stderr.decode("utf-8", errors="replace"),
        "duration_ms": max(0, int((time.monotonic() - started) * 1000)) if started else 0,
        "exit_code": exit_code,
    }


def main() -> int:
    started = time.monotonic()
    try:
        raw = sys.stdin.buffer.read(MAX_SOURCE + MAX_STDIN + 1024)
        request = json.loads(raw.decode("utf-8"))
        source = request["source"]
        stdin = request.get("stdin", "")
        if not isinstance(source, str) or not isinstance(stdin, str):
            raise ValueError("invalid source or stdin")
        if len(source.encode("utf-8")) > MAX_SOURCE or len(stdin.encode("utf-8")) > MAX_STDIN:
            raise ValueError("input exceeds configured limit")
        language = os.environ.get("RUNNER_LANGUAGE", "")
        source_files = {
            "python": ("main.py", ["python", "/work/main.py"], None),
            "javascript": ("main.js", ["node", "/work/main.js"], None),
            "c": ("main.c", ["gcc", "-O0", "-std=c11", "/work/main.c", "-o", "/work/program"], ["/work/program"]),
            "cpp": ("main.cpp", ["g++", "-O0", "-std=c++17", "/work/main.cpp", "-o", "/work/program"], ["/work/program"]),
            "java": ("Main.java", ["javac", "/work/Main.java"], ["java", "-cp", "/work", "Main"]),
        }
        if language not in source_files:
            raise ValueError("unsupported language")
        filename, command, run_command = source_files[language]
        with open(f"/work/{filename}", "w", encoding="utf-8") as source_file:
            source_file.write(source)

        deadline = started + WALL_SECONDS
        if run_command is not None:
            compile_code, compile_out, compile_err, compile_status = _run(command, "", deadline)
            if compile_status:
                result = _response(compile_status, compile_out, compile_err, compile_code, started)
            elif compile_code != 0:
                result = _response("compile_error", compile_out, compile_err, compile_code, started)
            else:
                code, out, err, run_status = _run(run_command, stdin, deadline)
                result = _response(run_status or ("completed" if code == 0 else "runtime_error"), out, err, code, started)
        else:
            code, out, err, run_status = _run(command, stdin, deadline)
            result = _response(run_status or ("completed" if code == 0 else "runtime_error"), out, err, code, started)
    except Exception as exc:
        # Report only the exception class; never echo source, paths or environment details.
        result = _response("failed", b"", f"Runner adapter error: {type(exc).__name__}".encode(), None, started)
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
