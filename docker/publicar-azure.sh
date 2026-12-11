#!/bin/sh
# Publica a versão atual do PontoAtivo no Azure App Service (imagem Docker).
#
#   ./docker/publicar-azure.sh                          (Mac e Linux)
#   & "C:\Program Files\Git\bin\bash.exe" docker/publicar-azure.sh   (Windows, no PowerShell)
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

# Windows (Git Bash): o Git Bash reescreve caminhos como /out para C:/Program
# Files/Git/out antes de chegarem ao Docker; MSYS_NO_PATHCONV desliga isso. A pasta
# montada no Docker vai no formato do Windows (C:/Users/...), que pwd -W devolve.
PASTA="$PWD"
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        export MSYS_NO_PATHCONV=1
        PASTA="$(pwd -W)"
        PATH="$PATH:/c/Program Files/Microsoft SDKs/Azure/CLI2/wbin"
        ;;
esac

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
# O cache do Hugging Face guarda o modelo em blobs/ e aponta para eles com links
# simbólicos. Copiados para uma pasta do Windows, os links não podem ir para o
# build ("invalid file request"). Por isso a cópia segue os links (-L) e descarta
# os blobs, que viram cópias repetidas: a imagem fica igual nos dois sistemas.
docker run --rm -v pontoativo_indice:/i:ro -v pontoativo_cache:/c:ro \
    -v "$PASTA/docker/nuvem:/out" alpine:3.20 \
    sh -c "cp -a /i /out/vetorial && cp -rL /c/huggingface /out/huggingface \
        && rm -rf /out/huggingface/xet /out/huggingface/hub/blobs /out/huggingface/hub/models--*/blobs"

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
# Para alterar o app, a conta pode exigir login com dois fatores (erro AADSTS50076):
# rode o "az login --tenant ... --claims-challenge ..." que o erro mostra e repita.
az webapp config set -g "$GRUPO" -n "$APP" --linux-fx-version "DOCKER|$imagem" --output none

# Volta o plano para B1 (se estava pausado no F1), liga e espera o site responder.
sh ./docker/azure-app.sh ligar
echo "Para economizar crédito depois: ./docker/azure-app.sh pausar"
