# Preparação da apresentação — avaliação, custos e operação

Atualizado em 10/12/2026. Este material distingue **medido**, **proposto** e **pendente de confirmação**. Não representa uma implantação ou uma avaliação nova.

## Slide 1 — Como avaliamos o assistente

**Objetivo:** responder com base em documentos e reconhecer quando não há evidência suficiente.

- Conjunto de 18 perguntas: 13 respondíveis e 5 sem resposta na base, incluindo dois casos adversariais.
- **Recall@4 por fonte:** fração das fontes esperadas recuperadas entre os resultados. Também medimos se ao menos uma fonte esperada apareceu.
- **Abstenção:** verificar se o sistema evita responder quando a base não tem a informação; acompanhar também abstenções indevidas.
- **Qualidade da resposta:** citações, suporte factual e revisão humana; os indicadores automáticos são aproximações e não comprovam correção semântica.
- Latência e falhas complementam a avaliação; não são medidas de precisão.

**Critérios propostos para uma próxima avaliação:** recall médio ≥ 0,90; ao menos uma fonte esperada em ≥ 95% das perguntas respondíveis; abstenção correta em ≥ 90% dos casos sem resposta; nenhuma citação inexistente; cobertura de citações ≥ 0,80; revisão humana de todas as respostas do conjunto. São metas iniciais da equipe, não resultados obtidos nem garantias estatísticas. Com amostra pequena, relatar contagens junto às porcentagens.

Fonte do conjunto e procedimento: [avaliação RAG](../experimentos/avaliacao-rag/README.md).

## Slide 2 — Resultados e limites

| Ensaio | Resultado registrado | O que significa |
|---|---|---|
| Recuperação, sem geração, 18 perguntas | Recall médio@4 **0,94**; ao menos uma fonte esperada em **13/13** respondíveis; **5/5** abstenções corretas; **0/13** falsas abstenções | Evidência sobre recuperação e regra de abstenção nesse conjunto, não sobre qualidade de respostas geradas. |
| Fluxo de agentes com DeepSeek, piloto de 2 perguntas | **1/1** fonte relevante recuperada e citada na pergunta respondível; **1/1** abstenção correta; portão de cobertura de citações **não atingido** (0,00 ante mínimo 0,80) | Demonstra uma execução real limitada; não permite generalizar. A fidelidade ainda estava pendente de revisão humana. |

A avaliação sem geração apresenta portão automático aprovado, mas isso **não significa aprovação do RAG completo**: não houve geração para avaliar. Os casos Q01 e Q11 tiveram recuperação parcial das fontes esperadas. No piloto gerado, há uma referência `[F1]` na resposta, embora a cobertura calculada seja zero: investigar a segmentação e o cálculo antes de atribuir uma causa ou alterar o resultado.

Fontes: [recuperação sem API](../experimentos/avaliacao-rag/piloto-2026-12-10/avaliacao_20261210_105855_recall-sem-api.md) e [piloto com agentes](../experimentos/avaliacao-rag/piloto-2026-12-10/avaliacao_20261210_110055_deepseek-piloto-economico.md).

**Próxima rodada recomendada:** executar as mesmas 18 perguntas com o fluxo de agentes e o deployment usado na demonstração; revisar respostas e citações manualmente; registrar modelo, índice, tempo, erros e consumo. A execução faz chamadas reais e pode gerar cobrança:

```bash
.venv/bin/python -m pontoativo_rag.avaliacao --fluxo agentes --verificar-qualidade --rotulo apresentacao
```

Para comparar com um baseline, usar as mesmas perguntas e fontes, com condições e versões registradas: por exemplo, LLM sem contexto RAG versus fluxo com RAG. Avaliar cada resposta com a mesma rubrica humana. Há [experimentos históricos com e sem RAG](../experimentos/README.md), mas não presumir que sejam uma comparação controlada da configuração atual. Separar perguntas de ajuste das perguntas finais em avaliações futuras.

## Slide 3 — Custos e decisões de arquitetura

**Cenário de referência proposto:** uma instância Linux no Azure App Service, SQLite e Chroma persistentes, embeddings E5 locais e chamadas de geração ao deployment configurado. Plano B1/B2 deve ser validado por medição de memória. O [guia de implantação](implantacao-azure.md) descreve publicação de código; o [Docker Compose](../docker-compose.yml) é uma alternativa de execução, não prova de deploy com contêiner.

| Componente | Como estimar o custo mensal | Situação |
|---|---|---|
| App Service | preço do plano por hora × horas faturadas | Consultar preço por região e SKU na calculadora; confirmar recursos ativos. |
| LLM | (tokens de entrada ÷ unidade de cobrança × tarifa de entrada) + (tokens de saída ÷ unidade × tarifa de saída), somados em todas as etapas e tentativas | Preço, unidade, deployment e consumo reais ainda precisam ser confirmados. Uma pergunta pode envolver várias chamadas. |
| Armazenamento e backups | capacidade, operações e retenção dos serviços contratados | Definir destino, frequência e custo de backup. |
| Monitoramento | ingestão/retenção de logs e regras/notificações aplicáveis | Depende da configuração; não assumir custo zero. |
| Serviços de mapas, rotas e rede | consumo efetivo, cotas e tarifas aplicáveis | Consultar condições dos serviços usados e eventuais excedentes. |

**Exemplo somente ilustrativo, com valores fictícios:** 1.000 perguntas/mês × 4 chamadas/pergunta × 1.000 tokens de entrada = 4 milhões de tokens de entrada; 1.000 × 4 × 250 = 1 milhão de saída. Se as tarifas hipotéticas fossem R$ 1 por milhão de entrada e R$ 2 por milhão de saída, a geração custaria **R$ 6/mês**, além de infraestrutura e demais serviços. Não são preços reais nem medições do projeto. Substituir quantidade de chamadas, tokens e tarifas pelos dados do provedor; incluir tentativas e possíveis custos mínimos ou de capacidade reservada.

**Construir versus contratar:** construir o mapa, a orquestração e a curadoria permite adaptar a experiência e o controle de fontes; usar um LLM gerenciado reduz trabalho de hospedar inferência, mas cria custo variável e dependência de fornecedor. SQLite e Chroma locais simplificam o protótipo; múltiplas instâncias exigiriam rever persistência, concorrência e limites compartilhados. A CI em `.github/workflows/ci.yml` executa verificações e testes; publicação automática no Azure depende da conexão descrita no guia e deve ser confirmada.

**Atenção:** não assumir que parar o aplicativo elimina a cobrança do plano, nem que créditos de estudante cobrem uma oferta de modelo específica. Confirmar medidores, elegibilidade e fatura na assinatura. Fontes: [calculadora Azure](https://azure.microsoft.com/pricing/calculator/), [custos do Foundry](https://learn.microsoft.com/en-us/azure/foundry/concepts/manage-costs), [modelos de cobrança](https://learn.microsoft.com/en-us/azure/foundry/concepts/billing-concepts) e [custos do Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/usage-estimated-costs).

## Slide 4 — Monitoramento: atual e proposto

**Já existente:** o projeto registra execuções dos agentes, incluindo identificador, etapas, modelos, fontes e tempos; segundo o README, perguntas e textos das respostas ficam fora desses registros. Há limites de concorrência e de requisições. Confirmar retenção, persistência e acesso na implantação escolhida.

**Proposta operacional — ainda não demonstrada como implantada:**

| Sinal | Frequência/alerta inicial proposto | Ação |
|---|---|---|
| Disponibilidade e erros HTTP 5xx | Verificar a cada 5 min; alertar se falhas persistirem por 10 min | Investigar serviço e dependências; registrar incidente. |
| Latência ponta a ponta | Acompanhar p50/p95; investigar p95 > 15 s em janela de 30 min com volume suficiente | Verificar chamadas, filas e provedor; calibrar após linha de base. |
| Erros do provedor, 429 e fallback | Alertar em aumento sustentado sobre linha de base | Conferir cota, autenticação e disponibilidade; evitar tentativas ilimitadas. |
| Memória e disco | Alertar acima de 80% sustentados por 15 min | Investigar consumo, capacidade e persistência. |
| Qualidade e abstenções | Avaliar semanalmente amostra revisada; comparar por categoria com referência | Investigar fontes, recuperação e respostas antes de mudar limiares. |
| Custo e consumo | Revisar diariamente durante piloto; alertas de orçamento em 50%, 80% e 100% | Investigar volume, tentativas e medidores; orçamento/alerta não é necessariamente limite rígido. |

Esses limiares são propostas iniciais, não SLOs validados. Evitar logar perguntas, respostas, credenciais ou dados pessoais sem política apropriada; usar dados agregados, controle de acesso e retenção definida. Alertas e serviços podem ter custo.

## Slide 5 — Drift, atualização e retreino

**Risco:** perguntas dos usuários, documentos, espaços disponíveis e comportamento do provedor podem mudar. Uma mudança na distribuição é um sinal para investigar, não uma prova de perda de qualidade.

1. **Fontes:** verificar catálogo, data, links e atualizações mensalmente e após mudanças oficiais relevantes. Curar e versionar alterações; não assumir que o mapa reflete condições em tempo real.
2. **Consultas e recuperação:** comparar semanalmente, com dados agregados e amostra suficiente, categorias de intenção, distâncias, abstenções, fontes recuperadas e falhas com uma linha de base. Calibrar limiares após observar uso real; não interpretar distância como probabilidade de acerto.
3. **Qualidade:** repetir o conjunto de referência após troca de modelo, prompt, chunking, fonte ou índice e revisar amostras humanas. Investigar erros por categoria, referências inexistentes, respostas sem apoio e abstenções erradas.
4. **Atualização:** revisar fontes → versionar → gerar novo índice em ambiente separado → rodar avaliação e revisão → publicar se aprovado → manter versão anterior para retorno. O procedimento de troca segura é proposto; a ingestão atual não garante troca atômica.
5. **Retreino:** o sistema usa modelos pré-treinados; atualização de fontes e reindexação não são retreino. Fine-tuning só seria considerado com dados autorizados, suficientes e rotulados, baseline, avaliação independente e análise de custo/benefício. Não há retreino automático demonstrado.

## Roteiro curto para perguntas

- **Por que RAG?** Para recuperar evidências específicas e apresentá-las como fontes, reduzindo a dependência da memória do modelo; isso não elimina erros.
- **Por que não só busca textual?** Embeddings ajudam a recuperar perguntas com formulações diferentes; uma comparação controlada com busca lexical é necessária para quantificar a vantagem.
- **O que acontece sem evidência?** O fluxo prevê abstenção ou recuperação sem geração quando apropriado; a taxa real deve ser medida em conjunto representativo.
- **Como sabem que funciona?** Temos avaliação de recuperação em 18 casos e um piloto de geração de 2 casos; a avaliação completa da configuração atual e a revisão humana continuam necessárias.
- **Quanto custa?** Depende do plano, região, uso, tokens, tentativas e contrato; a planilha de estimativa acima precisa dos medidores reais para fornecer valor confiável.
- **Como detectam drift?** A proposta compara sinais de consulta e qualidade com uma linha de base, investiga amostras e reavalia após mudanças; não afirmar que já há detecção automática.
