FROM eclipse-temurin:21.0.6_7-jdk
RUN apt-get update && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home runner
WORKDIR /opt/runner
COPY runner/images/common/adapter.py /opt/runner/adapter.py
USER 10001:10001
ENV RUNNER_LANGUAGE=java
CMD ["python3", "/opt/runner/adapter.py"]
