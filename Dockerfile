# Stage 1: Build React Mini App
FROM node:20-alpine AS frontend-builder
WORKDIR /frontend
COPY game_hub_bot/webapp/frontend/package*.json ./
RUN npm ci
COPY game_hub_bot/webapp/frontend/ ./
RUN npm run build

# Stage 2: Python Bot + FastAPI Server
FROM python:3.11-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY game_hub_bot/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY game_hub_bot/ ./
COPY --from=frontend-builder /frontend/dist ./webapp/frontend/dist

EXPOSE 8080
CMD ["python", "main.py"]
