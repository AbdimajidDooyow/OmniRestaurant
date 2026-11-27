FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt 'gunicorn~=27.0.1' \
    && groupadd --gid 10001 omni \
    && useradd --uid 10001 --gid 10001 --no-create-home omni \
    && install -d -o omni -g omni /app/staticfiles

COPY backend/ ./
COPY deployment/provision_database.py ./
USER omni
