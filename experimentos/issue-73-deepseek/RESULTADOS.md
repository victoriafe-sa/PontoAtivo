# Rodada DeepSeek — 10/12/2026

Foram executadas 73 chamadas à API direta `deepseek-flash`: 20 prompts do experimento com RAG, 20 sem RAG e as 33 condições do piloto controlado. O código e os prompts utilizados estavam no commit `fc6fbe83387dcff87d2b82a4cb2576369c1d5f99`; o manifesto está em `ambiente.json` e as entradas, saídas integrais, tokens e tempos por chamada estão em `resultados.jsonl`. A API identificou o modelo como `deepseek-flash`, sem identificar uma versão específica nas respostas. O piloto usa contextos pré-selecionados e não testa a recuperação automática.

Todas as chamadas retornaram HTTP 200 e `finish_reason=stop`; isso não comprova a correção factual. As 33 condições esperadas foram conferidas sem duplicatas. Contagem de palavras por espaços: uma das 20 respostas com RAG ultrapassou 200 palavras; as demais ficaram no limite. A revisão de conteúdo e da rubrica permanece pendente em `revisao-piloto.csv`; campos vazios não são notas nem resultados.

| Cenário | Casos | Mediana de ponta a ponta | p95, posto mais próximo |
|---|---:|---:|---:|
| Prompts com RAG | 20 | 2,16 s | 2,93 s |
| Prompts sem RAG | 20 | 2,15 s | 3,16 s |
| Piloto controlado | 33 | 2,00 s | 2,47 s |

Os tempos incluem rede e serviço remoto, mas não busca vetorial nem execução dos agentes; uma repetição e amostras pequenas limitam a interpretação do p95. Não se deve compará-los diretamente com geração local. A temperatura foi 0 e o raciocínio foi desativado; a saída foi limitada a 1.024 tokens, enquanto os executores históricos indicam até 4.096. A versão, os parâmetros históricos e as condições de execução nem sempre são conhecidos: as comparações precisam declarar essas diferenças. As respostas com e sem RAG usam os prompts históricos, sem nova busca na execução.

O uso informado totalizou 111.424 tokens de entrada e 20.286 de saída. Aplicando a tarifa de pico sem desconto de cache, a estimativa conservadora é US$ 0,0578; não é cobrança medida. O saldo mostrado pela API passou de US$ 1,76 para US$ 1,73 (diferença aproximada de US$ 0,03, com arredondamento e possível consumo externo). A tarifa usada está documentada no manifesto.

Em uma leitura exploratória de três respostas do piloto, `t1-02b--rag_curto` distinguiu a Escola Paralímpica dos COPs; `t1-03b--sem_rag` disse não conseguir confirmar informações sobre academia particular não identificada; `t2-03--rag_curto` reconheceu que os trechos não confirmavam vaga no Gama. Esses exemplos não substituem a aplicação completa da rubrica, nem demonstram a taxa de acertos.

Permanecem pendentes a revisão por caso, o cotejo com os modelos históricos quando as condições permitirem, os cenários da issue #51 e a verificação de mapa, Dúvidas, correções, concorrência e cartaz no fluxo real. A avaliação RAG anterior e suas limitações estão no inventário. A issue #73 foi fechada a pedido da usuária; esse fechamento não comprova os critérios ainda pendentes.

## Revisão preliminar da rubrica

Em revisão assistida, três linhas foram preenchidas parcialmente em `revisao-piloto.csv`; elas indicam observações pontuais e não representam revisão humana. Não foi atribuída nota para afirmações, citações ou temporalidade que não foram integralmente verificadas. As outras 30 condições continuam sem julgamento. Para satisfazer o critério da issue é necessária revisão humana das 33 condições, preservando justificativas e divergências.

## Cenários da issue #51 — contexto fixo

Após autorização específica, `testar_fluxo51.py` executou os três cenários no commit `fc6fbe8`, com DeepSeek direto, 500 tokens máximos de saída e o mesmo modelo na validação. O registro por cenário, parecer, tempos, contagens de tokens e status está em `fluxo-issue51.jsonl`. A pesquisa usa os trechos históricos fixos e não mede recuperação automática, interface nem tempo de carregamento do índice.

| Caso | Resultado observado | Tempo | Chamadas |
|---|---|---:|---:|
| Resposta na base | Orientou a procurar secretarias, clubes ou associações; citou DOC-020 e DOC-021. A validação automática aprovou. | 3,13 s | 2 |
| Informação ausente | Informou que os documentos não confirmavam como começar a correr; abstenção aprovada automaticamente. | 2,41 s | 2 |
| Pergunta ambígua | Pediu o local ou serviço antes da pesquisa, em caminho determinístico, sem chamar o modelo ou o validador. | <0,01 s | 0 |

As quatro chamadas HTTP retornaram 200, sem erro 429 observado; o custo conservador estimado foi US$ 0,00495, sem desconto de cache. A aprovação automática não substitui revisão humana nem demonstra qualidade geral. As condições diferem das rodadas históricas: versão do código, provedor, limite de saída e tratamento determinístico de ambiguidade. Cada caso foi executado uma vez, sem teste de usuários simultâneos ou falhas 429/timeout. Não houve correção de rascunho nesta rodada.

Os testes locais de validação, correção, integração de agentes e classificação do mapa passaram: 44 testes em 0,39 s. Eles usam simulações e não demonstram uma execução de ponta a ponta publicada ou a qualidade do modelo real. Permanecem pendentes a revisão humana das 33 condições, cenários concorrentes e falhas, mapa e Dúvidas de ponta a ponta, avaliação de correções reais e conferência dos registros originais do cartaz e da implantação.

Na triagem mecânica dos 21 casos do piloto que receberam evidências, todos incluíram ao menos um ID de trecho reconhecido e nenhum ID citado pelo padrão empregado estava fora dos IDs recebidos. Essa verificação não examina se cada afirmação é sustentada pela citação, não cobre outros formatos de referência e não substitui a rubrica humana.
