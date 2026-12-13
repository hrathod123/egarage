FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev ca-certificates tzdata && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 egarage && useradd --uid 10001 --gid 10001 --create-home egarage
COPY requirements.txt /tmp/requirements.txt
COPY deployment/linux_requirements.py /tmp/linux_requirements.py
RUN python /tmp/linux_requirements.py /tmp/requirements.txt /tmp/requirements-linux.txt \
    && python -m pip install --no-cache-dir -r /tmp/requirements-linux.txt \
    && python -m pip check \
    && python -c "import django, daphne, channels, channels_redis, psycopg, redis, requests, reportlab, PIL, dotenv"
COPY . /app
RUN mkdir -p /app/staticfiles /app/media && chown -R 10001:10001 /app/staticfiles /app/media
USER 10001:10001
EXPOSE 8000
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
