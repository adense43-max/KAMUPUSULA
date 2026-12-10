FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    KAMUPUSULA_STATIC_DIR=/app/public

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates tzdata && rm -rf /var/lib/apt/lists/*
ENV TZ=Europe/Istanbul

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY web ./web

# Build the crawlable pages once per image, using the currently live API.
# Browser scripts are configured for same-origin API requests after migration.
ARG BUILD_API_URL=https://kamupusula-api.onrender.com
ARG BUILD_SITE_URL=https://kamupusula.onrender.com
RUN mkdir -p /app/public && \
    BUILD_API_URL="${BUILD_API_URL}" \
    CLIENT_API_URL="" \
    SITE_URL="${BUILD_SITE_URL}" \
    PUBLISH_DIR=/app/public \
    python /app/web/build.py

COPY entrypoint.sh ./entrypoint.sh
RUN chmod +x /app/entrypoint.sh

EXPOSE 8080

CMD ["/app/entrypoint.sh"]
