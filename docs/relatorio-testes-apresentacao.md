# Relatório de testes para apresentação — 15/12/2026

Atualizado em 10/12/2026. Preparação local sem chamadas ao modelo. Resultados históricos e pendências estão identificados abaixo; isto não comprova implantação.

## Avaliação

- Avaliação completa do fluxo atual: **pendente** de equivalência com o deploy e autorização específica de custo. Revisão humana: responsável é a pessoa usuária; [tabela preparada](revisao-apresentacao.md).
- No piloto registrado, Q04 tem duas frases factuais e `[F1]` depois do ponto final da segunda. O separador antigo criava três fragmentos e descartava o fragmento que continha apenas a referência. A cobertura registrada foi 0,00.
- Após corrigir a associação da referência à frase imediatamente anterior, a mesma resposta é segmentada em duas frases, a segunda com citação: cobertura calculada pela regra de 1/2 = **0,50**, ainda abaixo da meta proposta 0,80. A primeira frase permanece sem citação individual sob essa regra; o número não avalia se a fonte sustenta semanticamente as afirmações. O artefato histórico permanece inalterado. Revisão humana da resposta e das fontes continua pendente.
- Os 17 testes locais do módulo de avaliação passaram, incluindo teste para referência após ponto. Nenhuma geração foi executada.
- Resultado histórico sem geração: recall médio 0,94, fonte esperada em 13/13 respondíveis e abstenção correta em 5/5 sem resposta; não mede qualidade de geração. Ver [preparação](preparacao-apresentacao.md).

## Ponta a ponta

Em 10/12/2026, a URL https://pontoativo.azurewebsites.net/ abriu no navegador integrado. A seção do mapa apresentou 3.915 locais e marcadores; a busca no campo de filtro por “Parque da Cidade” atualizou o total para 58. Esta é uma verificação parcial: não houve inspeção individual dos 58 resultados. A página também exibe links de conta e encontros, mas o roteiro da apresentação continua por confirmar.

Na continuação, a imagem do mapa de fundo e marcadores ficou visível; selecionar Guará atualizou o total para 204 locais. Não houve conferência individual de todos os locais. A lista de tipos abriu visualmente, mas as caixas apareceram sem nomes úteis na árvore de acessibilidade consultada; merece teste com tecnologias assistivas.

Oito testes locais com serviços simulados passaram, incluindo abstenção, falha do modelo, apresentação de falha pelo chat e orçamento de execução. No teste simulado, o fluxo documental entra em `recuperacao_sem_geracao`, e o chat para locais responde “Não consegui responder agora. Tente novamente em instantes.” O teste de dúvidas verifica que a resposta orienta a consultar as fontes; não registrou a mensagem completa. Isso não comprova o comportamento implantado. Na primeira tentativa, dois testes não iniciaram porque faltavam variáveis de configuração; passaram ao repetir com URL e credenciais fictícias, sem acesso ao provedor.

Pendentes: validar visualmente os detalhes do mapa, pergunta respondível com fontes e pergunta sem evidência; confirmar se conta e encontros fazem parte do roteiro. Em ambiente controlado, simular indisponibilidade do provedor e registrar mensagem visível, tempo e recuperação. Não inferir o comportamento da interface apenas do código: o fluxo documental prevê recuperação sem geração quando o modelo está indisponível.

Reserva a preparar: prints ou vídeo do mapa e busca para a abertura; vídeo ou prints de uma resposta revisada com fontes para o trecho do assistente; se aplicável, gravação de conta/encontros. Pendente de captura e ensaio.

## Custos e desempenho

Não medidos para esta apresentação. O cliente registra tokens reportados por respostas bem-sucedidas em log de nível INFO, mas o JSONL de avaliação não os agrega por pergunta nem registra contagem completa de chamadas HTTP e tentativas. `tentativas_geracao` não deve ser interpretado como total de chamadas faturáveis. Falta confirmar coleta correlacionada, uso de memória, limites reais, tarifas, região e plano antes de estimar custos. Os logs de tentativas com erro podem não conter uso; reconciliar com os medidores do provedor.

O orçamento padrão do fluxo é de até 8 chamadas por consulta, incluindo reserva para retry HTTP; para 18 consultas, 144 é um teto condicional à configuração efetiva. O custo monetário é desconhecido. A rodada e testes com IA dependem de autorização específica após apresentação de estimativa fundamentada.

Para estimar a rodada faltam: modelo e versão reais associados ao nome `deepseek-flash`; fornecedor e tipo de implantação/medidor e região; tarifa efetiva de entrada, saída e eventual cache da assinatura; limites efetivos de chamadas e saída; e tokens de entrada/saída por etapa, inclusive tentativas. Consultar Foundry em Deployments e a calculadora ou Cost Management da assinatura. A [tabela oficial de preços DeepSeek](https://azure.microsoft.com/en-us/pricing/details/ai-foundry-models/deepseek/) mostra unidades por milhão de tokens, mas a consulta não retornou valores numéricos para a oferta específica. Fórmula para cobrança por token: soma dos tokens de entrada, cache e saída por categoria, divididos pela unidade e multiplicados por suas respectivas tarifas; incluir demais medidores aplicáveis. Em capacidade provisionada, usar os medidores contratuais apropriados.

O `.env` local não define a URL nem o nome do deployment Azure; contém uma chave, não inspecionada nem exibida. A configuração local não comprova a configuração remota. O piloto histórico informa `provedor: deepseek`, limite de três chamadas e 500 tokens de saída por chamada; não registra tokens nem custo e não comprova equivalência com Azure. A ausência de Azure CLI impede consultar a assinatura por essa ferramenta neste ambiente.

Informação posterior: a imagem fornecida aponta para a documentação da API direta DeepSeek e o nome `deepseek-flash`. Em 10/12/2026, a [documentação oficial](https://api-docs.deepseek.com/quick_start/pricing/) identifica esse nome na API direta como DeepSeek-V4.1-Flash-1017, com preços por milhão de tokens: entrada sem cache US$ 0,15 fora de pico / US$ 0,30 no pico; entrada em cache US$ 0,003 / US$ 0,006; saída US$ 0,60 / US$ 1,20. Essas tarifas só se aplicam se o deploy realmente usar a API direta e estiver sujeito a esses preços. A imagem não comprova a configuração efetiva do deploy. A integração Azure usa `azure_deepseek` e endpoint Azure, enquanto a configuração padrão usa a API direta; esclarecer a divergência e identificar a versão de código implantada antes de escolher comando ou estimativa. A quantidade de tokens permanece desconhecida.

Estimativa ilustrativa da rodada de 18 perguntas **apenas se a tarifa da API direta se aplicar**. As chamadas e tokens abaixo são hipóteses, não medições nem limites garantidos; incluem todas as chamadas e eventuais tentativas nas médias. Calcula-se sem desconto de cache e sem outros serviços ou impostos:

| Cenário | Chamadas totais supostas | Entrada total suposta | Saída total suposta | Fora de pico | Pico |
|---|---:|---:|---:|---:|---:|
| Baixo | 18 | 36.000 | 5.400 | US$ 0,00864 | US$ 0,01728 |
| Médio | 54 | 162.000 | 27.000 | US$ 0,04050 | US$ 0,08100 |
| Alto | 144 | 576.000 | 288.000 | US$ 0,25920 | US$ 0,51840 |

Os cenários correspondem, respectivamente, a 1/3/8 chamadas por pergunta e 2.000/3.000/4.000 tokens de entrada e 300/500/2.000 de saída por chamada. Não há evidência de que os valores representem o consumo real. O teto de 144 depende de limite de oito chamadas efetivamente configurado; 2.000 tokens de saída é o padrão local por chamada, não configuração confirmada do deploy. O limite de caracteres de entrada não equivale a limite de tokens. Preços do Azure Foundry podem diferir. A inspeção pública do site não revelou o endpoint usado pelo servidor; identificar por acesso ao portal ou pessoa responsável, sem expor chave, e confirmar versão do código e configurações. Não se deve executar a rodada local como se reproduzisse o deploy antes dessas confirmações.

## Monitoramento

Pendente: identificar onde o ambiente grava `dados/registros-agentes`, consultar uma execução, reiniciar o serviço em janela acordada e confirmar que o mesmo registro permanece acessível. A gravação de registros é implementada no fluxo web, mas não equivale a persistência comprovada no deploy.

Alertas propostos para uso real, não confirmados como implantados: indisponibilidade, erros HTTP e do provedor, memória e orçamento. Definir destino, limiares, responsáveis e custo antes de ativá-los.

## Linha de base

- Código local de partida: commit `c75935b`, com alterações locais na métrica de avaliação; deploy ainda não identificado.
- Conjunto: `dados/rag/perguntas/avaliacao.jsonl`, SHA-256 `d8e8086414c61dba6dbca441b5871bb80a11aa00e45394cb42c6cc43267c6f45`.
- Modelo informado: `deepseek-flash`; provedor, versão de modelo, deployment, região e configuração efetiva ainda dependem de confirmação.
- Índice do deploy, identificação do manifesto e hashes das fontes: pendentes. O piloto histórico não registra manifesto de ingestão.
- Registrar versão, configuração sem segredos, índice, fontes, resultados e data no momento da rodada. Repetir a avaliação após mudanças de fontes, modelo, prompt ou configuração de busca/índice.

## Limitações conhecidas

- Ainda não há avaliação com geração das 18 perguntas na configuração do deploy nem revisão humana completa.
- A métrica corrigida é uma aproximação por frase e não comprova apoio factual; no piloto, uma das duas frases permanece sem citação individual.
- A base não garante vagas, horários ou acessibilidade em tempo real.
- Deploy, persistência, custos, desempenho e alertas ainda não foram verificados.
