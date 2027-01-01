FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user for runtime execution
RUN useradd --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ap.py ./
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8000 8001

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
