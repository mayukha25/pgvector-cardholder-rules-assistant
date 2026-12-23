FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.lock .
# Hash-pinned: a changed or tampered package fails the build (requirements.txt lists the direct packages;
# regenerate the lock with scripts/pins.py lock).
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY embedding_worker.py .
CMD ["python", "embedding_worker.py"]