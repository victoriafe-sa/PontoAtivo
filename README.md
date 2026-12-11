# PontoAtivo

**Encontre espaços para praticar atividades físicas no Distrito Federal e descubra informações apoiadas em fontes oficiais.**

O PontoAtivo é um projeto acadêmico do **Challenge 2 (CBL)**, desenvolvido em torno da Big Idea **Qualidade de Vida**. A aplicação reúne um mapa esportivo e inclusivo, um assistente de perguntas e respostas e ferramentas para organizar atividades em grupo.

## Funcionalidades

- **Mapa de espaços:** consulta e filtros para 3.898 locais, incluindo PECs, quadras, campos, parques, parquinhos e Centros Olímpicos, com informações de acessibilidade disponíveis na base.
- **Assistente com fontes:** responde perguntas a partir de 39 documentos oficiais, utilizando recuperação de informações (RAG). Quando necessário, pede esclarecimentos ou informa que não há evidências suficientes.
- **Encontros:** oferece contas, preferências e agenda para combinar atividades e encontrar parceiros.
- **Leitura de cartazes:** permite enviar uma imagem e fazer perguntas sobre as informações visíveis. O recurso é experimental e suas [limitações estão documentadas](docs/entregas/semana-06/multimodalidade-imagem-texto/README.md).
- **Informações para o planejamento:** integra previsão do tempo, qualidade do ar, feriados e rotas a pé ou para cadeira de rodas, conforme a configuração dos serviços.

> Os dados disponíveis não confirmam vagas, horários ou condições de acessibilidade em tempo real. Consulte a instituição responsável antes de se deslocar.

## Tecnologias

A interface utiliza HTML, CSS, JavaScript e MapLibre. O backend em Python serve o site e as APIs e usa SQLite para contas e encontros. O assistente combina embeddings multilingual-E5, Chroma e modelos de linguagem; o provedor padrão é o DeepSeek. Veja [modelos de IA](docs/modelos.md) para conhecer as alternativas.

Na consulta documental, o fluxo passa por interpretação da pergunta, pesquisa de trechos, análise e validação das evidências antes da apresentação da resposta. A [documentação dos agentes](docs/agentes/) descreve as etapas e seus contratos.

## Comece por aqui

### Pré-requisitos

- Python **3.11 a 3.13**; a versão de referência é a 3.11.
- Acesso à internet para instalar as dependências e baixar o modelo de embeddings no primeiro uso. O modelo ocupa aproximadamente 1,1 GB e é reutilizado do cache.
- Uma chave de API do DeepSeek para a configuração padrão do assistente. O uso do provedor pode gerar custos.

### 1. Instale as dependências

Com [uv](https://docs.astral.sh/uv/) instalado, execute na raiz do repositório:

```bash
uv sync --frozen --extra dev --python 3.11
```

Como alternativa, use pip:

**macOS e Linux**

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
py -3.11 -m venv .venv
.venv/Scripts/python.exe -m pip install --upgrade pip
.venv/Scripts/python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

O `uv.lock` fixa a resolução usada pelo uv; a instalação com pip não utiliza esse arquivo. Os exemplos a seguir usam o caminho do Python no macOS e Linux. No Windows, substitua `.venv/bin/python` por `.venv/Scripts/python.exe`.

### 2. Configure o ambiente

Copie [`.env.example`](.env.example) para `.env` e preencha `DEEPSEEK_API_KEY`. Se já existir um `.env`, mantenha as configurações existentes e acrescente as opções necessárias; para o provedor padrão, use também `PONTOATIVO_LLM_PROVIDER=deepseek`.

```bash
cp .env.example .env
```

No PowerShell, use `Copy-Item .env.example .env`. Não compartilhe nem versione o arquivo `.env`. As opções de modelos e integrações estão descritas em [configuração e limites](docs/integracoes-novas-funcionalidades.md) e [modelos de IA](docs/modelos.md).

### 3. Crie o índice e inicie o servidor

```bash
.venv/bin/python -m pontoativo_rag.ingestao
.venv/bin/python -m pontoativo_rag.web
```

Acesse [http://127.0.0.1:8766/](http://127.0.0.1:8766/). A primeira ingestão baixa o modelo E5 e cria o índice em `dados/rag/vetorial/`. Abra a interface pelo servidor HTTP, pois ela utiliza módulos JavaScript.

Para opções adicionais e solução de problemas, consulte [como rodar o assistente](docs/rag/como-rodar.md).

## Executar com Docker

Com Docker e Docker Compose instalados, configure o `.env` conforme a seção anterior e execute:

```bash
docker compose up -d --build
docker compose logs -f app
```

A aplicação estará disponível em [http://127.0.0.1:8766/](http://127.0.0.1:8766/). Por padrão, a primeira inicialização baixa o modelo e cria o índice. Índice, banco de contas e cache ficam em volumes Docker e permanecem após `docker compose down`. Após atualizar as fontes, reconstrua o container com `docker compose up -d --build` para atualizar a ingestão.

O acesso de administrador local não funciona pelo Docker. Para implantação, consulte o [guia da Azure](docs/implantacao-azure.md).

## Configuração de serviços

| Serviço | Uso | Configuração |
| --- | --- | --- |
| DeepSeek | Modelo de linguagem padrão | `DEEPSEEK_API_KEY` |
| [Open-Meteo](https://open-meteo.com/) | Previsão do tempo, índice UV e qualidade do ar | Sem chave |
| [BrasilAPI](https://brasilapi.com.br/) | Feriados nacionais nos encontros | Sem chave |
| [openrouteservice](https://openrouteservice.org/) | Rotas a pé e para cadeira de rodas | `PONTOATIVO_ORS_API_KEY`; sem ela, os botões de rota não aparecem |
| Gmail SMTP | Recebimento das contribuições do mapa pela equipe | `PONTOATIVO_GMAIL_APP_PASSWORD`, com senha de app |

A localização da pessoa é usada para calcular rotas somente após sua permissão. Outras variáveis, incluindo limites de chamadas, modelos alternativos e notificações, estão em [`.env.example`](.env.example).

## Desenvolvimento e testes

Na raiz do repositório, execute os testes sem serviços externos e as verificações Python:

```bash
.venv/bin/python -X utf8 -m pytest -q -m "not integration"
.venv/bin/python -m ruff check src tests
.venv/bin/python -m mypy
```

Com Node.js 20, execute também os testes da interface:

```bash
node --test tests/javascript/*.mjs
```

Para testar as ferramentas de curadoria:

```bash
cd curadoria
../.venv/bin/python -B -m unittest discover -s ferramentas/tests
```

Os testes marcados como `integration` dependem de modelos ou serviços externos; alguns exigem credenciais. A verificação de tipos é gradual e cobre os módulos indicados em [`pyproject.toml`](pyproject.toml).

## Estrutura do repositório

| Caminho | Conteúdo |
| --- | --- |
| [`src/pontoativo_rag/`](src/pontoativo_rag/) | Backend, assistente, agentes, contas e encontros |
| [`site/`](site/) | Interface do mapa e do assistente, estilos e base de locais |
| [`dados/`](dados/) | Fontes e catálogo do RAG, além de dados geográficos |
| [`curadoria/`](curadoria/) | Ferramentas e dados para montagem e validação da base do mapa |
| [`tests/`](tests/) | Testes do sistema, da interface e dos experimentos |
| [`docs/`](docs/) | Guias, arquitetura, entregas e verificações |
| [`experimentos/`](experimentos/) | Experimentos e avaliação do assistente |
| [`scripts/`](scripts/) | Scripts de avaliação e geração do site de resultados |
| [`prototipo/`](prototipo/) | Primeira versão do RAG, usada nos experimentos iniciais |

## Documentação

- [Índice da documentação](docs/README.md)
- [Assistente RAG: execução, fontes e avaliação](docs/rag/README.md)
- [Agentes e contratos](docs/agentes/README.md)
- [Modelos de IA](docs/modelos.md)
- [Implantação na Azure](docs/implantacao-azure.md) e [monitoramento](docs/monitoramento.md)
- [Integrações e pendências](docs/integracoes-novas-funcionalidades.md)
- [Experimentos e avaliação](experimentos/avaliacao-rag/)
- [Site de resultados](docs/index.html)

## Como contribuir

1. Para adicionar fontes ao assistente, inclua os arquivos em `dados/rag/fontes/` e registre origem, URL e data de coleta no [catálogo](dados/rag/catalogo.csv).
2. Ao alterar fontes, chunking ou modelo, execute novamente a ingestão e o [portão de qualidade](experimentos/avaliacao-rag/).
3. Execute as verificações relevantes e abra um pull request para revisão.

Mantenha nomes, contatos, áudios e termos assinados de participantes de pesquisa fora do repositório.

## Equipe

Victoria Ferreira · Pedro Alvim · Marcos Bittar · Rebeca Vitória
