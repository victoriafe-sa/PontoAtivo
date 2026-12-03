#!/usr/bin/env bash
# Comando de inicialização do PontoAtivo no Azure App Service (Linux, Python 3.11).
# Configure em: Configuração > Configurações gerais > Comando de inicialização:
#   bash scripts/azure-iniciar.sh
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH=src
# /home é a única pasta que sobrevive a reinícios no App Service.
export HF_HOME="${HF_HOME:-/home/cache/huggingface}"
export PONTOATIVO_ENCONTROS_DB="${PONTOATIVO_ENCONTROS_DB:-/home/data/encontros.sqlite3}"
mkdir -p "$HF_HOME" "$(dirname "$PONTOATIVO_ENCONTROS_DB")"

# O índice do RAG não vai para o Git: na primeira subida ele é gerado aqui
# (baixa o modelo de embeddings e leva alguns minutos).
if [ ! -d dados/rag/vetorial ] || [ -z "$(ls -A dados/rag/vetorial 2>/dev/null)" ]; then
  echo "Gerando o índice do RAG (primeira inicialização)…"
  python -m pontoativo_rag.ingestao
fi

exec python -m pontoativo_rag.web --host 0.0.0.0 --porta "${PORT:-8000}"
