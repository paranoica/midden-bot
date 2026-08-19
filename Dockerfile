FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY midden ./midden
RUN uv sync --locked --no-dev

ENV MIDDEN_DB_PATH=/data/midden.db \
    MIDDEN_PROMPTS_DIR=/data/prompts \
    MIDDEN_AUDIO_DIR=/data/audio \
    MIDDEN_FIXTURES_DIR=/data/fixtures
VOLUME ["/data"]

CMD ["uv", "run", "--locked", "python", "-m", "midden"]
