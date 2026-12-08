FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --only-binary=:all: faster-whisper==1.2.1 ctranslate2==4.6.3 av==16.0.1 onnxruntime==1.23.2 fastapi==0.121.3 uvicorn==0.38.0 python-multipart==0.0.20
WORKDIR /srv
COPY server.py /srv/server.py
USER 1000:1000
ENTRYPOINT ["python", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--no-access-log"]
