# Refatoração do código e da execução de IA

Branch: `feat/refatoracao-codigo`.

## Organização

- `clientes_llm.py`: transportes Ollama e API compatível, pools HTTP reutilizáveis,
  rejeição de respostas incompletas e métricas de tokens quando fornecidas.
- `execucao.py`: admissão por endpoint, orçamento da consulta e registro de duração,
  espera e número de chamadas, sem registrar perguntas, imagens ou chaves.
- `chat.py`: serviço de chat, independente dos handlers HTTP de `web.py`.
- `site/chat.js`: interface de consulta, cartazes e interpretação da busca do mapa.
  Carregado depois de `app.js`, mantendo os globais existentes para compatibilidade.
- `busca_lexical.py`: candidatos BM25 independentes da janela vetorial.

Os imports antigos de clientes em `geracao.py` e do chat em `web.py` continuam
funcionando. A separação do JavaScript mantém o estado compartilhado existente;
não é uma conversão completa para módulos ES.

## Execução

| Variável | Padrão | Efeito |
|---|---:|---|
| `PONTOATIVO_LLM_SIMULTANEAS` | 1 | Chamadas simultâneas por endpoint |
| `PONTOATIVO_LLM_FILA` | 4 | Chamadas adicionais admitidas em espera |
| `PONTOATIVO_LLM_MAX_CHAMADAS` | 8 | Limite global, incluindo retry HTTP 429 |
| `PONTOATIVO_LLM_MAX_CARACTERES` | 24000 | Guarda de tamanho de instruções e entrada |
| `PONTOATIVO_LLM_MODELO_VALIDACAO` | vazio | Modelo revisor no mesmo provedor do RAG |
| `PONTOATIVO_BUSCA_LEXICAL` | 0 | Ativa candidatos BM25 no modo híbrido |

O prazo da consulta usa `PONTOATIVO_OLLAMA_TIMEOUT`, já existente. No servidor,
começa antes da classificação/inicialização e inclui fila, pesquisa e revisões.
O fluxo multimodal também compartilha um prazo entre extração, releitura e texto.
Chamadas posteriores ao prazo são recusadas e respostas que chegam atrasadas são
descartadas pelos clientes controlados. O timeout HTTP não garante cancelamento
da inferência no provedor nem interrompe processamento síncrono já iniciado.

A admissão é por processo. Texto e imagem compartilham o limite quando usam o
mesmo endpoint e configuração. Vários processos exigiriam coordenação externa.
Não há garantia FIFO. O orçamento de caracteres não é uma contagem de tokens:
configure-o para o modelo, incluindo espaço para a saída. Contextos excessivos
são recusados, sem truncar silenciosamente as evidências.

Os adaptadores fecham seus pools no encerramento do servidor. Consumidores que
criam clientes diretamente devem chamar `close()` ao terminar.

## Comportamentos de qualidade

Perguntas completas e claramente sem objeto, como “É acessível?”, recebem pedido
de esclarecimento antes da pesquisa ou inferência. Perguntas com local continuam
no fluxo normal. Não há memória de conversa implícita.

A validação determinística reconhece inversões literais de negação entre conclusão
e evidência. Continua sendo uma heurística conservadora, complementada pelo
revisor semântico; não equivale a prova de implicação lógica.

Cartazes são relidos a partir dos pixels, sem mostrar a primeira transcrição na
segunda chamada. Divergências de horários, datas, local, contato ou sequência
numérica, assim como releitura incerta, impedem a resposta factual. Concordância
entre duas chamadas do mesmo modelo não prova que a leitura está correta.
A releitura custa uma chamada visual adicional. Evidências por coordenadas da
imagem e OCR independente ainda são extensões futuras, dependentes de avaliação.

O BM25 é opt-in: os candidatos adicionais conservam a distância cosseno real e
passam pelas regras de evidência existentes. O índice lexical é um snapshot em
memória; reinicie o servidor após ingestão feita em outro processo. A opção não
foi promovida a padrão sem medir precisão, recall e latência no corpus real.

## Instalação e verificações

`uv.lock` fixa a resolução multiplataforma das dependências. Com uv instalado:

```sh
uv sync --frozen --extra dev --python 3.13
uv run --frozen python -m pytest -q -m 'not integration'
uv run --frozen python -m ruff check src tests
uv run --frozen python -m mypy
```

A CI mantém a instalação CPU existente para Linux e agora executa Ruff e mypy.
O Ruff bloqueia erros de execução; a checagem de tipos começa pelos contratos,
índice lexical e execução. Isso não significa tipagem estrita do repositório todo.

Testes adicionados cobrem saturação, liberação após erro, espera expirada, limite
compartilhado por endpoint, orçamento de chamadas/contexto, esclarecimento sem
LLM, divergência visual, negação e recuperação fora da janela vetorial.

## Avaliação com modelos reais

Com o servidor iniciado, execute explicitamente:

```sh
.venv/bin/python scripts/avaliar_concorrencia.py --usuarios 3 --rodadas 3 > /tmp/concorrencia.jsonl
```

O teste usa a API do servidor para incluir a admissão compartilhada. Registra
  latências p50/p95, modos e erros; aprovação automática não é avaliação humana.
Pode consumir a cota configurada. O comparador histórico continua disponível e
teve sua instrumentação adaptada ao novo transporte HTTP. Seus processos
isolados não medem a fila compartilhada do servidor.

Antes de escolher outro modelo ou ativar BM25 por padrão, compare as mesmas
perguntas e fontes em múltiplas rodadas, incluindo falsos positivos/negativos do
validador, ambiguidades, negações, elegibilidade, datas antigas, conflitos e
cartazes com múltiplas colunas. Nenhuma melhoria de latência ou acurácia com
modelos reais é alegada apenas pelos testes automatizados desta refatoração.
