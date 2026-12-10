#!/bin/sh
# Cria ou atualiza o índice vetorial antes de subir o servidor, mas só quando as
# fontes do assistente mudaram (por exemplo, depois de um git pull e de um build).
# A ingestão é incremental: trechos já indexados são reaproveitados.
set -e

INDICE=/app/dados/rag/vetorial
MARCA="$INDICE/.fontes.sha256"

if [ "${PONTOATIVO_AUTO_INGEST:-1}" = "1" ]; then
    atual=$(cd /app/dados/rag && find catalogo.csv fontes -type f -print0 | sort -z \
        | xargs -0 sha256sum | sha256sum | cut -d' ' -f1)
    if [ ! -f "$INDICE/chroma.sqlite3" ] || [ "$(cat "$MARCA" 2>/dev/null)" != "$atual" ]; then
        echo "Fontes novas ou índice ausente: executando a ingestão..."
        python -m pontoativo_rag.ingestao
        echo "$atual" > "$MARCA"
    fi
fi

# Backup diário do banco (na Azure, PONTOATIVO_BACKUP_DIR=/home/data/backups).
if [ -n "${PONTOATIVO_BACKUP_DIR:-}" ]; then
    python /usr/local/bin/backup_diario.py &
fi

exec "$@"
