# Decisão: DeepSeek como modelo do PontoAtivo

**Situação:** em vigor desde 08/12/2026 · **Configuração:** [modelos](modelos.md)

O PontoAtivo usou três modelos de linguagem ao longo do projeto. Este documento
registra por que o DeepSeek (`deepseek-flash`) passou a responder todo o sistema
(barra do mapa, documentos, aba Dúvidas e leitura de cartazes) e o que isso custa.
A busca nos documentos não mudou: continua com o multilingual-E5, no próprio servidor.

Os experimentos, as entregas semanais e as avaliações anteriores continuam com os
modelos da época (Gemma 4 e Gemini). Eles não foram reescritos: são o registro do que
foi medido e serviram de base para esta decisão.

## Linha do tempo

| Período | Modelo | Por quê |
|---|---|---|
| Até novembro de 2026 | **Gemma 4 12B**, no Ollama, no computador | Sem custo e sem enviar dados para fora. Passou no portão de qualidade de 12/11/2026 com o fluxo anterior ([referência](../experimentos/avaliacao-rag/atual/referencia_gemma12b_e5.md)), com cerca de 70 s por resposta |
| 03/12/2026 | **Gemini 3.5 Flash-Lite** na aba Dúvidas (API, plano gratuito); Gemma no resto | Respostas mais rápidas para as dúvidas, sem custo |
| 08/12/2026, manhã (publicação na Azure) | **Gemini** em todo o sistema | O App Service da Azure não tem GPU: o Ollama não roda lá |
| Desde 08/12/2026, tarde | **DeepSeek** (`deepseek-flash`) em todo o sistema | Os motivos abaixo |

## Motivos

1. **O Gemma ficou lento demais com o sistema completo.** No Mac M4 de 24 GB, perguntas
   sobre documentos levaram de 160 a 180 s (o limite é 180) e a leitura de cartaz passou
   do tempo ([medições](modelos.md#medições-de-08122026)). Cada pergunta faz duas ou
   mais chamadas ao modelo (análise e validação), e o Gemma divide a memória com o Docker.
2. **O Gemini gratuito era instável e respondia menos.** Em 08/12/2026 a API devolveu
   repetidamente "This model is currently experiencing high demand" (HTTP 503), com
   respostas de 17 a 47 s. Na avaliação completa, a aba Dúvidas respondeu só 7 das 13
   perguntas respondíveis: a validação recusou as outras 6.
3. **O DeepSeek respondeu mais, mais rápido e sem perder fidelidade.** Na mesma
   avaliação (18 perguntas, fluxo de agentes, 10/12/2026):

   | | DeepSeek | Gemini |
   |---|---|---|
   | Perguntas respondíveis com resposta | **11 de 13** | 7 de 13 |
   | Respostas citando a fonte certa | 11 de 11 | 7 de 7 |
   | Afirmações sem suporte | 0 | 0 |
   | Abstenções corretas | 5 de 5 | 5 de 5 |
   | Tempo médio de geração | **3,4 s** | 17,8 s |

   Detalhes na [comparação](../experimentos/avaliacao-rag/relatorios/comparacao_gemini_deepseek.md).
4. **Lê cartazes na nuvem.** O `deepseek-flash` aceita imagens pela API: no cartaz de
   teste, o fluxo completo respondeu certo em 6,8 s. Com o Gemma, a leitura só funcionava
   no computador com o Ollama.

## Custos e riscos assumidos

- **É pago.** O uso desconta de um saldo pré-pago. Cada pergunta custa da ordem de
  US$ 0,005 (algumas chamadas de ~5 mil tokens); a avaliação completa custou menos de
  US$ 0,10. Para o site público não esgotar o saldo, o servidor tem um teto diário de
  600 perguntas e 100 cartazes (cerca de US$ 3 por dia no pior caso), além do limite por IP.
- **Os dados saem do servidor.** As perguntas, os trechos das fontes e as imagens dos
  cartazes vão para a API do DeepSeek, empresa da China. A aba Dúvidas avisa para não
  incluir dados pessoais ou sensíveis.
- **Depende de um serviço externo.** Sem internet, sem saldo ou com a API fora do ar, o
  assistente para de responder; o mapa e a busca continuam funcionando.
- **O portão de qualidade ainda não passa**, como já acontecia com o Gemini: 2 perguntas
  recusadas pela validação, recall de 0,897 (mínimo 0,90, da etapa de busca) e a
  cobertura de citações, que não é calculada no fluxo de agentes.

## Como voltar atrás

O código mantém as alternativas e os testes delas. Para trocar, mude
`PONTOATIVO_LLM_PROVIDER` no `.env` e reinicie o servidor ([modelos](modelos.md#alternativas)):

- `ollama`: Gemma 4 no computador, sem custo e sem enviar dados, mais lento; serve de
  plano B offline para uma demonstração.
- `gemini`: precisa de `GEMINI_API_KEY`; o servidor tenta um modelo reserva quando o
  principal está sobrecarregado.
