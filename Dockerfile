FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY daycare_rankings ./daycare_rankings
COPY web ./web
COPY data ./data

EXPOSE 8080

CMD ["sh", "-c", "uvicorn daycare_rankings.webapp:app --host 0.0.0.0 --port ${PORT:-8080}"]
