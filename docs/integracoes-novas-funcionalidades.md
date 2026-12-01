# Integrações de novas funcionalidades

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
necessariamente a 1.000 perguntas. Confira a cota efetiva na conta. HTTP 429 ou
falha de API retorna o diagnóstico com fontes, sem migrar para um serviço pago.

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
Não foram feitas chamadas reais à API nem comparações de qualidade por falta de chave.

Fontes consultadas em 01/12/2026:
- [Groq: limites](https://console.groq.com/docs/rate-limits)
- [Groq: respostas estruturadas](https://console.groq.com/docs/structured-outputs)
- [Groq: tratamento dos dados](https://console.groq.com/docs/your-data)
- [Gemini: plano gratuito e tratamento de conteúdo](https://ai.google.dev/gemini-api/docs/pricing)
- [OpenAI: GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)

Compare os modelos com as mesmas perguntas de `dados/rag/perguntas`, medindo
latência, citações corretas, abstenção, respostas sem apoio e consumo de cota.
A escolha por custo não substitui essa avaliação.

## Mapa, piscinas e encontros

- **Segurança:** camada opcional com 37 polígonos oficiais, 33 RAs com indicador e
  quatro sem dado comparável. SSP-DF 2025 e população IPEDF. Cinza significa ausência
  de dado; azul não significa segurança. Não há recorte por mulheres. Limites atuais
  podem diferir dos limites usados nas estatísticas. O script
  `scripts/gerar_camada_seguranca.py` reproduz a junção com um GeoJSON oficial.
- **Piscinas:** 14 cadastros vinculados: 11 COPs, Clube Naval, AABB e Minas Brasília.
  Os clubes originais continuam na categoria clube; regras de acesso e cobrança
  são preservadas. Clubes sem coordenadas verificadas ficam sem pino. Os pinos dos
  COPs indicam o centro, não a entrada da piscina. Nenhuma condição de acessibilidade
  do centro é automaticamente atribuída à piscina. Fonte, data e consulta ficam
  em `curadoria/data/curadoria/piscinas.json` e `fontes.json`.
- **Clima:** nascer/pôr do sol do dia do encontro em Brasília via Open-Meteo;
  mantém aviso aproximado por hora fixa se a informação solar estiver ausente.
  Cache de previsão no servidor por 30 minutos e renovação do cache do navegador.
- **Mudança de previsão:** participante recebe aviso no cartão quando os alertas
  climáticos mudam durante a sessão aberta. Não há e-mail/push, execução com a
  página fechada ou histórico persistente entre sessões. Só cartões consultados
  nessa sessão podem ser comparados.
- **Funcionamento:** aviso para confirmar abertura; se o cadastro trouxer `hor`,
  apresenta esse texto. Ainda não há horários estruturados suficientes para afirmar
  automaticamente que um local estará aberto ou fechado.
- **Gênero:** permanecem as regras de público e os alertas sem expor contagens por
  gênero; a autodeclaração não equivale a identidade verificada.

Fonte das piscinas dos COPs: [Agência Brasília, 01/01/2023](https://www.agenciabrasilia.df.gov.br/w/piscinas-novas-e-aquecedores-para-11-centros-olimpicos-do-df).
O texto exclui Sobradinho. Não é confirmação de funcionamento atual.

## Paradas de ônibus

Não foi confirmado um GTFS oficial atualizado disponível para download. O mapa
mostra um link ao DF no Ponto e informa que a parada próxima não está confirmada.
Não há pontos fictícios. O importador está pronto para um ZIP GTFS validado:

```sh
python3 scripts/importar_paradas_gtfs.py /caminho/feed.zip \
  --fonte https://endereco-oficial-do-feed \
  --data-fonte AAAA-MM-DD --consultado-em AAAA-MM-DD
```

Importa `stops.txt` (UTF-8, inclusive BOM), valida campos, exclui estações agregadas
`location_type != 0`, coordenadas fora do DF e IDs duplicados. Associa a parada
mais próxima em até 3 km, em linha reta; não informa tempo de caminhada, rota
acessível, linhas ou horários. A saída `site/data/paradas-proximas.json` é lida pelo
mapa. Fonte e datas são obrigatórias; o atual arquivo vazio declara indisponibilidade.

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
para tirar o endereço do ar. O túnel não foi iniciado nesta entrega.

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
