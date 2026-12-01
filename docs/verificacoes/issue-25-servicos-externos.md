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

## Pendências registradas em 26/11 (resolvidas em 01/12)

- A issue ainda não deve ser encerrada: executar as duas rotas reais com chave válida e conferir desenho, distância, instruções e mensagens de falha na interface.
- Inconsistência visual observada: “UV 8 (alto)”. `describeWeather` arredonda o número, mas a categoria usa o valor original abaixo de 8. Ajustar a apresentação para não cruzar visualmente o limite da faixa.
- A interface omite silenciosamente previsão/feriados quando a consulta falha. Além disso, memoriza essas falhas em `weatherByKey`/`holidaysByYear` até recarregar a página. A recuperação do backend foi testada; a recuperação visual após indisponibilidade precisa ser melhorada/verificada.
- Servidor pede 16 dias de previsão; interface limita a 15 dias; qualidade do ar cobre 5 dias. A falta de ar depois desse horizonte é esperada.
- Testes HTTP simulados não equivalem a conferência visual de todos os erros. Não foi simulada uma queda real dos fornecedores durante a navegação.


## Conclusão — 01/12/2026

Base da nova verificação: `2cdbf32`, com os ajustes desta conclusão.
Os itens pendentes acima foram reavaliados; os resultados de 26/11 ficam
preservados como histórico, não como bloqueios atuais.

- **APIs reais: 5 testes aprovados, nenhum pulado.** BrasilAPI (2026/2027),
  Open-Meteo (previsão, UV, ar e data fora do alcance), ORS a pé e cadeira de rodas.
  Os testes de rota também verificam duração, coordenadas e instruções não vazias.
- **Regressão: 151 testes aprovados** nos arquivos `test_servicos_externos.py`,
  `test_web.py`, `test_web_encontros.py` e `test_encontros.py`.
- **Rotas na interface:** origem fixa de teste (-15.8, -47.9), destino Parque da
  Cidade (-15.799848, -47.907009). As duas consultas reais desenharam a linha,
  mostraram distância de 1,4 km e instruções em português; estimativas de 17 min
  a pé e 18 min para cadeira de rodas. Valores sujeitos a mudanças do fornecedor.
- **Falha de rota na interface:** resposta 503 simulada exibiu “O serviço de
  rotas não respondeu agora. Tente novamente mais tarde.”, mantendo o mapa e
  os encontros disponíveis. Os erros 401/403/429 continuam cobertos na camada
  de serviço pelos testes simulados; não foi esgotada a quota real.
- **Recuperação na interface:** falhas simuladas de clima e feriados exibem
  avisos explícitos. Depois de restaurar o transporte e clicar em Atualizar,
  os avisos desapareceram e a previsão real voltou sem recarregar a página:
  28 °C, UV 4,8 (moderado), ar bom no encontro de 02/12 às 09:38.
- **UV:** a descrição já preserva casas decimais; não arredonda 7,9 para 8
  enquanto mantém a categoria “alto”.

### Ambiente e limites da conclusão

Python 3.13.18; ambiente temporário `/private/tmp/pontoativo-issue25-dec01`,
com dependências existentes de `.venv/lib/python3.13/site-packages` para a
regressão. O ambiente `.venv` do projeto não foi modificado.
A interface foi conferida no Chrome em servidor isolado na porta 8876, com
banco `/private/tmp/issue25-ui.sqlite3` e um encontro fictício. O adaptador de
localização fixa e falhas ficou em `/private/tmp/issue25-ui.py`, fora do site.
Nenhuma localização pessoal foi consultada. A chave ORS ficou no servidor.

Os testes verificam a integração e o desenho da rota; não certificam condições
físicas de calçadas e rampas. Permissão e precisão do GPS real não foram
reavaliadas. Permanecem os horizontes distintos de previsão (15 dias na
interface, 16 solicitados pelo servidor e 5 para qualidade do ar).
