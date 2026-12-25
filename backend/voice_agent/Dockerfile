# The live interview agent for LiveKit Cloud. scripts/deploy_agent.sh builds with it.
# The voice detection model needs glibc, so not an Alpine image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt requirements-agent.txt ./
RUN pip install --no-cache-dir -r requirements-agent.txt

COPY voice_agent ./voice_agent

RUN useradd --system --create-home appuser && chown appuser /app
USER appuser

CMD ["python", "-m", "voice_agent.main", "start"]
