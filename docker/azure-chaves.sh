#!/bin/sh
# Copia as chaves de API do .env local para as configurações do App Service,
# sem mostrá-las na tela. Só envia as que estiverem preenchidas no .env.
#
#   ./docker/azure-chaves.sh
#
# As chaves ficam só no .env (ignorado pelo Git) e na Azure; nunca no repositório.
set -e
cd "$(dirname "$0")/.."

GRUPO="${AZURE_GRUPO:-pontoativo-rg}"
APP="${AZURE_APP:-pontoativo}"
CHAVES="GEMINI_API_KEY DEEPSEEK_API_KEY PONTOATIVO_LLM_API_KEY PONTOATIVO_ORS_API_KEY PONTOATIVO_ADMIN_PASSWORD PONTOATIVO_GMAIL_APP_PASSWORD"

if command -v az >/dev/null 2>&1; then :
elif [ -x "$HOME/.azure-cli-venv/bin/az" ]; then az() { "$HOME/.azure-cli-venv/bin/az" "$@"; }
else echo "Instale o Azure CLI (veja docs/implantacao-azure.md)." >&2; exit 1
fi

[ -f .env ] || { echo "Crie o .env (cp .env.example .env) e preencha as chaves." >&2; exit 1; }

# Monta um JSON temporário com as chaves preenchidas, legível só por você.
arquivo=$(mktemp)
chmod 600 "$arquivo"
trap 'rm -f "$arquivo"' EXIT
enviadas=$(python3 - "$arquivo" $CHAVES <<'EOF'
import json, sys
from pathlib import Path
destino, nomes = sys.argv[1], sys.argv[2:]
valores = {}
for linha in Path(".env").read_text(encoding="utf-8").splitlines():
    linha = linha.strip()
    if not linha or linha.startswith("#") or "=" not in linha:
        continue
    nome, valor = linha.split("=", 1)
    nome, valor = nome.strip(), valor.strip().strip('"').strip("'")
    if nome in nomes and valor:
        valores[nome] = valor
Path(destino).write_text(json.dumps([{"name": k, "value": v, "slotSetting": False}
                                     for k, v in valores.items()]))
print(" ".join(valores))
EOF
)

if [ -z "$enviadas" ]; then
    echo "Nenhuma chave preenchida no .env. Preencha: $CHAVES" >&2
    exit 1
fi
az webapp config appsettings set -g "$GRUPO" -n "$APP" --settings "@$arquivo" --output none
echo "Enviadas para a Azure: $enviadas"
echo "O app reinicia sozinho para usar as novas chaves."
