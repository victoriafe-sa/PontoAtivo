FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH=/app/.venv/bin:$PATH PYTHONPATH=/app/src HF_HOME=/app/cache/huggingface \
    PONTOATIVO_ENCONTROS_DB=/app/storage/encontros.sqlite3 \
    PONTOATIVO_HOST=0.0.0.0 PORT=8000
WORKDIR /app

# Dependências fixadas em uv.lock; uv é usado apenas durante a construção.
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /uvx /bin/
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY site ./site
COPY dados/rag/catalogo.csv ./dados/rag/catalogo.csv
COPY dados/rag/fontes ./dados/rag/fontes
COPY dados/mapa ./dados/mapa
RUN mkdir -p dados/rag/vetorial dados/rag/gerado storage cache/huggingface \
    && useradd --create-home --uid 10001 app \
    && chown -R app:app /app
USER app
EXPOSE 8000
CMD ["python", "-m", "pontoativo_rag.web"]
