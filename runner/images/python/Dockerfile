FROM python:3.12.10-alpine3.21
RUN adduser -D -u 10001 runner
WORKDIR /opt/runner
COPY runner/images/common/adapter.py /opt/runner/adapter.py
USER 10001:10001
ENV RUNNER_LANGUAGE=python PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD ["python3", "/opt/runner/adapter.py"]
