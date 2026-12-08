#!/bin/sh
# Liga, pausa ou mostra o estado do PontoAtivo na Azure.
#
#   ./docker/azure-app.sh ligar     # plano B1 (~US$ 0,02/h do crédito) e app ligado
#   ./docker/azure-app.sh pausar    # app parado e plano F1 (gratuito)
#   ./docker/azure-app.sh estado
#
# Parar o app não basta para economizar: o plano B1 cobra enquanto existir.
# Por isso "pausar" também rebaixa o plano para o F1, que é gratuito mas não
# comporta o app (1 GB de memória); "ligar" volta para o B1.
set -e

GRUPO="${AZURE_GRUPO:-pontoativo-rg}"
PLANO="${AZURE_PLANO:-pontoativo-plano}"
APP="${AZURE_APP:-pontoativo}"

if command -v az >/dev/null 2>&1; then :
elif [ -x "$HOME/.azure-cli-venv/bin/az" ]; then az() { "$HOME/.azure-cli-venv/bin/az" "$@"; }
else echo "Instale o Azure CLI (veja docs/implantacao-azure.md)." >&2; exit 1
fi

case "$1" in
    ligar)
        az appservice plan update -g "$GRUPO" -n "$PLANO" --sku B1 --output none
        az webapp config set -g "$GRUPO" -n "$APP" --always-on true --output none
        az webapp start -g "$GRUPO" -n "$APP"
        url="https://$(az webapp show -g "$GRUPO" -n "$APP" --query defaultHostName -o tsv)"
        echo "Ligando $url ..."
        for _ in $(seq 1 40); do
            [ "$(curl -s -m 20 -o /dev/null -w '%{http_code}' "$url/")" = 200 ] && { echo "No ar: $url"; exit 0; }
            sleep 15
        done
        echo "Ainda não respondeu; veja: az webapp log tail -g $GRUPO -n $APP" >&2
        exit 1
        ;;
    pausar)
        az webapp stop -g "$GRUPO" -n "$APP"
        az webapp config set -g "$GRUPO" -n "$APP" --always-on false --output none
        az appservice plan update -g "$GRUPO" -n "$PLANO" --sku F1 --output none
        echo "Pausado: app parado e plano no F1 (gratuito)."
        ;;
    estado)
        echo "App:   $(az webapp show -g "$GRUPO" -n "$APP" --query state -o tsv)"
        echo "Plano: $(az appservice plan show -g "$GRUPO" -n "$PLANO" --query sku.name -o tsv)"
        ;;
    *)
        echo "Uso: $0 ligar|pausar|estado" >&2
        exit 2
        ;;
esac
