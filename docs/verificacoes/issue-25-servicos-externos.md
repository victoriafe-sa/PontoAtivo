# Verificação da issue #25 — serviços externos

Data: 26/11/2026 (America/Sao_Paulo). Base: `main`, commit `8d27357`.
Issue: https://github.com/victoriafe-sa/PontoAtivo/issues/25

## Ambiente e método

Python 3.13.18 em ambiente temporário, pytest 9.2.0 e httpx 0.28.1.
O `.venv` anterior apontava para um interpretador temporário inexistente; não foi alterado.
Servidor local na porta 8875, banco SQLite separado em `/private/tmp/pontoativo-issue25.sqlite3`.
Os três encontros de teste foram criados somente nesse banco.
Nenhuma chave ORS estava configurada. Nenhum teste utilizou localização pessoal.

## Resultados

| Requisito | Evidência / resultado |
|---|---|
| Feriados do ano atual e próximo | BrasilAPI real: 2026 e 2027 retornaram 15 registros cada após inclusão do feriado distrital; Natal presente. Testes reais aprovados. |
| Aviso de feriado no encontro | Interface: encontro em 30/11/2026 exibiu “Dia do Evangélico (feriado distrital)” e orientação para confirmar abertura. |
| Ano inválido | Testes unitário e HTTP cobrem ano fora do intervalo e texto inválido; erro 400. |
| Previsão, UV e ar | Open-Meteo real e interface aprovados. Encontro de 30/11 às 14h mostrou 30 °C, 38% de chuva, UV e ar moderado. Valores são uma fotografia da consulta, não previsão permanente. |
| Data fora do alcance | Consulta real para +20 dias retornou `disponivel: false`. Encontro de 20/12 permaneceu na interface sem previsão. |
| Coordenadas inválidas | Testes cobrem ponto fora do DF, NaN e infinito; rejeição 400. |
| Rotas a pé e cadeira de rodas | Transporte/perfis e retorno cobertos com respostas simuladas. Dois testes reais preparados, mas pulados por ausência de chave. |
| Rotas sem chave | HTTP retorna `rotas: false` e erro 503 na tentativa de rota. Balão do Parque da Cidade não mostrou os botões ORS; links Google Maps e Waze continuam disponíveis. |
| Chave inválida / limite | HTTP 401, 403 e 429 simulados na camada de serviço resultam em mensagem amigável e erro 503, sem expor chave. Não foi provocado limite real nem validada essa mensagem visualmente. |
| Serviço fora do ar | Simulações de HTTP 500/503, timeout, erro de rede e JSON inválido; falha de feriados não impede consultas HTTP seguintes. Qualidade do ar indisponível preserva previsão. |
| Cache | Reuso de clima e feriados; expiração de feriados e rotas; falha de feriados permite nova tentativa. |
| Testes de integração opcionais | Novo arquivo usa `pytest.mark.integration`, compatível com a exclusão já usada no CI. Falhas reais não são convertidas em skips; apenas a falta de chave ORS pula rotas. |

## Execução reproduzível

Com ambiente do projeto instalado e Python 3.11–3.13:

```bash
PYTHONPATH=src python -m pytest tests/pontoativo_rag/test_servicos_externos.py -q
PYTHONPATH=src python -m pytest tests/pontoativo_rag/test_servicos_externos_integration.py -q -m integration
```

Resultados: **32 testes simulados aprovados; 3 testes reais aprovados; 2 testes
reais de rotas pulados por ausência de `PONTOATIVO_ORS_API_KEY`**.
A regressão de `test_web.py`, `test_web_encontros.py` e `test_encontros.py`
também passou: **119 testes**.

## Pendências e limitações

- A issue ainda não deve ser encerrada: executar as duas rotas reais com chave válida e conferir desenho, distância, instruções e mensagens de falha na interface.
- Inconsistência visual observada: “UV 8 (alto)”. `describeWeather` arredonda o número, mas a categoria usa o valor original abaixo de 8. Ajustar a apresentação para não cruzar visualmente o limite da faixa.
- A interface omite silenciosamente previsão/feriados quando a consulta falha. Além disso, memoriza essas falhas em `weatherByKey`/`holidaysByYear` até recarregar a página. A recuperação do backend foi testada; a recuperação visual após indisponibilidade precisa ser melhorada/verificada.
- Servidor pede 16 dias de previsão; interface limita a 15 dias; qualidade do ar cobre 5 dias. A falta de ar depois desse horizonte é esperada.
- Testes HTTP simulados não equivalem a conferência visual de todos os erros. Não foi simulada uma queda real dos fornecedores durante a navegação.
