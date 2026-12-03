# Issue #51 — Gemma local e GPT-OSS na aba Dúvidas

[Issue no GitHub](https://github.com/victoriafe-sa/PontoAtivo/issues/51)

## Rodada de 1º de dezembro de 2026

O [registro original](2026-12-01.jsonl) contém oito consultas. Em cada
par, os provedores receberam os mesmos trechos iniciais. A busca
complementar dependeu do parecer de cada modelo. A latência total
incluiu o fluxo de agentes e, na primeira consulta, o custo de preparar
a busca. O Gemma usou `gemma4:12b` e o Groq usou `openai/gpt-oss-120b`.

| Caso | Trechos iniciais | Gemma local | GPT-OSS via Groq |
|---|---|---|---|
| Resposta na base · Como começar no esporte paralímpico? | DOC-020, DOC-021 e DOC-022 | 180,02 s. Sem resposta aprovada. Timeout na correção. | 12,26 s. Sem resposta aprovada. Dois HTTP 429. |
| Informação ausente · Como começar a correr? | DOC-020, sobre esporte adaptado | 69,84 s. Abstenção aprovada, com explicação sobre o conteúdo da fonte. | 2,17 s. Abstenção aprovada, curta e direta. |
| Ambígua · É acessível? | DOC-014 e DOC-010 | 180,01 s. Sem resposta aprovada. Timeout. | 5,28 s. Sem resposta aprovada. Dois HTTP 429. |
| Caso extra · Como faço matrícula nos Centros Olímpicos e Paralímpicos? | DOC-012 e DOC-001 | 180,02 s. Sem resposta aprovada. Timeout. | 8,03 s. Sem resposta aprovada. Dois HTTP 429. |

Nos três casos selecionados, cada modelo teve uma aprovação na validação.
No caso claro, a aprovação deve vir acompanhada de uma orientação fiel
às fontes sobre clubes, associações ou secretarias. No caso sem
informação, deve reconhecer que o trecho não orienta sobre corrida.
No caso ambíguo, deve perguntar qual é o local ou qual aspecto de
acessibilidade a pessoa quer saber. A aprovação automática, a adequação
da resposta e os erros HTTP são observações distintas.

## Repetição com trechos fixos

O [script](comparar.py) reutiliza os textos, a ordem e os IDs dos trechos
iniciais. Os dois provedores recebem a mesma evidência. Se a validação
pedir outra busca, a pesquisa devolve uma lista vazia e o fluxo pode
corrigir o rascunho usando o material disponível. O tempo dessa rodada
mede o fluxo com contexto fixo, sem o custo do índice vetorial.

A partir da raiz, com as dependências do projeto instaladas, o Gemma
disponível no Ollama e a chave do Groq no ambiente ou no `.env` local:

```sh
python experimentos/comparacao-modelos/comparar.py --modelo-gemma gemma4:12b --saida experimentos/comparacao-modelos/issue-51-rodada.jsonl
```

O script também mede a classificação de “quadra no Gama” com o
mesmo Gemma. Use `--provedor ollama` ou `--provedor groq` para
rodar cada provedor separadamente e informe um arquivo de saída novo
em cada execução.

## Rodada de 2 de dezembro de 2026

Os três pares usaram as mesmas perguntas e os mesmos IDs de trechos,
na mesma ordem. O tempo inclui análise, validação, correções e
eventual espera por novas tentativas do Groq. Cada caso foi executado
uma vez por provedor nesta rodada.

| Caso | Gemma 4 12B local | GPT-OSS 120B via Groq |
|---|---|---|
| Resposta na base | 137,37 s. O validador reprovou o rascunho por sustentação e, após correção, por omissão de uma condição de elegibilidade. | 8,62 s. O primeiro rascunho foi reprovado por sustentação e a correção terminou sem resposta aprovada. Dois HTTP 429. |
| Informação ausente | 20,04 s. Abstenção aprovada e clara, com explicação de que a fonte aborda esporte adaptado. | 63,63 s. Abstenção aprovada e direta, limitada aos trechos disponíveis. Quatro HTTP 429 recuperados por novas tentativas. |
| Pergunta ambígua | 51,83 s. O validador reprovou os rascunhos por completude. O pedido de esclarecimento não chegou à resposta final. | 63,51 s. Pedido de esclarecimento aprovado. A resposta pergunta qual local ou serviço deve ser consultado. Dois HTTP 429 recuperados por novas tentativas. |
| **Respostas aprovadas** | **1/3** | **2/3** |
| **HTTP 429 nas consultas documentais** | **0** | **8** |

O Gemma também acertou a classificação de “quadra no Gama” na
primeira chamada local, em 81,36 s. A medição é do classificador,
com carregamento inicial, e não representa o tempo da interface
para buscas diretas que dispensam essa etapa.

Registros brutos da rodada: [Gemma](issue-51-gemma-2026-12-02.jsonl)
e [GPT-OSS](issue-51-groq-2026-12-02.jsonl).

## Decisão

Manter a configuração avaliada na issue, com Gemma local no Mapa e
GPT-OSS via Groq em Dúvidas. O teste local eliminou os erros HTTP 429,
mas aprovou uma resposta a menos e levou 137,37 s no caso claro,
que terminou sem resposta nos dois provedores. O GPT-OSS pediu
esclarecimento no caso ambíguo. A cota da Groq afetou os três casos
e fez duas respostas ultrapassarem 60 s.

Os provedores continuam selecionáveis pela configuração existente.
A decisão vale para os modelos, a máquina e os três casos avaliados.

## Rodada simultânea de 3 de dezembro de 2026

Para repetir na raiz do projeto, escolha um arquivo de saída novo:

```sh
python experimentos/comparacao-modelos/comparar.py --usuarios 3 --modelo-gemma gemma4:12b --saida experimentos/comparacao-modelos/nova-rodada-simultanea.jsonl
```

Cada provedor recebe um lote com as mesmas três perguntas. Uma barreira libera
os três usuários juntos. Cada processo executa o fluxo documental com os trechos
fixos da rodada anterior e registra suas próprias tentativas HTTP, incluindo as
correções e a validação. Os processos medem a latência desde a entrada no fluxo.
A preparação do índice e o transporte entre navegador e aplicação ficam fora
dessa medição. O provedor pode enfileirar as chamadas internamente.

Com outros valores de `--usuarios`, o script percorre os casos selecionados em
lotes e volta ao primeiro caso para completar o último lote. Sem essa opção,
continua disponível a comparação sequencial original, incluindo o Mapa.

[Resultados individuais e tentativas HTTP](issue-51-concorrencia-2026-12-03.jsonl)

| Provedor | Caso | Tempo (s) | Aprovada | HTTP 429 | Timeouts |
|---|---|---:|---|---:|---:|
| ollama | clara | 180.01 | Não | 0 | 1 |
| ollama | sem_informacao | 180.02 | Não | 0 | 1 |
| ollama | ambigua | 180.01 | Não | 0 | 1 |
| groq | clara | 1.54 | Não | 1 | 0 |
| groq | sem_informacao | 39.52 | Não | 2 | 0 |
| groq | ambigua | 19.41 | Não | 2 | 0 |

Os dois provedores ficaram em 0/3 aprovações. No Gemma, cada consulta recebeu uma primeira resposta HTTP 200 e depois esgotou o prazo. No Groq, os casos claro e ambíguo terminaram com HTTP 429, e o caso sem informação terminou com reprovação do validador. Esta rodada não demonstrou atendimento satisfatório de três usuários simultâneos em nenhuma das configurações.

## Decisão após o teste do Gemini — 03/12/2026

A aba Dúvidas passou a usar Gemini 3.5 Flash-Lite para análise e validação de perguntas textuais. Dois lotes de três usuários receberam 3/6 respostas finais sem repetição e outros dois lotes receberam 5/6 com uma repetição por HTTP 503. Uma das duas repetições recuperou a consulta (7,09 s adicionais); a outra voltou a receber 503 (5,24 s). A configuração permite três chamadas simultâneas por processo e mostra trechos recuperados para consulta se a geração falhar.

Registros com repetição: [lote 1](issue-51-gemini-retry-503-lote-1.jsonl) e [lote 2](issue-51-gemini-retry-503-lote-2.jsonl).
