# Backend image: FastAPI API + LangGraph agent.
#
# Build and run on its own:
#   docker build -t event-backend .
#   docker run --env-file .env -p 8000:8000 event-backend
#
# Usually started through docker-compose.yml in the repository root instead.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# uv installs the exact package versions pinned in uv.lock.
RUN pip install --no-cache-dir uv

# Install dependencies before copying the code, so this slow layer is reused
# whenever only the application code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .

# Run as a normal user instead of root. data/ holds the ChromaDB index, logs/ the log file.
RUN useradd --create-home appuser \
    && mkdir -p data logs \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Apply database migrations, add the starter venues and events, then start the API.
CMD ["sh", "-c", "alembic upgrade head && python -m database.seed && uvicorn api.chat:app --host 0.0.0.0 --port 8000"]
