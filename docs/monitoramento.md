# Painel de monitoramento (Grafana)

O painel mostra se o site está no ar, quantas perguntas recebeu, onde as respostas
demoram e o que os documentos não souberam responder. É opcional: sem ele, o
PontoAtivo funciona igual.

```text
PontoAtivo (porta 9464) → Prometheus (guarda os números) → Grafana (porta 3000)
```

## Como usar

É preciso ter o Docker Desktop aberto. Os comandos são na pasta do projeto.

1. Inicie o PontoAtivo com as métricas ligadas (ou ponha a variável no `.env`):

   ```bash
   PYTHONPATH=src PONTOATIVO_METRICAS_PORTA=9464 python -m pontoativo_rag.web
   ```

2. Em outra aba, abra o painel:

   ```bash
   docker compose -f monitoramento/docker-compose.yml up -d
   ```

3. Acesse <http://localhost:3000>. Não pede senha.

Para desligar (os dados dos últimos 15 dias ficam guardados):

```bash
docker compose -f monitoramento/docker-compose.yml down
```

## Privacidade e segurança

- Só números são guardados: nunca o texto das perguntas, IPs, contas ou localização.
- As métricas e o painel ficam só neste computador (`127.0.0.1`). O Cloudflare Tunnel
  publica apenas a porta do site, então não os expõe.
- O painel é somente leitura. Para mudar um gráfico, edite
  `monitoramento/grafana/paineis/pontoativo.json`.

## Limites

- Os números são estimados pelo Prometheus a cada 5 segundos e arredondados no painel;
  com poucos acessos, podem diferir um pouco do real.
- Funciona com o Docker Desktop (Mac e Windows). No Linux, o contêiner não alcança o
  `127.0.0.1` do computador sem ajuste.
- Não serve para o Azure App Service; lá, use o Application Insights.

## Com o site no Docker

As métricas só são abertas em `127.0.0.1`. Se o próprio PontoAtivo estiver em um
container, o Prometheus não as alcança: para usar o painel, rode o site pelo Python.
