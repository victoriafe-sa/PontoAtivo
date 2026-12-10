# Issue 73 — inventário e plano de execução

Verificação em 10/12/2026. Este documento registra progresso e pendências; não é um relatório final nem prova de implantação. A `main` consultada está no commit `fc6fbe8` e inclui o PR #77. A cópia de trabalho usada para preparar o executor está no commit `04e6b08`; antes de executar, atualize ou use uma cópia da `main` e registre o commit efetivo.

| Solicitação | Evidência e situação |
|---|---|
| RAG atual, 18 perguntas | [Relatório da rodada DeepSeek](https://github.com/victoriafe-sa/PontoAtivo/blob/main/experimentos/avaliacao-rag/historico/avaliacao_20261210_134444_deepseek-agentes.md) e [comparação com Gemini](https://github.com/victoriafe-sa/PontoAtivo/blob/main/experimentos/avaliacao-rag/relatorios/comparacao_gemini_deepseek.md). O gate falhou: recall 0,897, cobertura automática 0 e duas gerações incompletas. O relatório aponta limitação na métrica de cobertura dos agentes. Verificar rastreabilidade do índice, configuração, respostas e revisão humana antes de generalizar. |
| Cartaz | O relatório comparativo descreve uma chamada direta e um teste do fluxo web com cartaz de teste em 10/12; verificar os registros originais, identificação de commit, custo e reprodução antes de considerá-lo plenamente documentado. |
| Piloto econômico | `../avaliacao-rag/piloto-2026-12-10/LEIA-ME.md`: uma resposta gerada e uma abstenção sem geração; índice de origem exata não confirmada, sem tokens/custo e revisão humana pendente. Não permite conclusão geral. |
| Experimentos com e sem RAG | 20 prompts por cenário disponíveis; nenhuma rodada DeepSeek correspondente foi localizada. Os registros históricos têm lacunas e parâmetros diferentes, conforme os respectivos READMEs. |
| Piloto controlado | `../novos-testes/verificar.py` confirmou 33 condições e isolamento do gabarito. A rodada histórica Llama/Qwen não possui julgamentos humanos completos. Não foi localizada rodada DeepSeek; o contexto é pré-selecionado e não mede recuperação. |
| Cenários da issue 51, mapa e Dúvidas | Três cenários de contexto fixo executados e registrados em `fluxo-issue51.jsonl`; faltam concorrência, erros, correções reais e testes de ponta a ponta. |
| Rubrica humana e relatório da banca | Pendentes: julgamento por caso, mediana e p95 quando adequados, análise de erros, comparações somente onde válidas, rastreabilidade e limitações. |

## Rodada preparada

`executar.py` prepara 20 prompts com RAG, 20 sem RAG e as 33 condições do piloto, em chamadas sequenciais, com temperatura 0 e raciocínio desativado. Salva prompts, resposta integral da API, tokens, tempo e commit em `resultados.jsonl`, sem sobrescrever resultados anteriores. Não envia o gabarito do piloto. A saída máxima de 1.024 tokens difere dos 4.096 tokens do executor histórico; diferenças de modelo, plataforma e configuração impedem comparações ingênuas de latência ou causalidade. Verificar `finish_reason` e respostas truncadas.

O executor interrompe a rodada quando a soma estimada pelas tarifas de pico sem desconto de cache se aproxima de US$ 0,25; essa estimativa não é garantia de cobrança nem captura consumo simultâneo de outros processos. Em 10/12 a consulta retornou saldo de US$ 1,76, sujeito a alterações. A [tabela de preços consultada](https://api-docs.deepseek.com/quick_start/pricing/) indica US$ 0,30 por milhão de tokens de entrada sem cache e US$ 1,20 por milhão de saída no pico. Antes de executar, confirmar saldo, tarifa e orçamento. O limite de saída reduz o custo potencial e pode afetar a comparabilidade.

Após autorização explícita, as 73 chamadas foram executadas. Os resultados e a análise técnica estão em `resultados.jsonl` e `RESULTADOS.md`. A rodada não cobre por si só o fluxo completo dos agentes, a issue 51, cartaz, revisão humana ou relatório final. A issue foi fechada a pedido da usuária; os critérios pendentes permanecem registrados neste documento.
