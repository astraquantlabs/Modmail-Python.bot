FROM node:22.14.0-alpine3.21
RUN apk add --no-cache python3 && adduser -D -u 10001 runner
WORKDIR /opt/runner
COPY runner/images/common/adapter.py /opt/runner/adapter.py
USER 10001:10001
ENV RUNNER_LANGUAGE=javascript
CMD ["python3", "/opt/runner/adapter.py"]
