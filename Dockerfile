FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Cursor state lives in /data (mount a volume to persist it).
ENV CURSOR_PATH=/data/cursor.json
VOLUME ["/data"]

# Default to stdio transport. Override CMD for HTTP mode.
CMD ["python", "server.py"]
