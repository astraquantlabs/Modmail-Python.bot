import asyncio

from runner.sandbox.engine import ContainerEngine, ExecutionLimits


class FakeProcess:
    def __init__(self, stdout=b'{"status":"completed","stdout":"ok","stderr":"","duration_ms":1,"exit_code":0}', stderr=b"", returncode=0):
        self.stdout_data = stdout
        self.stderr_data = stderr
        self.returncode = returncode
        self.killed = False

    async def communicate(self, input=None):
        self.input = input
        return self.stdout_data, self.stderr_data

    def kill(self):
        self.killed = True

    async def wait(self):
        return self.returncode


def test_execution_limits_match_approved_hard_ceilings():
    limits = ExecutionLimits.for_language("python")
    java = ExecutionLimits.for_language("java")

    assert limits.memory_mb == 256
    assert java.memory_mb == 512
    assert limits.wall_seconds == 10
    assert limits.cpu_cores == 1
    assert limits.pids == 64
    assert limits.output_bytes == 16 * 1024
    assert limits.source_bytes == 32 * 1024
    assert limits.stdin_bytes == 16 * 1024


def test_engine_uses_fixed_runtime_and_cleans_up_after_success(monkeypatch):
    calls = []
    process = FakeProcess()

    async def fake_create(*args, **kwargs):
        calls.append((args, kwargs))
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    engine = ContainerEngine(docker_binary="docker")
    result = asyncio.run(engine.run("python", "print('ok')", ""))

    assert result.stdout == "ok"
    assert calls[0][0][0:3] == ("docker", "run", "--rm")
    assert calls[0][1]["stdin"] == asyncio.subprocess.PIPE
    assert calls[0][1]["stdout"] == asyncio.subprocess.PIPE
    assert calls[0][1]["stderr"] == asyncio.subprocess.PIPE
    assert calls[1][0][:3] == ("docker", "rm", "-f")


def test_engine_never_places_user_source_in_runtime_arguments(monkeypatch):
    calls = []

    process = FakeProcess()

    async def fake_create(*args, **kwargs):
        calls.append((args, kwargs))
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    source = "print('secret source')"
    asyncio.run(ContainerEngine().run("python", source, "input"))

    assert all(source not in str(args) for args, _ in calls)
    assert source in process.input.decode()


def test_engine_rejects_source_and_stdin_over_hard_limits():
    engine = ContainerEngine()
    for source, stdin in (("x" * 32769, ""), ("pass", "x" * 16385)):
        try:
            asyncio.run(engine.run("python", source, stdin))
        except ValueError:
            pass
        else:
            raise AssertionError("oversized execution request was accepted")


def test_engine_truncates_untrusted_result_output(monkeypatch):
    payload = (
        '{"status":"completed","stdout":"' + ("x" * 20000)
        + '","stderr":"","duration_ms":1,"exit_code":0}'
    ).encode()

    async def fake_create(*args, **kwargs):
        return FakeProcess(stdout=payload)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    result = asyncio.run(ContainerEngine().run("python", "pass", ""))

    assert len(result.stdout.encode()) <= 16 * 1024
    assert result.status == "resource_limit"


def test_engine_timeout_kills_execution_and_still_attempts_cleanup(monkeypatch):
    calls = []
    class SlowProcess(FakeProcess):
        async def communicate(self, input=None):
            await asyncio.sleep(1)
            return self.stdout_data, self.stderr_data

    async def fake_create(*args, **kwargs):
        calls.append(args)
        if args[1] == "run":
            return SlowProcess()
        return FakeProcess(stdout=b"", returncode=0)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    engine = ContainerEngine(timeout_seconds=0.01)
    result = asyncio.run(engine.run("python", "while True: pass", ""))

    assert result.status == "timeout"
    assert calls[-1][:3] == ("docker", "rm", "-f")


def test_caller_cannot_raise_global_execution_ceilings(monkeypatch):
    calls = []
    process = FakeProcess()

    async def fake_create(*args, **kwargs):
        calls.append((args, kwargs))
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    raised = ExecutionLimits(
        memory_mb=4096,
        wall_seconds=99,
        cpu_cores=16,
        pids=4096,
        output_bytes=1024 * 1024,
        source_bytes=1024 * 1024,
        stdin_bytes=1024 * 1024,
    )
    result = asyncio.run(ContainerEngine().run("python", "pass", "", limits=raised))

    command = calls[0][0]
    assert result.status == "completed"
    assert command[command.index("--memory") + 1] == "256m"
    assert command[command.index("--memory-swap") + 1] == "256m"
    assert command[command.index("--cpus") + 1] == "1"
    assert command[command.index("--pids-limit") + 1] == "64"


def test_engine_failure_still_attempts_container_cleanup(monkeypatch):
    calls = []

    async def fake_create(*args, **kwargs):
        calls.append(args)
        if args[1] == "run":
            return FakeProcess(stdout=b"", returncode=125)
        return FakeProcess(stdout=b"", returncode=0)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    result = asyncio.run(ContainerEngine().run("python", "pass", ""))

    assert result.status == "failed"
    assert calls[-1][:3] == ("docker", "rm", "-f")
