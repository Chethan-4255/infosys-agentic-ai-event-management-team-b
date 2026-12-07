# Backend image: FastAPI API + LangGraph agent.
#
# Build and run on its own:
#   docker build -t event-backend .
#   docker run --env-file .env -p 8000:8000 event-backend
#
# Usually started through docker-compose.yml in the repository root, or built by
# Render from render.yaml.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH" \
    FASTEMBED_CACHE_PATH=/app/.cache/fastembed

WORKDIR /app

# uv installs the exact package versions pinned in uv.lock.
RUN pip install --no-cache-dir uv

# Install dependencies before copying the code, so this slow layer is reused
# whenever only the application code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Download the embedding model into the image, so the first request after a start
# does not have to wait for it. Keep the name the same as MODEL_NAME in rag/knowledge.py.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5')"

COPY . .

# Run as a normal user instead of root. logs/ holds the log file and data/uploads
# holds uploaded images when Cloudflare R2 is not configured.
RUN useradd --create-home appuser \
    && mkdir -p logs data/uploads \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# On start: apply database migrations, add the starter venues and events, then run
# the API. Hosts such as Render say which port to listen on through PORT.
# An admin account is created when both SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD are set.
CMD ["sh", "-c", "alembic upgrade head && python -m database.seed ${SEED_ADMIN_PASSWORD:+${SEED_ADMIN_EMAIL:+--admin-email \"$SEED_ADMIN_EMAIL\"}} && exec uvicorn api.chat:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'"]
