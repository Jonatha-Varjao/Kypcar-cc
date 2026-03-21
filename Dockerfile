FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Instalar dependências primeiro (cache de layers)
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copiar código da aplicação
COPY . .
RUN uv sync --frozen --no-dev

CMD ["uv", "run", "uvicorn", "app.web.app:app", "--host", "0.0.0.0", "--port", "8000"]
