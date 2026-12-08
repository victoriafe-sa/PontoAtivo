# Publicar o PontoAtivo na Azure (conta de estudante)

Guia para subir o servidor (`pontoativo_rag.web`) no **Azure App Service para Linux**,
usando o crédito do Azure for Students. O site, o mapa, as contas, os encontros e a
aba Dúvidas funcionam na nuvem. A leitura de cartazes continua só no computador com
Ollama (veja [Limitações](#limitações)).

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
| `PONTOATIVO_LLM_PROVIDER` | `groq` | Sem Ollama na nuvem: barra do mapa e documentos usam a API |
| `PONTOATIVO_LLM_API_KEY` | chave do Groq (plano gratuito) | |
| `GEMINI_API_KEY` | chave do Gemini | Aba Dúvidas |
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

- **Leitura de cartazes:** usa um modelo de visão no Ollama, que não roda no App Service.
  Na nuvem, o envio de cartaz termina com uma mensagem de erro. Para mostrar essa
  função na apresentação, rode o servidor no computador com Ollama.
- **Backup:** o SQLite fica em `/home/data`. Baixe uma cópia de vez em quando pelo
  *Kudu* (`https://SEU-APP.scm.azurewebsites.net` → *Debug console*).
- **Notificações de clima (Web Push):** opcionais; exigem o extra `push` e uma chave
  VAPID fora de `site/` (veja `docs/rag/como-rodar.md`).

## Avaliação experimental do DeepSeek

A branch `codex/testes-deepseek-azure` oferece um perfil `azure_deepseek`
para Chat Completions pela API v1 do Azure. Isso prepara a integração; não
certifica a qualidade ou disponibilidade de uma versão específica do modelo.

No portal Foundry, abra o deployment em **Models + endpoints** e consulte
**Consume / View code**. Copie a URL do recurso, o nome exato do deployment e a
chave para o `.env` local (ou para as configurações do App Service). Não versione
chaves. Se não houver deployment, confirme primeiro disponibilidade, região,
permissões e cota da assinatura. O perfil implementado usa autenticação por
chave; recursos que exigem Entra ID precisam de outro fluxo de autenticação.

```dotenv
PONTOATIVO_LLM_PROVIDER=azure_deepseek
PONTOATIVO_LLM_API_URL=https://SEU-RECURSO.openai.azure.com/openai/v1/
PONTOATIVO_LLM_API_MODEL=NOME-EXATO-DO-DEPLOYMENT
PONTOATIVO_LLM_API_KEY=CHAVE-DO-RECURSO
PONTOATIVO_DUVIDAS_PROVIDER=principal
```

O endpoint deve terminar em `/openai/v1`, sem `api-version`. O nome do deployment
não é necessariamente o nome comercial do modelo. Consulte os
[endpoints oficiais do Azure](https://learn.microsoft.com/en-us/azure/ai-studio/ai-services/concepts/endpoints).
O adaptador envia `max_tokens` e usa `json_object`, incluindo o esquema no prompt;
não envia `store` nem `reasoning_effort`. JSON válido não garante aderência ao
esquema: as validações de domínio dos agentes continuam necessárias.

Para testar, no ambiente virtual do projeto:

```bash
python -m pytest -m 'not integration'
python -m ruff check src tests
python -m mypy
# Requer endpoint e chave; faz chamadas reais com possível cobrança:
PONTOATIVO_TESTAR_DEEPSEEK=1 python -m pytest tests/pontoativo_rag/test_deepseek_integration.py -q
# Requer também índice vetorial e embeddings disponíveis:
python -m pontoativo_rag.avaliacao --fluxo agentes --verificar-qualidade --rotulo deepseek-azure
```

Execute a mesma avaliação com o provedor anterior e compare os relatórios em
`experimentos/avaliacao-rag`: qualidade das citações, abstenção, respostas em
português, falhas de estrutura e latência. Teste ainda no site a busca do mapa e
a aba Dúvidas; faça carga concorrente dentro da cota contratada. O smoke test real
verifica texto e extração JSON, não substitui a avaliação RAG nem o teste de carga.

Cartazes continuam dependendo de Ollama com visão; embeddings continuam no E5.
Para reverter o experimento, restaure o provedor anterior e defina
`PONTOATIVO_DUVIDAS_PROVIDER=gemini`. Nenhuma mudança de deploy é automática.

### Entrega para quem finalizar o deploy — 08/12/2026

Branch de trabalho: `codex/testes-deepseek-azure`. As alterações devem ser
commitadas e enviadas antes de outra pessoa obtê-las pelo Git. Os arquivos
`PLANO.md` e `PLANO-APRESENTACAO.md` já tinham alterações anteriores, fora deste
experimento; revise-os separadamente ao preparar o commit.

**Validação local realizada, sem Azure:**

- Regressão após a adaptação: 576 testes passaram e 6 testes de integração foram
  desmarcados; 10 subtestes passaram.
- Rechecagem básica: 136 testes de configuração, cliente HTTP, agentes e controle
  de execução passaram; 8 subtestes passaram.
- Curadoria: 67 testes passaram na rechecagem local.
- Ruff e mypy passaram (mypy cobre os três arquivos configurados no projeto).
- O cliente Azure foi exercitado com respostas HTTP simuladas: endpoint v1,
  autenticação, payload, listas JSON e rejeição de respostas inválidas.
- A seleção do provedor de Dúvidas foi testada com pipeline simulado.
- Não houve inferência real com DeepSeek. Esses resultados não medem qualidade,
  custo ou latência do modelo. Testes JavaScript continuam pendentes nesta máquina
  por ausência de Node.js.

**Checklist para o responsável pelo Azure:**

- [ ] Confirmar versão disponível, nome do deployment, região, cota e autenticação
  por chave; configurar as cinco variáveis do exemplo acima em ambiente de teste.
- [ ] Executar o smoke real com `PONTOATIVO_TESTAR_DEEPSEEK=1` (comando acima).
  Um teste ignorado não conta como aprovação; erros 401/403, 404, 429 ou de
  parâmetros precisam ser resolvidos antes de continuar.
- [ ] Gerar/verificar o índice RAG e executar a avaliação com `--fluxo agentes
  --verificar-qualidade --rotulo deepseek-azure`. Comparar com uma execução do
  provedor anterior sobre as mesmas perguntas, fontes e índice.
- [ ] Conferir manualmente português, citações, respostas sem informação suficiente
  e extrações JSON. Registrar modelo/deployment, resultado, duração e consumo
  informado pelo provedor, sem registrar chaves ou dados pessoais.
- [ ] No site de teste, conferir mapa, Dúvidas, criação/login de conta e encontros;
  testar pedidos simultâneos e tratamento de indisponibilidade/cota.
- [ ] Executar `node --test tests/javascript/*.mjs` e os checks JavaScript do CI
  em uma máquina com Node.js.
- [ ] Definir a solução de visão antes de oferecer cartazes na nuvem: este perfil
  não substitui o Ollama com visão nem o modelo E5 de embeddings.
- [ ] Aprovar a migração somente após os testes reais; em caso de regressão,
  restaurar o provedor anterior e `PONTOATIVO_DUVIDAS_PROVIDER=gemini`.
