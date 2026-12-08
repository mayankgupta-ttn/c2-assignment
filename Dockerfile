FROM python:3.11-slim

WORKDIR /app

# Keep Python output unbuffered and avoid writing .pyc files inside container
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY test/docs/ ./test/docs/

EXPOSE 8000 8001
