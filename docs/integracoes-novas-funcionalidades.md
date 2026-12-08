# Integrações de novas funcionalidades

> As opções de modelo atuais, com o DeepSeek, estão em [modelos de IA](modelos.md). O texto
> abaixo é o registro histórico das escolhas.

**Atualização da issue 51 (03/12/2026).** A análise e a validação de texto na aba Dúvidas usam Gemini 3.5 Flash-Lite. Configure `GEMINI_API_KEY` no servidor e reinicie a aplicação. O limite padrão é de três chamadas simultâneas por processo, ajustável por `PONTOATIVO_DUVIDAS_SIMULTANEAS`. A comparação anterior com Groq e Ollama está registrada abaixo como histórico.

Implementação de 01/12/2026. O modo padrão usa Ollama. A API e o túnel ficam
disponíveis por configuração.

## Modelo: começar pelas opções gratuitas

1. **Ollama / Gemma já configurado:** primeira opção para desenvolvimento e dados
   pessoais. Sem cobrança por token, mas depende da memória, energia e velocidade
   do computador. Não foi medida a latência nesta implementação.
2. **Groq / `openai/gpt-oss-120b`, plano Free:** primeira API a experimentar. Mantém
   a busca E5/Chroma local e envia apenas o texto da pergunta e os trechos necessários
   à análise/validação. Não inclui cadastro, gênero ou lista de participantes.
   Dados pessoais que alguém escrever na pergunta ainda serão enviados.
3. **Gemini Free:** alternativa a avaliar posteriormente; não foi implementado um
   cliente Gemini. A política gratuita permite uso de conteúdo para melhoria dos
   produtos; por isso não é a primeira recomendação para perguntas pessoais.
4. **OpenAI / `gpt-6-luna`:** alternativa paga, explicitamente opcional.

A documentação da Groq consultada informa 30 requisições/minuto, 1.000/dia,
8.000 tokens/minuto e 200.000/dia para GPT-OSS 120B no plano gratuito. Análise,
validação e correções consomem chamadas separadas: 1.000 chamadas não equivalem
necessariamente a 1.000 perguntas. Confira a cota efetiva na conta. Em HTTP 429,
o cliente repete uma vez se o `Retry-After` couber no prazo, até 30 segundos.
Se a geração continuar indisponível, o app mostra os trechos recuperados.

Para usar o plano gratuito, crie uma chave no painel da Groq e coloque **somente
no `.env` local**, nunca no Git ou no navegador:

```dotenv
PONTOATIVO_LLM_PROVIDER=groq
PONTOATIVO_LLM_API_URL=
PONTOATIVO_LLM_API_MODEL=
PONTOATIVO_LLM_API_KEY=cole_sua_chave_localmente
PONTOATIVO_LLM_API_TIMEOUT=45
PONTOATIVO_LLM_API_MAX_TOKENS=2000
```

Os campos vazios escolhem a URL e o modelo do provedor. Reinicie o servidor.
Para voltar ao modo local, use `PONTOATIVO_LLM_PROVIDER=ollama`.
A classificação do mapa e leitura de imagens permanecem no Ollama.
A autenticação, a análise e a validação de uma fonte sintética foram confirmadas
com a API real. Uma pergunta longa do catálogo encontrou falhas de citação
literal e o limite de tokens do plano gratuito. A cobertura e a latência no
catálogo ainda precisam de avaliação com um conjunto de perguntas.

Fontes consultadas em 01/12/2026:
- [Groq: limites](https://console.groq.com/docs/rate-limits)
- [Groq: respostas estruturadas](https://console.groq.com/docs/structured-outputs)
- [Groq: tratamento dos dados](https://console.groq.com/docs/your-data)
- [Gemini: plano gratuito e tratamento de conteúdo](https://ai.google.dev/gemini-api/docs/pricing)
- [OpenAI: GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)

Compare os modelos com as mesmas perguntas de `dados/rag/perguntas`, medindo
latência, citações corretas, abstenção, respostas sem apoio e consumo de cota.
A escolha por custo não substitui essa avaliação.

### Amostra com a Groq ao vivo (01/12/2026)

Amostra do gabarito `dados/rag/perguntas/avaliacao.jsonl`, com o fluxo de agentes,
GPT-OSS 120B, dois trechos iniciais e chamadas espaçadas em 22 segundos para reduzir
pressão na cota gratuita. A coluna de tempo inclui espera, recuperação e revisões.

| Pergunta | Resultado | Tempo total |
|---|---|---:|
| Q03 · Equipamentos do COP de Samambaia | Resposta com o documento esperado (DOC-005) | 31,56 s |
| Q04 · Investimento da Novacap em PECs | Resposta com o documento esperado (DOC-009) | 88,60 s |
| Q05 · Acessibilidade no PEC de Ceilândia | Recuperação sem geração | 45,20 s |
| Q06 · Faltas graves nos COPs | Resposta com o documento esperado (DOC-003) | 86,23 s |
| Q14 · Pergunta sem resposta no acervo | Abstenção esperada | 0,14 s |
| Q02 · Modalidades do COP Setor O | Resposta com o documento esperado (DOC-004) | 32,55 s |
| Q07 · Horário das aulas nos COPs | Recuperação sem geração | 88,72 s |
| Q08 · Decreto sobre acessibilidade em instalações esportivas | Resposta com o documento esperado (DOC-013) | 109,27 s |
| Q10 · Programa Semear | Recuperação sem geração | 44,94 s |
| Q15 · Pergunta sem resposta no acervo | Abstenção esperada | 0,17 s |

A presença de uma fonte do gabarito é uma medida de cobertura das referências.
Ela não mede a correção de todas as afirmações. A opção gratuita passou em cinco
das oito perguntas respondíveis (62,5%) e se absteve corretamente nas duas sem
resposta. A mediana para as perguntas respondíveis ficou em 65,72 s, incluindo
o espaçamento. A amostra ainda não sustenta uma troca geral de provedor ou uma
estimativa de latência sem espaçamento.

A comparação da issue #51 usou os mesmos trechos em três perguntas.
O GPT-OSS passou na validação em dois casos e o Gemma 4 12B em um.
A decisão para a configuração avaliada foi manter o Gemma no Mapa
e o GPT-OSS em Dúvidas. Consulte os tempos, os erros de cota e os
registros da execução no [relatório da issue #51](../experimentos/comparacao-modelos/issue-51.md).

## Mapa, piscinas e encontros

- **Segurança:** o mapa tem dois indicadores anuais. A camada geral usa registros
  da SSP-DF e população do IPEDF. A camada separada de violência doméstica e
  familiar usa as 23.066 ocorrências por RA da tabela 1 do relatório SSP-DF
  001/2026, no recorte da Lei Maria da Penha. As contagens são absolutas e não
  medem risco em ruas, parques ou encontros. Cinza indica que a fonte não publica
  dado separado para a região. Limites atuais podem diferir dos limites estatísticos.
  A camada de importunação sexual usa 1.097 ocorrências de 2025 da tabela 1 do
  [relatório SSP-DF 007/2026](https://www.ssp.df.gov.br/documents/d/ssp/rac-007_2026-crimes-contra-a-dignidade-sexual-no-df_importunacao-sexual_ano-2025-e-ultimos-anos).
  O perfil de vítimas é agregado para todo o DF. A fonte não cruza sexo da vítima,
  ocorrências em vias públicas e RA, nem identifica o entorno de instalações esportivas.
- **Piscinas:** 14 cadastros vinculados: 11 COPs, Clube Naval, AABB e Minas Brasília.
  Os clubes originais continuam na categoria clube; regras de acesso e cobrança
  são preservadas. Clubes sem coordenadas verificadas ficam sem pino. Os pinos dos
  COPs indicam o centro, não a entrada da piscina. Nenhuma condição de acessibilidade
  do centro é automaticamente atribuída à piscina. Fonte, data e consulta ficam
  em `curadoria/data/curadoria/piscinas.json` e `fontes.json`.
- **Clima:** nascer/pôr do sol do dia do encontro em Brasília via Open-Meteo;
  mantém aviso aproximado por hora fixa se a informação solar estiver ausente.
  Cache de previsão no servidor por 30 minutos e renovação do cache do navegador.
- **Mudança de previsão:** com o servidor ligado, uma rotina consulta encontros
  futuros a cada 30 minutos e registra quando chuva, UV ou temperatura cruzam os
  limiares dos avisos. Quem participava naquele momento vê a mudança na agenda
  mesmo depois de fechar e reabrir o site. Com Web Push configurado e autorizado
  pela pessoa, o navegador também pode mostrar uma notificação genérica.
- **Funcionamento:** horários regulares publicados pelo Brasília Ambiental para
  19 parques são comparados com o início do encontro em horário de Brasília.
  Quando há mais de um acesso, o horário principal e as exceções aparecem juntos.
  O formulário avisa antes da publicação se o início estiver fora do horário.
  Os horários podem mudar em feriados e por manutenção. Para locais sem dados,
  o cartão orienta a confirmar diretamente.
- **Gênero:** permanecem as regras de público e os alertas sem expor contagens por
  gênero; a autodeclaração não equivale a identidade verificada.

Fonte das piscinas dos COPs: [Agência Brasília, 01/01/2023](https://www.agenciabrasilia.df.gov.br/w/piscinas-novas-e-aquecedores-para-11-centros-olimpicos-do-df).
O texto exclui Sobradinho. Não é confirmação de funcionamento atual.

## Notificações de clima no navegador

Instale o extra `push` e gere uma chave VAPID persistente fora da pasta `site`.
Por exemplo, para executar a partir da raiz do projeto:

```sh
.venv/bin/python -m pip install -e '.[push]'
mkdir -p dados/rag/gerado
(umask 077; openssl ecparam -name prime256v1 -genkey -noout > dados/rag/gerado/push-clima-local.pem)
```

No `.env`, use `PONTOATIVO_PUSH_CHAVE_PEM=dados/rag/gerado/push-clima-local.pem` e
informe o contato público de operação em `PONTOATIVO_PUSH_CONTATO`, no formato
`mailto:` ou HTTPS. Reinicie o servidor. Em **Encontros**, entre na conta e clique
em **Ativar avisos no navegador**. O recurso requer HTTPS ou localhost, suporte a
Web Push e permissão do navegador. Cada inscrição pertence à conta. A mensagem
mostra apenas que a previsão mudou, e a agenda mantém o aviso salvo.

Em 01/12/2026, a entrega foi testada no Chrome com uma conta temporária e uma
mudança de previsão simulada. O provedor Web Push respondeu HTTP 201, e o service
worker confirmou que `showNotification` terminou depois de fechar a aba. A
consulta de previsão ao vivo foi testada separadamente. O Open-Meteo respondeu
HTTP 503 por sobrecarga, inclusive para uma consulta de temperatura de um dia.

## Paradas de ônibus

O mapa usa o GeoJSON público WFS `semob:ponto_parada_v2025`, consultado em
01/12/2026, com carga informada pela Semob-DF de 23/03/2026. São 6.687 registros
ativos na resposta oficial e 3.897 locais associados a uma parada em até 3 km.
A distância é em linha reta. O importador usa a geometria publicada e preserva
registros distintos mesmo quando compartilham um código de parada.

O script `scripts/importar_paradas_semob.py /caminho/paradas.geojson` atualiza o
catálogo a partir de uma cópia completa da camada. A URL WFS consta no script e
em `site/data/paradas-proximas.json`. O importador GTFS continua disponível para
feeds com data e origem comprovadas.

## Demonstração por SSH reverso

A opção gratuita mais simples para experimentar é
[localhost.run](https://localhost.run/docs). Em um terminal:

```sh
ssh -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -R 80:localhost:8766 localhost.run
```

Copie a **URL HTTPS** apresentada. Em outro terminal, na raiz do projeto:

```sh
PONTOATIVO_PUBLIC_ORIGIN=https://URL-EXATA-DO-TUNEL \
PONTOATIVO_PROXY_CONFIAVEL=1 \
PONTOATIVO_ENCONTROS_DB=/tmp/pontoativo-demonstracao.sqlite3 \
.venv/bin/python -m pontoativo_rag.web
```

A origem pública precisa ser HTTPS, sem caminho, consulta ou credenciais. Use um
banco de demonstração separado: o túnel publica a aplicação, inclusive cadastro e
participação em encontros. Acesso de administrador local fica desativado atrás do
proxy. Confirme que o serviço usado sobrescreve `X-Forwarded-For`. Encerre o SSH
para tirar o endereço do ar.

Em 01/12/2026, a demonstração foi validada de ponta a ponta pelo localhost.run
com um banco temporário e sem chaves reais de API. A página e a API responderam
por HTTPS, o cadastro de teste emitiu um cookie `Secure`, `HttpOnly` e
`SameSite=Strict`, e as requisições de origem inválida e de acesso administrativo
receberam HTTP 403. O túnel e o servidor foram encerrados. A URL deixou de
servir a aplicação, retornando HTTP 502 após o encerramento.

## Rastreabilidade

A ingestão grava `dados/rag/gerado/manifesto.json`: ID/hash, data UTC, hash do
catálogo, modelo de embeddings, coleção, configuração do chunking, modelo de
geração configurado e número de vetores/erros. Respostas web, registros de
consultas e avaliações incluem `provenance`. Índices antigos sem manifesto ficam
com `ingestao: null` até executar uma nova ingestão.

O identificador de modelo é o configurado. Um alias remoto ou tag mutável do
Ollama não garante pesos imutáveis; fixe um snapshot/digest quando disponível.
O manifesto não contém chave ou URL com credenciais. Trocar o modelo de geração
não exige reindexar. Trocar embeddings exige coleção compatível e nova ingestão.

A tag Git local `entrega-novas-funcionalidades` identifica o commit desta entrega.
