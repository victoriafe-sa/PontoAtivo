#!/bin/sh
# Publica a versão atual do PontoAtivo no Azure App Service (imagem Docker).
#
#   ./docker/publicar-azure.sh
#
# Passos: atualiza o índice do RAG no computador (só se as fontes mudaram),
# copia índice e modelo E5 para a imagem, compila para linux/amd64, envia ao
# Azure Container Registry e troca a imagem do App Service.
#
# Precisa do Azure CLI com login feito (veja docs/implantacao-azure.md):
#   az login --tenant <ID-DO-DIRETORIO>
set -e
cd "$(dirname "$0")/.."

GRUPO="${AZURE_GRUPO:-pontoativo-rg}"
REGISTRO="${AZURE_REGISTRO:-pontoativo}"
APP="${AZURE_APP:-pontoativo}"
AZ_IMAGEM=mcr.microsoft.com/azure-cli:2.67.0

# Prefere o Azure CLI do computador (login pelo navegador: az login --tenant <id>).
# O login por código no Docker pode ser bloqueado pelos padrões de segurança da conta.
if command -v az >/dev/null 2>&1; then :
elif [ -x "$HOME/.azure-cli-venv/bin/az" ]; then az() { "$HOME/.azure-cli-venv/bin/az" "$@"; }
else az() { docker run --rm -v "$HOME/.azure:/root/.azure" "$AZ_IMAGEM" az "$@"; }
fi

echo "1/4 Conferindo o índice do RAG..."
docker compose build app
# O entrypoint refaz a ingestão só se as fontes em dados/rag/ mudaram.
docker compose run --rm --no-deps app true

echo "2/4 Copiando índice e modelo para a imagem..."
rm -rf docker/nuvem && mkdir -p docker/nuvem
docker run --rm -v pontoativo_indice:/i:ro -v pontoativo_cache:/c:ro \
    -v "$PWD/docker/nuvem:/out" alpine:3.20 \
    sh -c "cp -a /i /out/vetorial && cp -a /c/huggingface /out/huggingface && rm -rf /out/huggingface/xet"

servidor="$REGISTRO.azurecr.io"
versao="$(git rev-parse --short HEAD 2>/dev/null || echo local)-$(date +%Y%m%d%H%M)"
imagem="$servidor/pontoativo:$versao"

echo "3/4 Compilando e enviando $imagem ..."
senha=$(az acr credential show -n "$REGISTRO" --query "passwords[0].value" -o tsv)
echo "$senha" | docker login "$servidor" -u "$REGISTRO" --password-stdin
docker buildx build --platform linux/amd64 --target nuvem -t "$imagem" --push .

echo "4/4 Trocando a imagem do App Service..."
# linux-fx-version recebe o nome completo; o "container set" repetiria o registro.
# As credenciais do registro já estão nas configurações do app.
az webapp config set -g "$GRUPO" -n "$APP" --linux-fx-version "DOCKER|$imagem" --output none

# Volta o plano para B1 (se estava pausado no F1), liga e espera o site responder.
./docker/azure-app.sh ligar
echo "Para economizar crédito depois: ./docker/azure-app.sh pausar"
