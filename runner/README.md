# Self-hosted isolated code runner

This service is optional and is deployed separately from the Discord bot. The bot never evaluates or executes submitted source code. It sends a bounded request to this service; the service starts a disposable container for one execution and removes it afterward.

## Supported languages and fixed limits

| Language | Image family | Memory | Wall time |
|---|---|---:|---:|
| Python 3.12 | Python | 256 MiB | 10 seconds |
| JavaScript (Node.js 22) | Node.js | 256 MiB | 10 seconds |
| C (GCC) | GCC | 256 MiB | 10 seconds |
| C++ (G++) | GCC | 256 MiB | 10 seconds |
| Java 21 | Eclipse Temurin JDK | 512 MiB | 10 seconds |

All languages share these hard ceilings:

- 1 CPU core and 64 processes per execution container.
- At most 2 concurrent executions across the runner API; additional requests receive HTTP 429.
- 16 KB combined standard output and standard error.
- 32 KB source and 16 KB standard input.
- No network access from execution containers.
- Non-root UID, read-only image filesystem, dropped Linux capabilities, no-new-privileges, default Docker seccomp, and bounded temporary filesystems.
- A fresh container per request; the runner attempts forced cleanup after success, timeout, and failure.

For Java, submit a public class named `Main`. The runner compiles and executes `Main.java` inside the same temporary container.

## Host requirements

- A Linux host with Docker Engine and Docker Compose v2.
- Rootless Docker is strongly recommended. The runner API needs access to a Docker socket; access to a rootful Docker socket is effectively host-root access.
- A dedicated host or VM is recommended for the runner. Do not mount the Docker socket into the Discord bot container.
- The Docker CLI socket must be available to the runner service account.

This service is not designed to run Docker inside Android Termux or on a shared bot host where untrusted users can access the Docker daemon.

## Build the five language images

Run these commands from the repository root. Generate a new secret and keep it private:

```bash
export RUNNER_API_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
export DOCKER_SOCKET="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
export DOCKER_GID="$(stat -c '%g' "$DOCKER_SOCKET")"

docker compose -f runner/docker-compose.yml --profile build-images build
```

If your rootless Docker socket is at a different path, set `DOCKER_SOCKET` to that exact socket path. Do not change it to a rootful socket merely to make permissions work.

## Start the API

Keep the same exported variables in the shell, then run:

```bash
docker compose -f runner/docker-compose.yml up -d runner
docker compose -f runner/docker-compose.yml ps
```

The Compose file binds port 8081 to `127.0.0.1` only. The public health endpoint returns only `{"status":"ok"}`:

```bash
curl http://127.0.0.1:8081/health
```

The runner API requires a bearer token of at least 32 characters. Do not commit the token, put it in Discord messages, or include it in issue reports. If exposed, rotate it and restart the runner.

## HTTP API

### `POST /v1/execute`

Headers:

```http
Authorization: Bearer YOUR_RUNNER_API_TOKEN
Content-Type: application/json
```

Request:

```json
{
  "language": "python",
  "source": "print(input())",
  "stdin": "hello from stdin\n"
}
```

Response:

```json
{
  "status": "completed",
  "stdout": "hello from stdin\n",
  "stderr": "",
  "duration_ms": 8,
  "exit_code": 0
}
```

Possible execution statuses include `completed`, `compile_error`, `runtime_error`, `timeout`, `resource_limit`, and `failed`. Invalid requests return HTTP 400, oversized requests return HTTP 413, missing or invalid authentication returns HTTP 401, and temporary engine failures return HTTP 503.

The API accepts only the five allowlisted language identifiers: `python`, `javascript`, `c`, `cpp`, and `java`. Unknown fields are ignored; source is never interpolated into a Docker command or shell string.

## Network and deployment security

- Keep the API on loopback or a private service network. The included Compose configuration does not publish it on all host interfaces.
- For a remote bot, put the API behind a TLS reverse proxy or a private authenticated network. Never expose plain HTTP bearer authentication to the public internet.
- Use a dedicated rootless Docker daemon or isolated VM. Anyone who can access the runner API with its token can request code execution inside the disposable containers.
- Do not put Discord tokens, provider tokens, user files, or host secrets in runner images or container environment variables.
- Do not add host directory mounts, Docker socket mounts, privileged mode, host networking, or extra Linux capabilities to execution containers.
- Keep the host kernel and Docker Engine patched. Container isolation is a defense-in-depth boundary, not a substitute for a separate VM when processing hostile code.
- The runner uses fixed local image tags (`:v1`) and Docker is instructed not to pull images during execution. The Dockerfiles use versioned upstream base-image tags. Before a production release, resolve and pin each base image to a reviewed digest, then rebuild and test it periodically.
- Review upstream image updates and rebuild all five images after security updates.

## Troubleshooting

- **Runner exits immediately:** verify `RUNNER_API_TOKEN` is set and at least 32 characters.
- **Docker permission denied:** verify `DOCKER_SOCKET` points to the active rootless socket and `DOCKER_GID` matches its group. Do not solve this by granting broad rootful socket access.
- **Image not found:** rebuild with `--profile build-images`.
- **HTTP 401:** verify the bot provider and runner use the same token.
- **HTTP 503 or generic execution failure:** check runner logs locally. Do not publish logs containing infrastructure details.
- **Docker unavailable:** the runner cannot execute code, but the main Discord bot can still run without this optional service.

## Opt-in integration tests

After building all five images, run:

```bash
RUNNER_DOCKER_TESTS=1 python -m pytest -q tests/runner
```

Without `RUNNER_DOCKER_TESTS=1`, Docker integration tests are skipped. The normal CI suite tests request validation, authentication, command construction, hard limits, cleanup behavior, and failure handling without executing user code on the CI host.


The unauthenticated readiness route is **`GET /health`**. It returns only `{"status":"ok"}` and does not reveal credentials, environment variables, host paths or container-runtime details.
