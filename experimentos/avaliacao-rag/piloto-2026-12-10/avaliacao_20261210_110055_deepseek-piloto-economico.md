# Avaliação do PontoAtivo RAG — 2026-12-10T11:00:55

Arquivo gerado automaticamente por `python -m pontoativo_rag.avaliacao`.
Os valores abaixo vêm de uma execução real; nada foi editado à mão.

## Configuração

- **provenance:** `{'provedor': 'deepseek', 'modelo_geracao': 'deepseek-flash', 'modelo_embeddings': 'intfloat/multilingual-e5-base', 'colecao': 'pontoativo_e5_base_v1', 'chunking': {'algoritmo': 'parent-segment-v1', 'parent_tokens': 450, 'overlap_tokens': 50, 'segment_tokens': 120}, 'ingestao': None}`
- **executado_em:** `2026-12-10T11:00:55`
- **perguntas:** `piloto-economico.jsonl`
- **fluxo:** `agentes`
- **modelo_embeddings:** `intfloat/multilingual-e5-base`
- **modelo_llm:** `deepseek-flash`
- **resposta_estruturada:** `True`
- **tentativas_maximas:** `2`
- **num_predict:** `1600`
- **reranker:** `hibrido`
- **top_k:** `4`
- **limiar_distancia:** `0.12`
- **chunk_pai_palavras:** `450`
- **sobreposicao_palavras:** `50`
- **segmento_embedding_palavras:** `120`
- **vetores_no_banco:** `1431`
- **duracao_total_s:** `9.4`

## Resumo

| Métrica | Valor |
|---|---|
| perguntas | 2 |
| respondiveis | 1 |
| sem_resposta_na_base | 1 |
| recall_medio_at_k | 1.00 |
| acerto_ao_menos_uma_fonte | 1.00 |
| abstencoes_corretas | 1 |
| falsas_abstencoes | 0 |
| respostas_citando_fonte_relevante | 1 |
| respostas_geradas_respondiveis | 1 |
| citacoes_invalidas | 0 |
| distancia_melhor_respondiveis | 0.09 |
| distancia_melhor_sem_resposta | 0.16 |
| tempo_medio_recuperacao_s | 2.79 |
| tempo_medio_geracao_s | 3.85 |
| tentativas_medias_geracao | 2.00 |
| tempo_total_geracao_s | 3.85 |
| cobertura_media_citacoes | 0.00 |
| suporte_factual_medio | 1.00 |
| afirmacoes_sem_suporte | 0 |
| geracoes_incompletas | 0 |

## Verificação de qualidade

❌ Limites não atendidos:
- cobertura de citações 0.0 abaixo do mínimo 0.80

Recall@k é calculado por fonte: fração das fontes do gabarito presentes entre os
trechos recuperados. Distância é a distância cosseno (menor = mais próximo) e
não representa probabilidade de a resposta estar correta.

## Resultados por pergunta

| ID | Categoria | Recall@k | Melhor dist. | Modo | Absteve | Citou relevante | Recup. (s) | Geração (s) | Tentativas |
|---|---|---|---|---|---|---|---|---|---|
| Q04 | pecs | 1.00 | 0.087 | rag | False | True | 5.39 | 3.9 | 2 |
| Q14 | sem_resposta | — | 0.160 | abstencao | True | — | 0.19 | 0.0 | 0 |

## Respostas registradas (para revisão de fidelidade)

### Q04 — Quanto a Novacap está investindo em Pontos de Encontro Comunitário e quantos PECs pretende instalar ou revitalizar?

- **Gabarito:** DOC-009
- **Referência esperada:** DOC-009: mais de R$ 10 milhões; quase 200 PECs.
- **Fontes recuperadas:** DOC-009
- **Fontes citadas:** DOC-009

Trechos recuperados:

- `F1` DOC-009, seção GDF na Sua Porta investe mais de R$ 10 milhões em pontos de encontro comunitário no DF — distância 0.087
- `F1` DOC-009, seção GDF na Sua Porta investe mais de R$ 10 milhões em pontos de encontro comunitário no DF — distância 0.103
- `F1` DOC-009, seção GDF na Sua Porta investe mais de R$ 10 milhões em pontos de encontro comunitário no DF — distância 0.115

Resposta:

> A Novacap mobilizou um investimento de mais de R$ 10 milhões para implantar e revitalizar quase 200 pontos de encontro comunitário (PECs). A gestão de fornecimento dos aparelhos atende aos 188 pontos prioritários de expansão. [F1]

- **Fidelidade:** _pendente de revisão humana_

### Q14 — Qual é o preço da mensalidade das academias particulares do Lago Sul?

- **Gabarito:** sem resposta na base
- **Referência esperada:** Nenhuma fonte da base trata de academias particulares ou preços no Lago Sul.
- **Fontes recuperadas:** DOC-025, DOC-001, DOC-015
- **Fontes citadas:** nenhuma

Trechos recuperados:

- `F1` DOC-025, seção Guia dos Espaços Públicos de Lazer do Distrito Federal > Onde estão os Espaços Públicos de Lazer (EPLs) do DF? > Aparelhos de Ginástica — distância 0.171
- `F2` DOC-001, p. 55, seção PROGRAMA ESCOLA DE ESPORTE — distância 0.160
- `F3` DOC-001, p. 52, seção PROGRAMA ESCOLA DE ESPORTE — distância 0.166
- `F4` DOC-015, seção TÍTULO II – DA ORDEM ECONÔMICA ESPORTIVA > CAPÍTULO II – DAS RELAÇÕES DE TRABALHO NO ESPORTE > Seção VII – Do Contrato de Formação Esportiva — distância 0.166

Resposta:

> Os documentos recuperados não oferecem evidências suficientes para responder.

- **Fidelidade:** _pendente de revisão humana_
