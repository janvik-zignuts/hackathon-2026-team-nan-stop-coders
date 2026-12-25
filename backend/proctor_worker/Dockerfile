# The proctor worker. Build from the backend folder:
# docker build -f proctor_worker/Dockerfile -t verviq-proctor .

# PyTorch is large and only needed to make the ONNX file, so it stays in this stage
FROM python:3.12-slim AS models
WORKDIR /build
COPY proctor_worker/requirements-export.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
    -r requirements-export.txt
COPY proctor_worker/__init__.py proctor_worker/export_detector.py \
    proctor_worker/fetch_face_model.py ./proctor_worker/
RUN python proctor_worker/export_detector.py proctor_worker/models \
    && python -m proctor_worker.fetch_face_model

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# MediaPipe and OpenCV load these, also without a screen
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libegl1 libgl1 libgles2 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements-proctor.txt .
RUN pip install --no-cache-dir -r requirements-proctor.txt

COPY proctor_worker ./proctor_worker
# Only the contract of the messages in the room, not the agent itself
COPY voice_agent/__init__.py voice_agent/contract.py ./voice_agent/
COPY --from=models /build/proctor_worker/models ./proctor_worker/models

RUN useradd --system --create-home appuser && chown appuser /app
USER appuser

CMD ["python", "-m", "proctor_worker.main"]
