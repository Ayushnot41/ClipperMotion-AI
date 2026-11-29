FROM python:3.11-slim

WORKDIR /app

# Install system FFmpeg + OpenCV runtime libs
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend

RUN mkdir -p /app/backend/data /app/backend/storage/uploads /app/backend/storage/media /app/backend/storage/exports /app/backend/storage/projects /app/backend/tmp /app/backend/.cache/hf \
    && chmod -R 777 /app/backend/data /app/backend/storage /app/backend/tmp /app/backend/.cache

ENV PYTHONPATH=/app
ENV CLIPPER_DATA=/app/backend/data
ENV CLIPPER_STORAGE=/app/backend/storage
ENV HF_HOME=/app/backend/.cache/hf
ENV HUGGINGFACE_HUB_CACHE=/app/backend/.cache/hf
ENV CLIPPER_LOCAL=1
ENV CLIPPER_REQUIRE_AUTH=0
ENV CLIPPER_MODEL=tiny.en
ENV CLIPPER_ALLOW_VERCEL_PREVIEWS=1
ENV PYTHONUTF8=1

EXPOSE 7860

CMD ["sh", "-c", "uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-7860}"]
