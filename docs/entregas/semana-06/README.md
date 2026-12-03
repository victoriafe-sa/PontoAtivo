# PontoAtivo — multimodalidade (semana 6)

Verificação local: 01/12/2026, com `gemma4:12b` no Ollama (modelo de visão e de texto).

## O que a entrega faz

O PontoAtivo passa a trabalhar com mais de um tipo de entrada além da pergunta em texto:

| Parte | Entrada | O que acontece | Onde |
|---|---|---|---|
| Imagem + texto | Foto de um cartaz esportivo e uma pergunta | O agente de imagem transcreve o cartaz; a Análise responde citando a transcrição; a Validação revisa antes de publicar | [multimodalidade-imagem-texto](multimodalidade-imagem-texto/README.md) |
| PDF + Markdown | Documentos da base (DOC-003 em PDF, DOC-025 em Markdown) | Extração, normalização, chunks e segmentos pelo mesmo pipeline do RAG | [multimodalidade-pdf-texto](multimodalidade-pdf-texto/README.md) |
| Interface | Aba **Dúvidas** do site | Anexar, arrastar ou colar o cartaz; a tela mostra a leitura, as etapas e a resposta com avisos | [Na interface](multimodalidade-imagem-texto/README.md#na-interface) |

## Fluxo do cartaz

```mermaid
flowchart LR
    U[Imagem + pergunta] --> P[Checagem: tipo, tamanho, pixels, EXIF removido]
    P --> I[Agente de imagem: transcrição e campos]
    I -->|ilegível| AB[Abstenção: pede imagem melhor]
    I -->|transcrição I1| A[Análise: regras gerais + regra do cartaz]
    A --> V[Validação: regras e modelo]
    V -->|reprovada: 1 correção| A
    V -->|aprovada| R[Resposta com citações de I1 e avisos]
    V -->|reprovada de novo| F[Falha de validação: nada é publicado]
```

A transcrição entra no fluxo como a fonte `I1`. Ela não é uma fonte oficial: a resposta sempre traz o aviso de que pode haver erro de leitura e de que datas e vagas precisam ser confirmadas com a organização.

## Demonstração com o modelo real

Comando oficial (o mesmo do README do cartaz), executado em 01/12/2026:

```bash
python -m pontoativo_rag.agentes.multimodal \
  docs/entregas/semana-06/multimodalidade-imagem-texto/cartaz-teste.png \
  "Quais atividades acontecem pela manhã e onde?" --modelo-imagem gemma4:12b
```

| # | Imagem e pergunta | Resultado | Registro |
|---|---|---|---|
| 1 | Cartaz de teste · "Quais atividades acontecem pela manhã e onde?" | Aprovada: "Futsal: sábado, 9h na Quadra Exemplo, Brasília, em 12/12/2026", com três passagens literais (atividade, local e data) | [demo-1-manha.json](multimodalidade-imagem-texto/resultados/demo-1-manha.json) |
| 2 | Cartaz de teste · "Quanto custa participar?" | Aprovada como **lacuna**: o cartaz não informa o valor; não conclui que é grátis | [demo-2-preco.json](multimodalidade-imagem-texto/resultados/demo-2-preco.json) |
| 3 | [Imagem em branco](multimodalidade-imagem-texto/imagem-vazia.png) · mesma pergunta da 1 | **Abstenção**: "Não consegui ler o cartaz. Envie uma imagem mais nítida." O agente de texto nem é chamado | [demo-3-imagem-vazia.json](multimodalidade-imagem-texto/resultados/demo-3-imagem-vazia.json) |

Tempo por consulta nesta máquina: de 28 s (imagem em branco) a cerca de 4 min (pergunta 1 com uma correção e outro processo usando o Ollama ao mesmo tempo).

A parte de PDF e Markdown foi executada de novo com `demonstrar_pdf_texto.py` e reproduziu os mesmos números e arquivos: 2 fontes, 22 chunks e 43 segmentos.

## Problema encontrado e corrigido nesta verificação

Na primeira execução real, a pergunta 1 terminava em **falha de validação**. O registro de cada chamada mostrou:

1. A leitura do cartaz estava correta (futsal sábado 9h, vôlei 15h, Quadra Exemplo, data 12/12/2026).
2. A Análise respondia "Futsal às 9h na Quadra Exemplo", sem o dia e sem a data.
3. A Validação reprovava; a correção acrescentava "sábado", mas ainda sem a data, e a segunda revisão reprovava por temporalidade (o texto sugeria um evento de todo sábado).

A Validação estava certa. O motivo era que, no cartaz, a linha `Data: 12/12/2026` fica longe das atividades, e o modelo não ligava uma coisa à outra. A correção (em [`multimodal.py`](../../../src/pontoativo_rag/agentes/multimodal.py)) dá à Análise uma regra própria para cartazes: data, período e local gerais valem para todas as atividades, e cada linha usada vira uma evidência separada. O fluxo dos documentos não muda. O teste [`test_imagem.py`](../../../tests/pontoativo_rag/agentes/test_imagem.py) confere que a regra chega à Análise e não à Validação.

Depois da correção, a pergunta 1 foi aprovada nas 4 execuções feitas (a da tabela e mais 3), sempre com a mesma resposta. Nas execuções registradas chamada a chamada, a aprovação veio depois da rodada de correção: a primeira versão ainda é reprovada por detalhes de redação, e a segunda passa. Quatro execuções mostram que o caso deixou de falhar, mas não são uma medida de taxa de acerto.

**Atualização (issue #32):** a [verificação de confiabilidade](validacao-imagem-texto/README.md) repetiu este e outros 24 casos em 7 rodadas. Somando tudo, a pergunta 1 foi aprovada em 8 de 12 execuções: nas rodadas 3 a 5, o revisor reprovou a mesma resposta correta pedindo uma ressalva de "data programada"; depois do ajuste do revisor (rodada 6), ela voltou a ser publicada. Depois do ajuste, as 6 consultas medidas foram respondidas, incluindo um cartaz novo com acentos. Nenhuma informação inventada foi publicada em 61 consultas. O relatório traz a matriz completa, as limitações e as mudanças sugeridas.

## Limites

- Uma demonstração aprovada comprova os casos executados, não a acurácia visual em qualquer cartaz. Faltam cartazes reais, fontes pequenas, desfoque, corte e acentos (o cartaz de teste é sintético e sem acentos).
- A mesma família de modelo faz a Análise e a Validação; a revisão não é uma verificação independente.
- A Validação confere a transcrição, não os pixels: um erro de leitura plausível pode passar.
- O fluxo não lê vídeo, áudio nem PDF escaneado (sem OCR) e não certifica acessibilidade pela imagem.
- A lista completa de limites e mitigações está no [README do cartaz](multimodalidade-imagem-texto/README.md#limitações-e-mitigação).

## Testes automáticos

```bash
python -m pytest -q
```

446 testes e 10 subtestes aprovados (Python 3.11.16, Pillow 12.3.0). Os testes usam modelos simulados: verificam contratos, limites da imagem, abstenção e bloqueio de citações inventadas, mas não medem a qualidade do modelo real.

## Para a apresentação

1. Abrir a aba **Dúvidas**, anexar `cartaz-teste.png` e fazer as perguntas 1 e 2; mostrar "O que li no cartaz", as etapas e os avisos.
2. Anexar `imagem-vazia.png` para mostrar a abstenção.
3. Mostrar a tabela acima e os registros em `resultados/`.
4. Comentar o problema da data e como a Validação impediu a publicação de uma resposta incompleta.
