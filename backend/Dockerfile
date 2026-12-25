# Python 3.12 is the minimum: scripts/seed.py uses its generic function syntax.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# The worker makes recordings smaller with it
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copied by name so that stray local files never end up in the image.
COPY alembic.ini logging.ini ./
COPY alembic ./alembic
COPY scripts ./scripts
COPY src ./src
# Only the contract that the API shares with the voice agent, not the agent itself
COPY voice_agent/__init__.py voice_agent/contract.py ./voice_agent/
# The same for the proctor worker
COPY proctor_worker/__init__.py proctor_worker/contract.py ./proctor_worker/

RUN useradd --system --no-create-home appuser
USER appuser

EXPOSE 10000

# Render sets PORT and terminates HTTPS at its proxy. Trusting the forwarded
# headers keeps redirect URLs on https.
CMD ["sh", "-c", "exec uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-10000} --forwarded-allow-ips='*'"]
