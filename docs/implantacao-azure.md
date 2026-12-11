# Publicar o PontoAtivo na Azure (conta de estudante)

Guia para subir o servidor (`pontoativo_rag.web`) no **Azure App Service para Linux**,
usando o crédito do Azure for Students. O site, o mapa, as contas, os encontros e a
aba Dúvidas funcionam na nuvem. Com o DeepSeek, a leitura de cartazes também.

## 1. Escolha do plano

| Plano | Memória | Serve para o PontoAtivo? |
|---|---|---|
| F1 (gratuito) | 1 GB, 60 min de CPU por dia | Não: o PyTorch e o modelo de embeddings (E5) não cabem |
| B1 | 1,75 GB | Talvez: o E5 base ocupa perto de 1,1 GB; teste e acompanhe a memória |
| B2 | 3,5 GB | Sim, com folga |

O custo sai do crédito da conta de estudante. Confira o valor atual na
[calculadora de preços](https://azure.microsoft.com/pricing/calculator/) e **pare o
aplicativo** (botão *Parar*) quando não estiver usando, para economizar crédito.

Use **uma única instância** (sem *scale out*): o banco é SQLite e os limites de
pedidos por IP ficam na memória do processo.

## 2. Criar o App Service

No portal da Azure: *Criar um recurso* → *Aplicativo Web*.

- Publicar: **Código** · Pilha de runtime: **Python 3.11** · Sistema: **Linux**
- Região: **Brazil South** (mais perto dos usuários)
- Plano: B1 ou B2 (tabela acima)

Depois de criado, em *Configurações* → *Configuração*:

- **Comando de inicialização:** `bash scripts/azure-iniciar.sh`
- **Somente HTTPS:** ativado

## 3. Variáveis de ambiente (Configurações do aplicativo)

As chaves ficam **só aqui**, nunca no Git. Troque `SEU-APP` pelo nome do aplicativo.

| Nome | Valor | Para quê |
|---|---|---|
| `PONTOATIVO_PUBLIC_ORIGIN` | `https://SEU-APP.azurewebsites.net` | Aceita as ações do site e ativa o cookie `Secure` |
| `PONTOATIVO_PROXY_CONFIAVEL` | `1` | Lê o IP real da pessoa no `X-Forwarded-For` da Azure (limites e login) |
| `PONTOATIVO_ENCONTROS_DB` | `/home/data/encontros.sqlite3` | Banco fora do código; `/home` sobrevive a reinícios |
| `HF_HOME` | `/home/cache/huggingface` | Guarda o modelo de embeddings entre reinícios |
| `PONTOATIVO_LLM_PROVIDER` | `deepseek` | Modelo de todo o sistema ([modelos](modelos.md)) |
| `DEEPSEEK_API_KEY` | chave do DeepSeek | Mapa, documentos, Dúvidas e cartazes |
| `PONTOATIVO_ORS_API_KEY` | chave do openrouteservice | Rotas a pé e de cadeira de rodas (opcional) |
| `PONTOATIVO_ADMIN_PASSWORD` | senha de 8 a 64 caracteres | Conta admin (opcional) |
| `PIP_EXTRA_INDEX_URL` | `https://download.pytorch.org/whl/cpu` | Instala o PyTorch só para CPU (bem menor) |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | A Azure instala o `requirements.txt` na publicação |
| `WEBSITES_CONTAINER_START_TIME_LIMIT` | `1800` | A primeira subida gera o índice do RAG e demora |

Não defina `PONTOATIVO_HOST` nem `PORT`: o script de inicialização já ouve em
`0.0.0.0` na porta que a Azure informa.

## 4. Publicar o código

O jeito mais simples é ligar o App Service ao GitHub em *Centro de Implantação* →
*GitHub* → repositório `victoriafe-sa/PontoAtivo`, branch `main`. Cada push na `main`
publica de novo. Quem conecta precisa ter acesso de administrador ao repositório.

Na primeira inicialização, o script `scripts/azure-iniciar.sh`:

1. gera o índice do RAG (`python -m pontoativo_rag.ingestao`), que não vai para o Git;
2. inicia o servidor em `0.0.0.0:$PORT`.

Acompanhe em *Monitoramento* → *Fluxo de log*. O site estará em
`https://SEU-APP.azurewebsites.net`.

## 5. Conferir depois de publicar

- O mapa abre e o console do navegador não mostra erros de *Content-Security-Policy*.
- Em *Ferramentas de desenvolvedor* → *Rede*, `locais.js` chega com `content-encoding: gzip`
  (cerca de 0,2 MB em vez de 6,3 MB).
- Criar conta, entrar, trocar senha e excluir conta funcionam.
- A resposta de `/api/me` traz `strict-transport-security` (só aparece com a origem HTTPS).

## Alternativa: imagem Docker

É o caminho em uso desde 08/12/2026. A imagem já leva o índice do RAG e o modelo
E5, então o app sobe em segundos, sem instalar dependências nem gerar o índice na
Azure. Os scripts ficam em [`docker/`](../docker/).

### Recursos criados (Brazil South)

| Recurso | Nome | Custo (crédito do Azure for Students) |
|---|---|---|
| Grupo de recursos | `pontoativo-rg` | — |
| Registro de imagens (ACR Basic) | `pontoativo` | ~US$ 0,17 por dia, sempre |
| Plano do App Service | `pontoativo-plano` | B1: ~US$ 0,02 por hora; F1: gratuito |
| Aplicativo Web (contêiner) | `pontoativo` → https://pontoativo.azurewebsites.net | incluído no plano |

O Azure for Students não tem cartão: quando o crédito acaba, os serviços param e
nada é cobrado. O saldo aparece em
https://www.microsoftazuresponsorships.com/balance.

### Azure CLI

O login por código (`az login --use-device-code`) é recusado pelos padrões de
segurança da conta (erro `AADSTS530035`). Use o login pelo navegador. Sem
permissão para o Homebrew, instale o CLI só para o seu usuário:

```bash
python3 -m venv ~/.azure-cli-venv
~/.azure-cli-venv/bin/pip install azure-cli
~/.azure-cli-venv/bin/az login --tenant <ID-DO-DIRETORIO>
```

O ID do diretório aparece no portal em *Microsoft Entra ID* → *Visão geral* ("ID do locatário") ou na mensagem de erro do login por código.
Os scripts usam o `az` do sistema ou, se não houver, o de `~/.azure-cli-venv`.

**No Windows:** instale com `winget install -e --id Microsoft.AzureCLI` e faça o login pelo
navegador com `az login`. Os scripts rodam no Git Bash, que vem com o Git for Windows, e
acham o Azure CLI na pasta padrão de instalação. No PowerShell:

```powershell
& "C:\Program Files\Git\bin\bash.exe" docker/publicar-azure.sh
& "C:\Program Files\Git\bin\bash.exe" docker/azure-app.sh pausar
```

Para alterar o app, a conta pode pedir login com dois fatores (erro `AADSTS50076`). Rode
o `az login --tenant ... --claims-challenge ...` que a mensagem de erro mostra, confirme
no navegador e publique de novo.

### Uso do dia a dia

| Comando | O que faz |
|---|---|
| `./docker/azure-app.sh ligar` | Plano B1 e app ligado; espera o site responder |
| `./docker/azure-app.sh pausar` | App parado e plano F1 (gratuito) |
| `./docker/azure-app.sh estado` | Mostra o estado do app e do plano |
| `./docker/publicar-azure.sh` | Compila a versão atual da pasta, envia e liga o app |
| `./docker/azure-chaves.sh` | Envia as chaves preenchidas no `.env` local, sem mostrá-las |
| `./docker/backup-azure.sh` | Baixa o banco de contas para `backups/` (app ligado) |

**Parar o app não economiza crédito:** o plano B1 cobra enquanto existir. Use
`pausar`, que também rebaixa o plano para o F1. O F1 não comporta o app (1 GB de
memória; o app usa ~1,2 GB), por isso `ligar` volta para o B1.

### Configurações do app

Já definidas na Azure: `WEBSITES_PORT=8766`,
`WEBSITES_ENABLE_APP_SERVICE_STORAGE=true` (mantém `/home`),
`WEBSITES_CONTAINER_START_TIME_LIMIT=600`,
`PONTOATIVO_ENCONTROS_DB=/home/data/encontros.sqlite3`,
`PONTOATIVO_PUBLIC_ORIGIN=https://pontoativo.azurewebsites.net`,
`PONTOATIVO_PROXY_CONFIAVEL=1`, `PONTOATIVO_LLM_PROVIDER=deepseek` (com a
`DEEPSEEK_API_KEY` já enviada),
`PONTOATIVO_BACKUP_DIR=/home/data/backups` e `PONTOATIVO_BACKUP_MANTER=7` (backup
diário do banco, sete cópias). As chaves da tabela da seção 3 entram com
`./docker/azure-chaves.sh`.

A **verificação de saúde** do App Service consulta `/api/servicos`; depois de 5
falhas seguidas (`WEBSITE_HEALTHCHECK_MAXPINGFAILURES=5`) a Azure reinicia o app.

Comportamentos do servidor que importam na nuvem:

- **Aquecimento:** ao subir, o servidor carrega o modelo de embeddings em segundo
  plano (`PONTOATIVO_AQUECER=0` desliga). A primeira pergunta não espera mais o
  carregamento, e os fluxos da aba Dúvidas e da barra do mapa usam uma única cópia
  do modelo (~1,1 GB), o que cabe no B1.
- **Modelo reserva do Gemini:** se o `gemini-3.5-flash-lite` responder 503 duas
  vezes ou 429, o servidor tenta uma vez o `gemini-3.1-flash-lite`
  (`PONTOATIVO_GEMINI_FALLBACK_MODEL`; vazio desliga).
- **Leitura de cartazes:** o site só mostra o botão de imagem quando o servidor
  alcança o Ollama com o modelo de visão. Com o DeepSeek, basta a chave.

### Publicar uma versão nova

Depois de um `git pull`, rode `./docker/publicar-azure.sh`. Se as fontes em
`dados/rag/` mudaram, ele refaz a ingestão no computador antes de compilar. A
compilação para `linux/amd64` num Mac com Apple Silicon usa emulação e leva
alguns minutos; num PC Windows com Docker Desktop ela é direta. O script funciona
nos dois: no Windows ele ajusta os caminhos das pastas para o Docker e copia o
modelo E5 sem os links simbólicos do cache do Hugging Face. A imagem tem ~4,5 GB, e cada versão enviada ocupa espaço no
registro (US$ 0,10 por GB ao mês); apague versões antigas pelo portal se
acumularem.

O tamanho da imagem (~4,5 GB) vem do PyTorch para CPU (~1 GB), das bibliotecas
(~0,9 GB) e do modelo E5 (~1,1 GB). Reduzir de verdade exigiria comprimir ou trocar
o modelo de embeddings, o que muda os vetores, obriga a refazer o índice e a
avaliação de qualidade.

## Segurança que já vem no servidor

- **Compressão gzip** dos arquivos do site: o primeiro acesso cai de ~9,5 MB para ~0,9 MB.
- **Cabeçalhos:** `Content-Security-Policy`, `X-Frame-Options: DENY`, `Referrer-Policy`,
  `Permissions-Policy` e, com HTTPS, `Strict-Transport-Security`.
- **Limites por IP** (código em `src/pontoativo_rag/limites.py`), com resposta 429 e `Retry-After`:

  | Rota | Limite por IP | Observação |
  |---|---|---|
  | Perguntas (mapa e Dúvidas) | 40 por minuto | |
  | Leitura de cartaz | 20 a cada 10 min | |
  | Rotas (openrouteservice) | 60 a cada 10 min | e 1.800 por dia no servidor todo (cota gratuita: 2.000) |
  | Clima | 120 por minuto | já tem cache |
  | Criação de conta | 20 por hora | |

  Os números são folgados porque uma sala de aula inteira no mesmo Wi-Fi aparece com um
  único IP. Ajuste em `limites_padrao()` se precisar.
- **Contas:** senha de 8 a 64 caracteres; trocar a senha encerra as outras sessões;
  a pessoa pode excluir a própria conta e tudo o que é dela (LGPD, art. 18).

## Limitações

- **Leitura de cartazes:** com o DeepSeek, funciona na nuvem. Nos demais provedores usa
  um modelo de visão no Ollama, que não roda no App Service: na nuvem o botão de imagem fica escondido. Para mostrar essa função na
  apresentação, rode o servidor no computador com Ollama.
- **Backup:** o SQLite fica em `/home/data`, com cópias diárias em
  `/home/data/backups`. Essas cópias ficam no mesmo App Service: para ter uma cópia
  fora dele, rode `./docker/backup-azure.sh` de vez em quando.
- **Aba Dúvidas com o Gemini:** na avaliação de 08/12/2026 (18 perguntas, fluxo de
  agentes), 7 das 13 perguntas respondíveis receberam resposta, todas citando a
  fonte certa e sem afirmações sem apoio; as outras 6 foram recusadas pela
  validação e mostraram só os trechos. As 5 perguntas sem resposta nas fontes
  tiveram abstenção correta. O portão de qualidade não passou (recusas, recall de
  0,897 contra o mínimo de 0,90 e a métrica de cobertura de citações, que fica em
  0 no fluxo de agentes).
- **Notificações de clima (Web Push):** opcionais; exigem o extra `push` e uma chave
  VAPID fora de `site/` (veja `docs/rag/como-rodar.md`).

## Alternativa experimental: Azure DeepSeek

Para usar um deployment Azure para o mapa e a aba Dúvidas, configure
`PONTOATIVO_LLM_PROVIDER=azure_deepseek`, `PONTOATIVO_LLM_API_URL` com a
URL HTTPS do recurso terminada em `/openai/v1/`, `PONTOATIVO_LLM_API_MODEL`
com o nome exato do deployment e `PONTOATIVO_LLM_API_KEY` com a chave.
O adaptador usa Chat Completions e JSON sem esquema obrigatório; a validação
dos agentes continua necessária. Nesse perfil a leitura de cartazes usa o
modelo de visão local, como nos outros provedores que não são DeepSeek direto.
A integração exige verificação real de compatibilidade e qualidade antes do deploy.
O teste opcional `PONTOATIVO_TESTAR_DEEPSEEK=1 python -m pytest
tests/pontoativo_rag/test_deepseek_integration.py` faz chamadas pagas.
