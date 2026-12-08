# PontoAtivo

Mapa esportivo e inclusivo do Distrito Federal com um assistente que responde
perguntas a partir de fontes oficiais (RAG). Projeto do **Challenge 2 (CBL),
Big Idea "Qualidade de Vida"**.

- **Mapa:** 3.898 locais (PECs, quadras, campos, parques, 798 parquinhos, Centros Olímpicos e
  espaços comunitários), com filtros e informações de acessibilidade.
- **Assistente:** busca em 28 documentos oficiais com embeddings
  multilingual-E5 no Chroma e usa um fluxo de interpretação, pesquisa, análise
  e validação para responder com fontes. Funciona com DeepSeek, Gemini, Groq,
  OpenAI ou Gemma 4 no próprio computador ([modelos](docs/modelos.md)).
  Perguntas ambíguas podem receber pedido de esclarecimento antes da busca;
  evidência insuficiente resulta em abstenção.
- **Encontros:** contas, preferências e agenda para marcar atividades e
  encontrar parceiros.

Toda a documentação está em [docs/](docs/README.md).

As informações das fontes não confirmam vagas, horários ou acessibilidade em
tempo real.

## Onde está cada coisa

| Pasta | O que tem |
|---|---|
| [`src/pontoativo_rag/`](src/pontoativo_rag/) | **Sistema principal:** RAG, servidor web, chat, contas e encontros |
| [`site/`](site/) | Mapa em `app.js`, interface do assistente em `chat.js`, HTML, estilos e base `data/locais.js` |
| [`curadoria/`](curadoria/) | Ferramentas e dados que montam e validam a base de locais do mapa |
| [`dados/rag/`](dados/rag/) | Fontes do assistente, [catálogo](dados/rag/catalogo.csv) e perguntas de avaliação |
| [`dados/mapa/seduh/`](dados/mapa/seduh/) | Cadastro geográfico da SEDUH usado no mapa |
| [`tests/`](tests/) | Testes automáticos do sistema principal e dos scripts de experimentos |
| [`docs/agentes/`](docs/agentes/) | Documentação de cada agente (interpretação, pesquisa, análise e validação) e dos contratos entre eles |
| [`docs/rag/`](docs/rag/) | Documentação do assistente: [como rodar](docs/rag/como-rodar.md), pipeline, chunking, embeddings e fontes |
| [`docs/entregas/`](docs/entregas/) | Entregas das semanas 1 e 2, [sistema multiagentes — 20/11](docs/entregas/semana-04/README.md) (arquitetura, auditoria e demonstração) e [multimodalidade — semana 6](docs/entregas/semana-06/README.md) (cartaz com imagem, PDF e Markdown) |
| [`docs/index.html`](docs/index.html) | Site de resultados dos experimentos (GitHub Pages) |
| [`experimentos/`](experimentos/) | Experimentos com e sem RAG, piloto e [avaliação do assistente](experimentos/avaliacao-rag/) |
| [`scripts/`](scripts/) | Rodar os experimentos e gerar o site de resultados |
| [`prototipo/`](prototipo/) | Primeira versão do RAG (semanas 1 e 2), usada nos experimentos |

## Instalação

O projeto aceita **Python 3.11 a 3.13**. A versão indicada em
[.python-version](.python-version) e usada pela CI é **3.11**.

| Arquivo | Função |
|---|---|
| [`.python-version`](.python-version) | Versão do interpretador usada como referência no desenvolvimento |
| [`pyproject.toml`](pyproject.toml) | Metadados, dependências permitidas, comandos e configurações das ferramentas |
| [`uv.lock`](uv.lock) | Versões resolvidas das dependências para instalação reproduzível com uv |
| [`requirements.txt`](requirements.txt) | Entrada alternativa para pip, que instala o projeto com o extra `dev` |

Mantenha os quatro arquivos. O `uv.lock` complementa o `pyproject.toml`;
a instalação com pip não lê o lock.

### Instalação com uv

Com `uv` já instalado, execute na raiz do repositório:

```bash
uv sync --frozen --extra dev --python 3.11
```

O comando prepara `.venv` usando a resolução de `uv.lock`. Python 3.13 também
é aceito: nesse caso, substitua `--python 3.11` por `--python 3.13`.
Os comandos de execução abaixo usam diretamente o Python de `.venv`.

### Alternativa com pip — macOS

Na raiz do repositório:

```bash
python3.11 --version
python3.11 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

O pacote aceita Python 3.11 a 3.13. A integração contínua usa a versão 3.11 indicada em `.python-version`.

No macOS, o executável fica em `.venv/bin/python`. O caminho `.venv/Scripts/python.exe` pertence ao Windows. Use `-m pip`, e não `-m pip3`: esse é o nome do módulo, independentemente do sistema operacional.

O `requirements.txt` já inclui `torch`, portanto não é necessário instalá-lo separadamente. No Mac, use o índice padrão do pip, conforme a [documentação do PyTorch](https://pytorch.org/get-started/locally/); o índice `https://download.pytorch.org/whl/cpu` do exemplo Windows não é necessário.

Não é necessário ativar o ambiente virtual: todos os comandos de execução abaixo chamam diretamente o Python de `.venv`. Execute cada etapa somente se a anterior terminar sem erros. Se aparecer `No matching distribution found`, confira qual dependência falhou e sua compatibilidade com a versão do Python e a arquitetura do Mac antes de recriar o ambiente.

### Alternativa com pip — Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.venv/Scripts/python.exe -m pip install --upgrade pip
.venv/Scripts/python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Os exemplos seguintes são para **macOS**. No Windows, substitua `.venv/bin/python` por `.venv/Scripts/python.exe`.

Para usar as respostas textuais da aba Dúvidas, configure `GEMINI_API_KEY` no `.env` do servidor. O padrão permite três chamadas simultâneas por processo (`PONTOATIVO_DUVIDAS_SIMULTANEAS`); veja [configuração e limites](docs/integracoes-novas-funcionalidades.md). A instalação das bibliotecas e o primeiro uso do E5 exigem internet. O modelo ocupa aproximadamente **1,1 GB**, é baixado automaticamente e reutilizado do cache nas próximas execuções.

## Abrir o mapa com o assistente

Na primeira configuração, copie `.env.example` para `.env`. Se já tiver um
`.env`, preserve suas configurações e acrescente apenas as opções necessárias.

**Com o DeepSeek**, não é preciso ter o Ollama: ponha a chave no `.env`, como em
[modelos de IA](docs/modelos.md), e pule o `ollama pull` abaixo.

**No modo padrão**, com o [Ollama](https://ollama.com) aberto, baixe `gemma4:12b`, o modelo
selecionado para texto e visão no `.env.example`. A aba Dúvidas usa
`gemini-3.5-flash-lite` com `GEMINI_API_KEY` para a consulta documental.

```bash
ollama pull gemma4:12b
.venv/bin/python -m pontoativo_rag.ingestao
.venv/bin/python -m pontoativo_rag.web
```

Depois abra [http://127.0.0.1:8766/](http://127.0.0.1:8766/) no navegador. A interface usa módulos JavaScript e deve ser aberta pelo servidor HTTP, não diretamente como arquivo. A primeira ingestão baixa o modelo E5 e
monta o índice em `dados/rag/vetorial/`. Detalhes, avaliação e opções em
[docs/rag/como-rodar.md](docs/rag/como-rodar.md).

Os fluxos documental e de cartaz gravam um JSON por execução em
`dados/registros-agentes/`. O campo `execucao_id` da resposta indica o nome
do arquivo. Ele reúne as etapas, os modelos usados, as fontes, o resultado e
os tempos. As perguntas, as imagens e o texto das respostas ficam fora do registro.

O site usa HTML, CSS e JavaScript com MapLibre. O backend Python serve o
mapa, o chat e as APIs e usa SQLite para contas e encontros. Na consulta
documental, Interpretação prepara a busca, Pesquisa recupera trechos no
Chroma com multilingual-E5, Análise elabora a resposta com citações e
Validação revisa as evidências antes de Comunicação formatar a saída. No
cartaz, o modelo de visão (DeepSeek ou Ollama) transcreve e confere a imagem e os agentes analisam e
validam a resposta usando a transcrição como fonte `I1`. Para hospedar o
backend, siga o [guia da Azure](docs/implantacao-azure.md).

## Executar com Docker

Com o Docker instalado. No modo padrão, também o Ollama, com o modelo do `.env` baixado:

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f app
```

Abra [http://127.0.0.1:8766/](http://127.0.0.1:8766/). Na primeira subida o
container baixa o E5 e monta o índice (cerca de 4 minutos). Depois de um
`git pull` com fontes novas em `dados/rag/`, rode `docker compose up -d --build`:
o container refaz a ingestão sozinho. Índice, banco de contas e cache do modelo
ficam em volumes do Docker e sobrevivem a `docker compose down`.

O container usa o Ollama do próprio computador (`DOCKER_OLLAMA_URL`): dentro do
Docker o Ollama não usaria a GPU do Mac. Na Azure não há Ollama; lá o assistente
usa o Gemini ou o DeepSeek. O acesso de admin local não funciona pelo Docker.

### Publicar na Azure (imagem Docker)

O site público roda no **Azure App Service** (Azure for Students, Brazil South,
plano B1) a partir da imagem Docker. A imagem já leva o índice do RAG e o modelo
E5, então sobe em segundos. Para publicar a versão atual da pasta:

```bash
./docker/publicar-azure.sh      # publica e liga
./docker/azure-app.sh pausar    # para e volta ao plano gratuito (economiza crédito)
./docker/azure-app.sh ligar     # liga de novo, sem publicar
```

Recursos, custos, configurações e chaves estão em
[implantação na Azure](docs/implantacao-azure.md#alternativa-imagem-docker).

## Serviços externos do mapa

O servidor consulta três serviços públicos, com cache, e o site fala só com o
servidor. A chave do openrouteservice fica no servidor, e os pontos consultados
precisam estar no DF.

| Serviço | Para quê | Chave |
|---|---|---|
| [Open-Meteo](https://open-meteo.com/) | Previsão do tempo, índice UV e qualidade do ar na hora de cada encontro (até 15 dias antes) | Não precisa |
| [BrasilAPI](https://brasilapi.com.br/) | Aviso de feriado nacional nos encontros; o feriado distrital de 30/11 é somado pelo PontoAtivo | Não precisa |
| [openrouteservice](https://openrouteservice.org/) | Rota a pé e para cadeira de rodas a partir da localização da pessoa, nos balões do mapa | Gratuita, em `PONTOATIVO_ORS_API_KEY` |

A localização da pessoa só é usada para a rota, depois que ela permite, e vai
para o servidor no corpo da requisição, não na URL.

A [verificação da issue #25](docs/verificacoes/issue-25-servicos-externos.md)
registra a conclusão em 01/12/2026: 5 testes com APIs reais (incluindo as duas
rotas ORS), 151 testes de regressão e conferência visual de rotas, mensagens
de falha e recuperação de clima/feriados. As limitações estão documentadas.
Os testes reais ficam em `tests/pontoativo_rag/test_servicos_externos_integration.py`
e usam o marcador `integration`; as rotas exigem `PONTOATIVO_ORS_API_KEY`.

## Testes

```bash
.venv/bin/python -X utf8 -m pytest -q -m "not integration"
.venv/bin/python -m ruff check src tests
.venv/bin/python -m mypy
```

Com Node.js 20, confira também o assistente, o mapa e a agenda:

```bash
node --test tests/javascript/*.mjs
```

Para a suíte da curadoria, a partir da raiz:

```bash
cd curadoria
../.venv/bin/python -B -m unittest discover -s ferramentas/tests
```

A suíte padrão inclui os [testes dos agentes](tests/pontoativo_rag/agentes/),
os [testes automatizados do protótipo](tests/prototipo/) e os
[testes dos registros de experimentos](tests/experimentos/). A CI também
executa a suíte da curadoria, Ruff, mypy e verificações de JavaScript. A checagem
de tipos é gradual e cobre os módulos indicados no `pyproject.toml`. A CI ainda
instala dependências com pip e PyTorch CPU; não usa `uv.lock`.

O [portão de qualidade](experimentos/avaliacao-rag/) usa o gerador anterior
como referência histórica. Os testes do coordenador usam um modelo simulado.
A comparação entre os dois fluxos precisa de uma avaliação com Ollama e o índice local.

## Site de resultados (GitHub Pages)

A página do projeto fica em [docs/index.html](docs/index.html) e lê os dados de `docs/dados.json`. Depois de alterar fontes, chunks, perguntas, respostas ou análises dos experimentos, regenere os dados (só biblioteca padrão):

```bash
python3 scripts/gerar_site.py
```

Para ver localmente: `python3 -m http.server -d docs` e acesse http://localhost:8000. Para publicar, ative em **Settings → Pages → Deploy from a branch → `main` / `/docs`**.


## Refatoração e limites de execução

O chat, os adaptadores de LLM e o controle de execução estão separados em
`chat.py`, `clientes_llm.py` e `execucao.py`. As chamadas têm limite de
concorrência por endpoint, espera limitada e orçamento compartilhado entre etapas.
Esses limites são por processo e não garantem cancelamento da inferência no provedor.

Configure no `.env`:

- `PONTOATIVO_LLM_SIMULTANEAS` e `PONTOATIVO_LLM_FILA`: concorrência e espera.
- `PONTOATIVO_LLM_MAX_CHAMADAS` e `PONTOATIVO_LLM_MAX_CARACTERES`: limites de
  chamadas e tamanho da entrada; caracteres não equivalem a tokens.
- `PONTOATIVO_LLM_MODELO_VALIDACAO`: modelo revisor opcional no mesmo provedor.
- `PONTOATIVO_BUSCA_LEXICAL=1`: ativa a busca BM25 independente como opção
  experimental. O padrão continua desativado.

Com o servidor iniciado, a avaliação abaixo mede a concorrência pela API e
pode consumir a cota do provedor configurado:

```bash
.venv/bin/python scripts/avaliar_concorrencia.py --usuarios 3 --rodadas 3
```

Detalhes, limitações e critérios de avaliação estão em
[refatoração do código](docs/refatoracao-codigo.md). Testes automatizados não
substituem medições de qualidade e latência com modelos reais.

## Como contribuir

1. Novas fontes do assistente entram em `dados/rag/fontes/` e no
   [catálogo](dados/rag/catalogo.csv), com origem, URL e data de coleta.
2. Depois de mudar fontes, chunking ou modelo, rode a ingestão de novo e o
   portão de qualidade antes de abrir o Pull Request.
3. Abra um Pull Request para revisão pela equipe.

Não versione nomes, contatos, áudios ou termos assinados de participantes de
pesquisa. Mantenha esses materiais fora do repositório.

## Equipe

- Victoria Ferreira
- Pedro Alvim
- Cibelly Lourenço
- Marcos Bittar
- Rebeca Vitória

## Leitura de cartazes (texto + imagem)

O fluxo experimental recebe uma imagem e uma pergunta, extrai as informações
visíveis, relê a imagem e usa os agentes de Análise e Validação para responder
com evidências. Divergências em campos críticos ou números impedem a resposta
factual. A releitura custa uma chamada visual adicional; a concordância entre
duas leituras do mesmo modelo não garante que a transcrição esteja correta.
Veja [execução, contratos e limitações](docs/entregas/semana-06/multimodalidade-imagem-texto/README.md).
No site, anexe o cartaz na aba **Dúvidas** (botão de imagem, arrastar ou colar),
escreva a pergunta e acompanhe as etapas: envio, leitura do cartaz e resposta conferida.
Com o DeepSeek, ele também lê a imagem; nos demais, o modelo de visão vem de
`PONTOATIVO_OLLAMA_MODEL_IMAGEM` (vazio usa `PONTOATIVO_OLLAMA_MODEL`).

## Novas funcionalidades

Para publicar na nuvem, siga o [guia de implantação na Azure](docs/implantacao-azure.md) (conta de estudante, App Service).

Para acompanhar o uso e o tempo das respostas, veja o [painel do Grafana](docs/monitoramento.md).

Veja [integrações, opções gratuitas de IA e pendências de dados](docs/integracoes-novas-funcionalidades.md) para a camada de indicadores por RA, piscinas, alertas de clima, importação de paradas, túnel HTTPS e rastreabilidade dos modelos.

## Formulário de contribuição

A seção **Ajude a verificar** envia os dados para `/api/contribuicoes` no próprio
servidor. O servidor entrega a mensagem por SMTP com TLS ao Gmail
`pontoativo.org@gmail.com`. O visitante permanece na página e seus campos só
são limpos após a aceitação da mensagem pelo SMTP. Não depende do FormSubmit.

Na conta `pontoativo.org@gmail.com`, ative a verificação em duas etapas e gere
uma senha de app para o PontoAtivo. Configure somente no `.env` local:

```dotenv
PONTOATIVO_GMAIL_APP_PASSWORD=
```

Preencha com a senha de app (não a senha normal da conta) e reinicie o servidor.
Nunca versione ou compartilhe a credencial. O `.env` é ignorado pelo Git e não
é servido pelo site. A API valida os campos, restringe o destinatário à equipe,
confere a origem e limita os envios. Sem configuração, retorna 503 e mantém
os campos. Falhas SMTP não são apresentadas como sucesso. O Gmail ainda pode
aplicar filtros de spam ou rejeições posteriores à aceitação SMTP.
