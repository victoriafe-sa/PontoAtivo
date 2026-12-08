# Imagem do PontoAtivo: site, agenda de encontros e assistente RAG.
# O modelo de linguagem (Ollama) roda fora desta imagem; veja docker-compose.yml.
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Cache do modelo de embeddings (E5) num volume, para não baixar a cada início.
    HF_HOME=/app/cache/huggingface \
    PONTOATIVO_HOST=0.0.0.0 \
    PONTOATIVO_ENCONTROS_DB=/app/estado/encontros.sqlite3

WORKDIR /app

# PyTorch de CPU: bem menor que o padrão com CUDA e suficiente para os embeddings.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

# Dependências primeiro, para aproveitar o cache das camadas entre builds.
COPY pyproject.toml README.md ./
RUN mkdir -p src/pontoativo_rag && touch src/pontoativo_rag/__init__.py \
    && pip install -e . \
    && rm -rf src

# Em execução o servidor só lê src/, site/ e dados/.
COPY src ./src
COPY site ./site
COPY dados ./dados
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY docker/backup_diario.py /usr/local/bin/backup_diario.py

# Instalação editável: o servidor encontra site/ e dados/ a partir de src/.
RUN pip install --no-deps -e . \
    && useradd --create-home --uid 1000 pontoativo \
    && mkdir -p dados/rag/vetorial estado cache/huggingface \
    && chown -R pontoativo:pontoativo /app \
    && chmod +x /usr/local/bin/entrypoint.sh

USER pontoativo

EXPOSE 8766
# Índice, banco e cache ficam nos volumes declarados no docker-compose.yml.

HEALTHCHECK --interval=30s --timeout=5s --start-period=10m --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8766/', timeout=4)"

ENTRYPOINT ["entrypoint.sh"]
CMD ["python", "-m", "pontoativo_rag.web"]


# Imagem da nuvem (Azure App Service): já leva o índice do RAG e o modelo E5,
# gerados no computador por docker/publicar-azure.sh, para subir em segundos.
# Sem volumes: a Azure guarda o banco de contas em /home (veja o script).
FROM base AS nuvem
ENV HF_HOME=/app/modelos/huggingface \
    HF_HUB_OFFLINE=1 \
    PONTOATIVO_AUTO_INGEST=0
COPY --chown=pontoativo:pontoativo docker/nuvem/vetorial ./dados/rag/vetorial
COPY --chown=pontoativo:pontoativo docker/nuvem/huggingface ./modelos/huggingface
