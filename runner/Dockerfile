FROM docker:27.5.1-cli
RUN apk add --no-cache python3 py3-pip \
    && addgroup -g 10001 runner \
    && adduser -D -u 10001 -G runner runner
WORKDIR /app
COPY requirements.txt /tmp/requirements.txt
RUN python3 -m pip install --no-cache-dir --break-system-packages -r /tmp/requirements.txt
COPY . /app/runner
USER 10001:10001
EXPOSE 8081
ENTRYPOINT ["python3", "-m", "runner.api.main"]
