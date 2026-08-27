FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY . .

CMD ["sh", "-c", "test -n \"$API_PORT\" && exec uvicorn weather_backend.api.application:app --host 0.0.0.0 --port \"$API_PORT\""]
