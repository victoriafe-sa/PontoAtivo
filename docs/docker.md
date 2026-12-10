# Execução com Docker

O repositório não possuía Dockerfile ou Compose. A imagem copia apenas código,
site, catálogo e fontes RAG e dados do mapa; `.env`, bancos, chaves, índices e
caches ficam fora do contexto. Usa Python 3.11, dependências do `uv.lock` e usuário
sem privilégios. O lock atual inclui dependências PyTorch para Linux, inclusive
CUDA: a imagem pode ser grande, mesmo quando a execução usa CPU. Planeje espaço
em disco e monitore memória; não há limite de memória definido por padrão.

## Primeira execução local

Requisitos: Docker Engine com Compose, acesso à internet para dependências e
para baixar o modelo de embeddings, e memória suficiente para o PyTorch/E5 e,
se usado localmente, o Ollama. A primeira ingestão pode demorar vários minutos.

1. Copie `.env.example` para `.env` se ainda não existir e edite esse arquivo.
   Ele contém segredos: não o compartilhe nem o inclua na imagem. Para Ollama
   rodando no Mac ou Windows, use `PONTOATIVO_OLLAMA_BASE_URL=http://host.docker.internal:11434`.
   No Linux, Compose também associa esse nome ao gateway do host; configure o
   Ollama para aceitar conexões do contêiner e restrinja o acesso pela rede.
   `127.0.0.1` dentro do contêiner aponta para o próprio contêiner.
2. Execute:

```sh
docker compose config --quiet
docker compose build
docker compose run --rm web python -m pontoativo_rag.ingestao
docker compose up -d web
docker compose logs -f web
curl -f http://127.0.0.1:8000/
```

A aplicação está acessível apenas no host por padrão. `PONTOATIVO_PORTA` altera
a porta publicada; a porta interna é 8000. O Compose lê `.env` em tempo de
execução; não forneça chaves como argumentos de build. O log informa os modelos
configurados, mas não comprova disponibilidade nem qualidade do serviço.

O volume `banco` guarda contas e encontros (SQLite); `indice` e `gerado` guardam
índice e manifesto; `modelos` guarda o cache Hugging Face. Reiniciar ou executar
`docker compose down` preserva os volumes. Faça backup consistente do SQLite e
não use `docker compose down -v` se quiser preservar os dados. A ingestão é uma
etapa explícita, não ocorre a cada inicialização; repita-a quando fontes ou
configuração de embeddings mudarem. Não execute ingestão simultaneamente com
consultas ao mesmo índice. Atualizações incompatíveis de modelo/coleção exigem
recriar o índice após backup; não apague o banco de contas.

## Modelos e disponibilidade

| Fluxo | Configuração local proposta | Perfil Azure proposto |
|---|---|---|
| Mapa | Ollama, `PONTOATIVO_OLLAMA_MODEL_MAPA`, ou `PONTOATIVO_OLLAMA_MODEL` se vazio | `azure_deepseek`, deployment em `PONTOATIVO_LLM_API_MODEL` |
| Dúvidas/documentos | `PONTOATIVO_DUVIDAS_PROVIDER=gemini`: Gemini `gemini-3.5-flash-lite` e `GEMINI_API_KEY`; ou `principal` para o provedor principal | `PONTOATIVO_DUVIDAS_PROVIDER=principal`, mesmo deployment DeepSeek |
| Cartazes | Ollama com visão, `PONTOATIVO_OLLAMA_MODEL_IMAGEM` (ou modelo Ollama principal) | Continua exigindo Ollama acessível com modelo de visão; sem ele, leitura indisponível |
| Embeddings RAG | `intfloat/multilingual-e5-base`, cache local | Mesmo modelo e cache persistente; não usa DeepSeek |

Os padrões do código são Ollama e Gemini. No Azure, configure em tempo de execução:

```dotenv
PONTOATIVO_LLM_PROVIDER=azure_deepseek
PONTOATIVO_LLM_API_URL=https://SEU-RECURSO.openai.azure.com/openai/v1
PONTOATIVO_LLM_API_MODEL=NOME-EXATO-DO-DEPLOYMENT
PONTOATIVO_LLM_API_KEY=CHAVE-DO-RECURSO
PONTOATIVO_DUVIDAS_PROVIDER=principal
```

Confira conectividade e modelos disponíveis no host com `ollama list` e teste
mapa, Dúvidas e cartaz na aplicação. A inicialização do servidor não verifica se
os provedores estão acessíveis. Sem serviço/chave/modelo, o fluxo correspondente
falha; o site pode iniciar mesmo assim. Nunca exponha Ollama publicamente sem
proteção. `PONTOATIVO_DUVIDAS_PROVIDER=gemini` mantém Gemini e exige sua chave.

## Azure e validação

O guia [Azure](implantacao-azure.md) descreve implantação **de código** no App
Service, não esta imagem. Para contêiner, publique a imagem por seu processo
próprio, injete as variáveis no ambiente, configure a porta 8000 e armazenamento
persistente para `/app/storage`, `/app/dados/rag/vetorial`,
`/app/dados/rag/gerado` e `/app/cache/huggingface`; confirme suporte e permissões
dos montes na plataforma escolhida. O script `azure-iniciar.sh` é do deploy de
código e não é o comando desta imagem. Use uma instância por causa do SQLite e
limites em memória. A capacidade de memória deve ser medida no plano escolhido.

Teste real opcional, com possível cobrança, no ambiente configurado:

```sh
PONTOATIVO_TESTAR_DEEPSEEK=1 python -m pytest tests/pontoativo_rag/test_deepseek_integration.py -q
```

Registre data, deployment/modelo, resultados de texto e JSON, latência e custo
sem registrar chave ou dados privados. Um teste ignorado não é sucesso. Teste
mapa e Dúvidas no ambiente implantado; respostas simuladas não comprovam o modelo
real. Veja também o checklist de avaliação no guia Azure.

**Estado da validação nesta alteração:** o Docker CLI está disponível, porém o
daemon não estava acessível; build, inicialização, persistência após reinício e
inspeção da imagem ainda precisam ser executados. Nenhuma chamada real ao Azure
foi feita; deployment, disponibilidade, custo e fluxos reais permanecem pendentes.

Em 10/12/2026, `docker compose config --quiet` e Ruff do servidor passaram.
Os testes de configuração e cliente passaram (38); o teste real DeepSeek foi
ignorado por não estar habilitado. Em uma execução mais ampla, 77 testes passaram,
mas 19 testes HTTP não puderam abrir uma porta local por restrição do ambiente.
Os testes DeepSeek executados são simulados e incluem objetos/listas JSON e
respostas inválidas; não demonstram inferência real.
