FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CHROME_BIN=/usr/bin/chromium

# Chromium + driver para los scripts que usan Selenium (!valores, etc.)
RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium chromium-driver \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/brain
COPY brain/requirements.txt /app/brain/requirements.txt
RUN pip install --no-cache-dir -r /app/brain/requirements.txt

# Código del cerebro (incluye brain/scripts/python)
COPY brain/ /app/brain/
COPY office-3d/ /app/office-3d/
RUN date -u +"%Y-%m-%dT%H:%M:%SZ" > /app/.botillero-build-timestamp

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
