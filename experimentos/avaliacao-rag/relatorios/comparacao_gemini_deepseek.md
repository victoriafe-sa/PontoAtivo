# Aba Dúvidas e leitura de cartazes: Gemini x DeepSeek (dezembro de 2026)

Comparação feita para decidir o modelo do sistema na nuvem (Azure). As duas
rodadas usam o **fluxo de agentes** (o mesmo do site), as 18 perguntas de
[`dados/rag/perguntas/avaliacao.jsonl`](../../../dados/rag/perguntas/avaliacao.jsonl),
o índice com o multilingual-E5-base (28 documentos, 1.455 vetores), `top_k=4`
e limiar de distância 0,12. Os relatórios completos, pergunta por pergunta,
estão em [`historico/`](../historico/).

| Rodada | Relatório |
|---|---|
| Gemini 3.5 Flash-Lite, 08/12/2026 | [avaliacao_20261208_175026_gemini-agentes.md](../historico/avaliacao_20261208_175026_gemini-agentes.md) |
| DeepSeek (`deepseek-flash`), 10/12/2026 | [avaliacao_20261210_134444_deepseek-agentes.md](../historico/avaliacao_20261210_134444_deepseek-agentes.md) |

Comando (com `PONTOATIVO_LLM_PROVIDER` e a chave do provedor no ambiente):

```bash
python -m pontoativo_rag.avaliacao --fluxo agentes --rotulo <provedor>-agentes --verificar-qualidade
```

## Resultado

| | DeepSeek | Gemini |
|---|---|---|
| Perguntas respondíveis que receberam resposta | **11 de 13** | 7 de 13 |
| Respostas citando a fonte relevante | 11 de 11 | 7 de 7 |
| Afirmações sem suporte nas fontes | 0 | 0 |
| Citações inválidas | 0 | 0 |
| Abstenções corretas (5 perguntas sem resposta) | 5 de 5 | 5 de 5 |
| Falsas abstenções | 0 | 0 |
| Respostas recusadas pela validação (só trechos) | 2 (Q07, Q12) | 6 |
| Tempo médio de geração | **3,4 s** | 17,8 s |
| Chamadas médias ao modelo por pergunta | 2,9 | 3,2 |

O DeepSeek respondeu 4 perguntas a mais, mais rápido, sem perder fidelidade:
todas as respostas citam a fonte certa e nenhuma afirmação ficou sem apoio.

## Portão de qualidade

Nas duas rodadas o portão falhou pelos mesmos motivos, que não dependem só do modelo:

- **Recall@k 0,897** (mínimo 0,90): vem da etapa de busca (Q01, Q07 e Q11 recuperam
  só parte das fontes do gabarito), igual nos dois modelos.
- **Cobertura de citações 0,0** (mínimo 0,80): a métrica não é calculada no fluxo de
  agentes, que registra as citações em outro formato.
- **Gerações incompletas** (máximo 0): 2 no DeepSeek e 6 no Gemini, as respostas
  recusadas pela validação.

## Leitura de cartazes com o DeepSeek

Com `PONTOATIVO_LLM_PROVIDER=deepseek`, o cartaz também vai para o `deepseek-flash`
(o Ollama não é usado). Teste em 10/12/2026 com
[`cartaz-teste.png`](../../../docs/entregas/semana-06/multimodalidade-imagem-texto/cartaz-teste.png):

- Chamada direta à API com a imagem: o modelo aceitou a imagem (~615 tokens de
  entrada) e respondeu corretamente "futsal no sábado às 9h, na Quadra Exemplo, em
  Brasília".
- Fluxo completo do site (`/api/perguntar-imagem`: leitura, análise e validação),
  pergunta "Qual o horário do futsal e onde é?": respondido em 6,8 s, com os dois
  itens marcados como sustentados pelo cartaz (`I1`).

## Custo

A rodada do DeepSeek custou menos de US$ 0,10 (cerca de 40 chamadas com ~5 mil
tokens de entrada cada). No site, cada pergunta custa da ordem de US$ 0,005; o
servidor tem um teto diário de perguntas e cartazes para proteger o crédito.
