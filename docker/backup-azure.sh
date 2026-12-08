#!/bin/sh
# Baixa uma cópia do banco de contas e encontros que fica no App Service.
#
#   ./docker/backup-azure.sh            # salva em backups/encontros-AAAAMMDD-HHMM.sqlite3
#
# O app precisa estar ligado (o site de arquivos da Azure, Kudu, para junto com ele).
# O banco fica em /home/data, que sobrevive a reinícios e a novas publicações,
# mas não tem cópia automática. Os backups contêm dados pessoais: não versione.
set -e
cd "$(dirname "$0")/.."

GRUPO="${AZURE_GRUPO:-pontoativo-rg}"
APP="${AZURE_APP:-pontoativo}"

if command -v az >/dev/null 2>&1; then :
elif [ -x "$HOME/.azure-cli-venv/bin/az" ]; then az() { "$HOME/.azure-cli-venv/bin/az" "$@"; }
else echo "Instale o Azure CLI (veja docs/implantacao-azure.md)." >&2; exit 1
fi

token=$(az account get-access-token --query accessToken -o tsv)
kudu="https://$APP.scm.azurewebsites.net/api/vfs/data"
mkdir -p backups
destino="backups/encontros-$(date +%Y%m%d-%H%M).sqlite3"

# O SQLite pode manter mudanças recentes no arquivo -wal; baixa os dois.
for sufixo in "" "-wal"; do
    codigo=$(curl -s -o "$destino$sufixo" -w "%{http_code}" \
        -H "Authorization: Bearer $token" "$kudu/encontros.sqlite3$sufixo")
    if [ "$codigo" != 200 ]; then
        rm -f "$destino$sufixo"
        [ -z "$sufixo" ] && { echo "Falha ao baixar o banco (HTTP $codigo). O app está ligado?" >&2; exit 1; }
    fi
done
echo "Backup salvo em $destino"
