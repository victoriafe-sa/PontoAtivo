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

### Quando coordenar limites entre processos

Antes de um deploy com múltiplos processos ou instâncias, ou se a cota de um
provedor compartilhado começar a ser atingida, reavalie os limites do piloto.
`limites.py` conta requisições por rota e IP, com janela global para trajetos.
`contribuicoes.py` mantém contadores próprios por IP e globais. `execucao.py`
administra vagas e fila de inferência por endpoint e configuração em cada
processo. O orçamento de tempo, volume de texto e chamadas de uma consulta
continua local à requisição. `contas.py` grava tentativas de autenticação no
SQLite. A topologia do banco para várias instâncias é uma decisão separada.

Uma opção futura é um armazenamento compartilhado com contadores atômicos de
janela, tempo fornecido pelo serviço, TTL e uma chave por rota e escopo.
Uma recusa deve preservar 429 e o mesmo cálculo de `Retry-After` entre
processos. A fila de inferência exige vagas com expiração e liberação idempotente,
além do limite de espera atual. Se a coordenação falhar, a proposta é retornar
503 nas rotas sujeitas a custo ou cota, sem voltar a contar por processo.

Antes de migrar, ensaie com dois processos e o mesmo backend: concorrência no
limite, renovação da janela, cota global, expiração e liberação das vagas após
erro e indisponibilidade do armazenamento. O piloto mantém a configuração atual.

### Verificação de interface após mudanças em módulos

Com o servidor local e banco de teste, abrir Mapa, filtrar esporte e região e
focar um local pelo assistente. Criar um encontro público pelo mapa. Em outra
sessão, participar, sair e conferir a atualização no mapa e na agenda. Denunciar
como ex-participante, abrir a fila como ADM e cancelar. A conta organizadora
deve ver o aviso; a conta que saiu não deve recebê-lo. Repetir a entrada com
bloqueio entre as contas para confirmar que continua indisponível.

A execução anterior à migração não ocorreu. Em 08/12/2026 a matriz abaixo foi
verificada no estado atual por HTTP, com servidor e contas fictícias:

| Ação | Resultado observado | Verificação |
| --- | --- | --- |
| Abrir mapa e filtrar região e tipo | Brazlândia passou de 64 a 35 locais ao retirar campos de futebol. | Navegador |
| Buscar quadra no Guará e focar local | O assistente retornou oito opções e o comando de foco abriu o local no mapa. | Navegador |
| Publicar encontro pelo resultado do mapa | O encontro apareceu na agenda com comando de cancelamento para a organizadora. | Navegador |
| Entrar e sair com outra conta | Vagas passaram de uma a zero e voltaram a uma. | Navegador |
| Sincronização com o mapa | O encontro de amanhã apareceu no painel do mapa após a saída. | Navegador |
| Cancelar pela organizadora | A agenda informou o cancelamento. | Navegador |
| Impedir participação após bloqueio | Encontro é filtrado e nova entrada recusada. | Teste automatizado de API e serviço |
| Excluir conta com senha incorreta e correta | Senha incorreta preserva sessão; correta invalida sessão e remove o evento organizado, mantendo o alheio. | Teste automatizado HTTP |

A interação de bloqueio pela interface ainda precisa ser verificada com duas
contas que tenham praticado juntas. A repetição de publicação por HTTP também
é testada automaticamente e preserva o identificador.
