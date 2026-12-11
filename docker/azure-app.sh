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

# Windows (Git Bash): o Azure CLI fica fora do PATH do Git Bash. O MSYS_NO_PATHCONV
# herdado do publicar-azure.sh impediria o curl de achar o /dev/null (erro 23) e
# pararia o aquecimento; aqui ele não é necessário.
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        PATH="$PATH:/c/Program Files/Microsoft SDKs/Azure/CLI2/wbin"
        unset MSYS_NO_PATHCONV
        ;;
esac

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
        no_ar=""
        for _ in $(seq 1 40); do
            [ "$(curl -s -m 20 -o /dev/null -w '%{http_code}' "$url/")" = 200 ] && { no_ar=1; break; }
            sleep 15
        done
        if [ -z "$no_ar" ]; then
            echo "Ainda não respondeu; veja: az webapp log tail -g $GRUPO -n $APP" >&2
            exit 1
        fi
        echo "No ar: $url"
        # No B1 o modelo de embeddings leva ~2 min para carregar depois da subida:
        # uma pergunta de aquecimento espera por ele, para a primeira pessoa não esperar.
        # A pergunta vai sem acentos: no Windows o curl envia os acentos fora do UTF-8
        # e o servidor recusa a pergunta (HTTP 400).
        echo "Aquecendo o assistente (até ~3 min)..."
        inicio=$(date +%s)
        codigo=$(curl -s -m 300 -o /dev/null -w '%{http_code}' -X POST "$url/api/perguntar" \
            -H "Content-Type: application/json" -H "Origin: $url" \
            -d '{"pergunta":"como faco matricula no Centro Olimpico?","foco":"duvidas"}')
        if [ "$codigo" = 200 ]; then
            echo "Pronto: assistente respondeu em $(( $(date +%s) - inicio )) s. Pode usar o site."
        else
            echo "O site está no ar, mas o aquecimento respondeu HTTP $codigo; veja os logs." >&2
        fi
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
        # Crédito do Azure for Students (conta do tipo Microsoft Customer Agreement).
        conta=$(az rest --method get --url "https://management.azure.com/providers/Microsoft.Billing/billingAccounts?api-version=2020-05-01" --query "value[0].name" -o tsv 2>/dev/null) || true
        perfil=$(az rest --method get --url "https://management.azure.com/providers/Microsoft.Billing/billingAccounts/$conta/billingProfiles?api-version=2020-05-01" --query "value[0].name" -o tsv 2>/dev/null) || true
        az rest --method get --url "https://management.azure.com/providers/Microsoft.Billing/billingAccounts/$conta/billingProfiles/$perfil/providers/Microsoft.Consumption/credits/balanceSummary?api-version=2023-05-01" \
            --query "properties.{saldo:balanceSummary.currentBalance.value, estimado:balanceSummary.estimatedBalance.value, pendente:pendingEligibleCharges.value}" \
            -o tsv 2>/dev/null | awk '{printf "Crédito: US$ %s (estimado após gastos pendentes: US$ %s; pendente: US$ %s)\n", $1, $2, $3}' \
            || echo "Crédito: consulte no portal (Gerenciamento de Custos + Cobrança)."
        ;;
    *)
        echo "Uso: $0 ligar|pausar|estado" >&2
        exit 2
        ;;
esac
