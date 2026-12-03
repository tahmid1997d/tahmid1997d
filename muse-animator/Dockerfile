FROM python:3.11-slim

RUN apt-get update && apt-get install -y ffmpeg fonts-noto-core && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces runs the app as user 1000, so the app folder must be writable by that user
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .
RUN mkdir -p output assets && chown -R user:user /app

USER user
EXPOSE 8000

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
