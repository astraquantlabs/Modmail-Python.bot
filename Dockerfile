FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY . .

RUN python -m compileall -q main.py bot \
    && mkdir -p /app/data \
    && chown -R 10001:10001 /app

USER 10001:10001

VOLUME ["/app/data"]

CMD ["python", "main.py"]
