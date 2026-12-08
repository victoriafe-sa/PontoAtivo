# Verificações das issues #53, #54 e #55

Em 6 de dezembro de 2026, as verificações locais usaram a branch
`codex/verificar-issues-53-55`, criada a partir de
`89318db13f330e1cea63f25dd7eb3f69ea5c0320`. Esse hash identifica a base do
trabalho. A versão final da entrega ainda precisa ser fixada.

## #53 — Ambiente, logs e consulta documental

O `.venv` foi recriado com Python 3.12.14 no Windows. A sequência abaixo
terminou com 538 testes aprovados, um ignorado por falta da dependência
opcional `pywebpush` e cinco de integração fora da seleção.

```powershell
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pip check
.venv/Scripts/python.exe -X utf8 -m pytest -q -m "not integration"
.venv/Scripts/python.exe -m ruff check src tests
.venv/Scripts/python.exe -m mypy
```

O servidor iniciou na porta 8776 e gravou o registro de uma consulta
documental que recebeu HTTP 503 enquanto o índice estava em construção.
O arquivo local foi `dados/registros-agentes/8c02dfc8860b482b862e33579208bd50.json`.
A ingestão do Chroma concluiu depois dessa tentativa, com 1.455 vetores
e zero documentos com erro. A consulta documental completa e a
conferência das citações ainda dependem da configuração da chave Gemini.

## #54 — Navegador, cartaz e coordenador

A aba Dúvidas abriu no navegador. A checagem de sintaxe passou nos nove
arquivos JavaScript do site, e `node tests/javascript/chat.mjs` passou.
A sessão do navegador expirou durante o envio da imagem. A repetição
pela API usou o cartaz fictício da semana 6.

O Gemma 4 12B extraiu futsal às 9h, vôlei às 15h, Quadra Exemplo e
12/12/2026. A releitura visual aprovou a extração. O primeiro parecer de
validação reprovou a resposta, e o fluxo terminou em `falha_validacao`
quando esgotou o orçamento de 180 segundos. A resposta incluiu o aviso
sobre as limitações da fonte `I1`.

- Eventos da API em `dados/tmp/issues-53-55-cartaz.ndjson`.
- Registro da execução em `dados/registros-agentes/5abe2eb4c61c4bf5a41876f3d1b4cfe2.json`.

A aceitação ainda depende do cartaz real pela interface, do console,
da avaliação com geração via `--fluxo agentes` e do pacote no Teams.

## #55 — Reprodução e pacote final

O ambiente local foi recriado na cópia de trabalho existente. Ainda
faltam a reprodução a partir de um clone limpo da versão final, a
associação das respostas aos respectivos registros e a conferência dos
arquivos pelo canal 4_Second Challenge no Teams.
