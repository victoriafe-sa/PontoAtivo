# Atualização de 03/12/2026: respostas oficiais via Lei de Acesso à Informação

**Feita por:** Pedro · **Branch:** `dados/despachos-lai-nov2026`

---

## Resumo em 1 minuto

- Chegaram **3 respostas oficiais** (Secretaria de Esporte e Brasília Ambiental) a pedidos feitos pela Lei de Acesso à Informação (LAI), de novembro de 2026.
- Elas viraram **3 fontes novas do assistente das Dúvidas** (DOC-026, DOC-027 e DOC-028). A base passou de **25 para 28 documentos**.
- Agora o assistente responde, citando a fonte oficial, sobre o **Parque da Cidade** (equipamentos e horário das quadras), os **6 estádios** da Secretaria (inclusive o Defelê, que não existia no sistema) e o **funcionamento atualizado dos Centros Olímpicos**.
- **Conferimos os locais do mapa** contra os documentos: os 12 Centros Olímpicos estão certos. Havia **3 locais fora do mapa** e **3 com diferenças** (detalhes na [seção 5](#5-os-locais-do-mapa-estão-certos)).
- **O mapa foi corrigido** ([seção 6](#6-correção-do-mapa)): entraram o **Estádio JK** e o **Pavilhão de Exposições** (com pino) e o **Estádio Defelê** (com endereço, ainda sem pino); Rorizão, Augustinho Lima e Ginásio de Samambaia passaram a usar o endereço oficial. O mapa foi de 3.912 para **3.915 locais**.

---

## 1. O que chegou

| Documento | Órgão | Data | Pedido LAI | O que traz |
|---|---|---|---|---|
| Despacho SEL/SUBCOP (SEI 219757591) | Secretaria de Esporte e Lazer, Subsecretaria dos Centros Olímpicos | 12/11/2026 | 26.880 | Horários, gratuidade, inscrição, prioridades, projetos, modalidades e endereços dos 12 COPs |
| Despacho SEL/SUBELE (SEI 220966186) | Secretaria de Esporte e Lazer, Subsecretaria de Esporte, Lazer e Espaços Esportivos | 26/11/2026 | 26.880 | 6 estádios, 3 espaços esportivos e os equipamentos e horários do Parque da Cidade |
| Despachos IBRAM/SUCON (SEI 220521978 e 220556306) | Brasília Ambiental | 23/11/2026 | 026882/2026 | Links oficiais para o horário dos parques, a tabela de Unidades de Conservação (ago/2026) e o portal ONDA-DF |

Todos podem ser conferidos no SEI com o código verificador:
https://sei.df.gov.br/sei/controlador_externo.php?acao=documento_conferir&id_orgao_acesso_externo=0

---

## 2. O que foi adicionado

### Ao assistente das Dúvidas (RAG)

| Fonte | Arquivo | Trechos no índice |
|---|---|---:|
| DOC-026 · Centros Olímpicos | [`026_despacho_subcop_cops_2026.md`](../../../../dados/rag/fontes/026_despacho_subcop_cops_2026.md) | 7 |
| DOC-027 · Estádios, espaços e Parque da Cidade | [`027_despacho_subele_espacos_2026.md`](../../../../dados/rag/fontes/027_despacho_subele_espacos_2026.md) | 4 |
| DOC-028 · Parques e unidades de conservação | [`028_despacho_ibram_parques_2026.md`](../../../../dados/rag/fontes/028_despacho_ibram_parques_2026.md) | 1 |

| | Antes | Depois |
|---|---:|---:|
| Documentos no catálogo | 25 | **28** |
| Trechos (chunks-pai) | 528 | **540** |
| Vetores no índice | 1.431 | **1.455** |
| Documentos com erro na ingestão | 0 | 0 |

### Ao site e à documentação

- Seção **"Fontes usadas"** da página inicial: menção às respostas LAI nas fontes da Secretaria de Esporte e do Brasília Ambiental.
- Contagem de documentos (25 → 28) no `README.md`, em `docs/rag/README.md` e em `docs/agentes/pesquisa.md`.
- Nova seção em [`docs/rag/fontes.md`](../../fontes.md) com as 3 fontes e a classificação de cada uma.

### Como foi feito

1. Os PDFs foram lidos. As tabelas do despacho dos COPs são **imagens** (sem texto pesquisável), então o conteúdo foi **transcrito à mão** para Markdown, no mesmo formato das outras fontes (DOC-025).
2. Cada fonte entrou no catálogo (`dados/rag/catalogo.csv`) com órgão, data, número SEI e ressalvas.
3. O índice foi reconstruído com `python -m pontoativo_rag.ingestao`.

### Cuidados tomados

| Cuidado | Por quê |
|---|---|
| **Só o que está visível foi transcrito.** As tabelas do despacho dos COPs estão cortadas na margem direita do próprio PDF; os trechos cortados estão marcados como *[texto cortado no documento original]* e **não foram completados** | O assistente não pode afirmar o que o documento não mostra |
| **Nomes e e-mails dos gerentes não foram copiados** | São dados pessoais e o assistente não precisa deles; quem precisar consulta o original no SEI |
| **Os PDFs não estão no repositório** | Pelo mesmo motivo; cada fonte traz o número SEI e o código verificador |
| O DOC-028 diz explicitamente que **não traz horários**, só onde consultá-los | Para o assistente não inventar horários de parques |

---

## 3. O que mudou no que o assistente sabe

| Assunto | Antes | Agora |
|---|---|---|
| Parque da Cidade | Só aparecia como local do mapa | 8 campos de futebol, 20 quadras poliesportivas, 5 de tênis, 14 de areia, beach tennis, academia ao ar livre, Parque Ana Lídia, skate park, 48 churrasqueiras; **quadras de segunda a domingo, das 6h às 23h**, por ordem de chegada; reserva para eventos pelo E-Protocolo |
| Horário dos Centros Olímpicos | Notícia de 2022 (DOC-012): aulas das 6h45 às 21h | **Resposta oficial de 2026:** atividades regulares de segunda a sexta, das 06h às 22h, e sábados das 08h às 12h; Lazer para Todos no sábado (14h–18h) e domingo (09h–16h); secretarias das 08h às 12 e das 14h às 18h |
| Acesso aos COPs | Edital de 2025 (DOC-002) | Gratuito a partir dos 4 anos; inscrição pelo SISCOP ou presencial; até 2 vagas em 2 modalidades; 5% das vagas para PcD; prioridades (rede pública, baixa renda, PcD, TEA, 60+, gestantes, lactantes) |
| Estádios | Bezerrão, Abadião, Rorizão e Augustinho Lima no mapa, sem documento no RAG | Os **6 estádios** da Secretaria com endereço e região, incluindo **Estádio JK** (Paranoá) e **Defelê** (Vila Planalto) |
| Horário de parques ecológicos | Sem fonte | O assistente indica os endereços oficiais do Brasília Ambiental para consultar |

As fontes antigas continuam no índice. Na pergunta sobre o horário dos COPs, a busca traz a de 2026 junto com as antigas; a regra de atualidade do sistema marca as de 2022 como antigas.

---

## 4. Testes com perguntas

| Pergunta | Fontes encontradas | Resultado |
|---|---|---|
| Que horas funcionam as quadras do Parque da Cidade e quais equipamentos ele tem? | DOC-027 | ✅ **Resposta completa com o modelo** (89 s): "das 6h às 23h", com a lista de equipamentos, citando o despacho |
| Quantas quadras de tênis tem o Parque da Cidade? | DOC-027 | ✅ |
| Onde fica o Estádio Defelê? | DOC-027 | ✅ |
| Onde vejo o horário dos parques ecológicos do DF? | DOC-028 | ✅ |
| Qual o horário de funcionamento dos Centros Olímpicos? | DOC-012, DOC-001, DOC-026, DOC-003 | ✅ A fonte nova aparece junto com as antigas |
| O que é o projeto Esporte à Meia-Noite? | nenhuma | ⚠️ O assistente não responde: o despacho só cita o nome do projeto em uma linha |

Só a primeira pergunta passou pela resposta completa do modelo; as outras testaram a busca, que decide se o assistente tem evidência para responder.

---

## 5. Os locais do mapa estão certos?

Para cada local citado nos despachos, comparamos com o mapa (`site/data/locais.js`):
o **endereço**, a **região administrativa (RA)** e se o **pino cai dentro da RA certa**,
usando os limites oficiais das RAs que o site já usa (`site/data/seguranca-ras.geojson`).

**Resultado:** 21 locais conferidos → **15 certos**, **3 com diferenças** e **3 fora do mapa**.
Todos os 17 pinos existentes caem na RA certa.

### Centros Olímpicos: 12 de 12 certos

| COP | Endereço no mapa x despacho | Pino na RA certa | Observação |
|---|---|---|---|
| Brazlândia | igual | ✅ | Pino marcado como posição aproximada |
| Ceilândia (Parque da Vaquejada) | igual | ✅ | O despacho diz RA **Ceilândia**; o mapa usa **Sol Nascente/Pôr do Sol**, a RA criada em 2019, e o pino cai nela. O mapa está mais atual |
| Ceilândia (Setor O) | igual | ✅ | |
| Estrutural | igual | ✅ | |
| Gama | igual | ✅ | |
| Planaltina | igual | ✅ | |
| Recanto das Emas | igual | ✅ | |
| Riacho Fundo I | igual | ✅ | Posição aproximada |
| Samambaia | igual | ✅ | Posição aproximada |
| Santa Maria | igual | ✅ | |
| São Sebastião | igual | ✅ | |
| Sobradinho | igual | ✅ | |

### Estádios e espaços esportivos

| Local | Situação | No mapa | No despacho |
|---|---|---|---|
| Estádio Bezerrão (Gama) | ✅ certo | Avenida JK, Setor Central | Área Especial, Setor Central |
| Estádio Abadião (Ceilândia) | ✅ certo | QNN 14, Setor N Norte | Setor N, QNN 14 |
| Complexo Aquático Cláudio Coutinho | ✅ certo | SRPN, Complexo Esportivo Ayrton Senna | SRPN, Área Especial |
| Estádio Rorizão (Samambaia) | ⚠️ endereço diferente | Avenida Central, ADE Sul | Centro Urbano, QR 301, Samambaia Sul |
| Estádio Augustinho Lima (Sobradinho) | ⚠️ endereço diferente | Quadra 14, Vila Dnocs | Setor Esportivo |
| Ginásio de Esportes de Samambaia | ⚠️ **sem coordenadas** | "Localização exata pendente", não aparece como pino | Quadra 301, Samambaia |
| **Estádio JK (Paranoá)** | ❌ **não está no mapa** | — | Quadra 01, Área Especial, Estádio JK |
| **Estádio Defelê (Vila Planalto)** | ❌ **não está no mapa** | — | Vila Planalto, Acampamento DFL, Trecho 10, Rua Nova |
| **Pavilhão de Exposições** | ❌ não está no mapa | — | Parque da Cidade |

Nos dois casos de endereço diferente, o pino cai na RA certa; não conferimos se cai no
ponto exato. A busca do mapa por nome também acha locais parecidos que **não** são os
dos despachos (por exemplo, o "Parque Urbano do Abadião" e o "Parque Urbano Joaquim
Domingos Roriz"); eles foram ignorados na conferência.

Arquivos: [lista de locais conferidos](locais_conferidos.json) ·
[resultado antes da correção](resultado_conferencia.json) · [script](conferir_locais.js)

---

## 6. Correção do mapa

Feita pela curadoria, sem editar o mapa à mão: as mudanças estão em
[`curadoria/data/curadoria/espacos_sel_lai.json`](../../../../curadoria/data/curadoria/espacos_sel_lai.json),
aplicadas por um passo novo do gerador (`apply_sel_lai` em `curadoria/ferramentas/gerar_base.py`), com a
fonte nova `sel_df_lai_2026` em `fontes.json`. O mapa foi publicado com `gerar_base.py --publish`, que valida
cada registro, e a lista da agenda de encontros foi exportada de novo.

| Local | O que mudou | Pino |
|---|---|---|
| **Estádio Juscelino Kubitschek (JK)** · Paranoá | **Novo no mapa**, endereço oficial "Quadra 01, Área Especial, Estádio JK" | ✅ OpenStreetMap, pelo nome exato (estádio cadastrado no Paranoá) |
| **Pavilhão de Exposições do Parque da Cidade** · Plano Piloto | **Novo no mapa**, endereço oficial "Parque da Cidade" | ✅ OpenStreetMap ("Expobrasília – Pavilhão de Exposições do Parque da Cidade", SRPS) |
| **Estádio Ciro Machado do Espírito Santo (Defelê)** · Plano Piloto | **Novo na base**, endereço oficial "Vila Planalto, Acampamento DFL, Trecho 10, Rua Nova" | ⏳ Sem pino: não foi encontrado no OpenStreetMap (por nome nem por endereço). Fica como "localização pendente" |
| Estádio Joaquim Domingos Roriz (Rorizão) | Endereço: "Avenida Central, ADE Sul" → **"Centro Urbano, QR 301, Samambaia Sul"** | ✅ Mantido |
| Estádio Augustinho Lima | Endereço: "Quadra 14, Vila Dnocs" → **"Setor Esportivo"** | ✅ Mantido |
| Ginásio de Esportes de Samambaia | Endereço: (vazio) → **"Quadra 301"** | ⏳ Continua sem pino: não foi encontrado no OpenStreetMap |

**Por que alguns locais ficaram sem pino:** pela regra da curadoria, um pino só é publicado quando a origem
da coordenada é conhecida. Chutar um ponto na Vila Planalto ou em Samambaia poderia levar alguém ao lugar
errado. Os dois locais aparecem na lista e na busca, com o endereço oficial.

**Por que os endereços do Rorizão e do Augustinho Lima eram diferentes:** o mapa usava o endereço que o
OpenStreetMap devolveu junto com o pino. O pino continua o mesmo (o estádio foi achado pelo nome exato);
só o texto do endereço passou a ser o oficial.

**Conferência depois da correção** ([resultado](resultado_conferencia_depois.json)):

| | Antes | Depois |
|---|---:|---:|
| Locais do despacho (21) com endereço igual ao oficial ou compatível | 15 | **21** |
| Locais fora do mapa | 3 | **0** |
| Locais sem pino | 1 | **2** (Defelê e Ginásio de Samambaia) |
| Pinos na região administrativa certa | 17 de 17 | **19 de 19** |

O mapa também foi conferido no navegador: a base carrega com 3.915 locais, sem erros no console, e a busca
"Estádio JK" mostra o pino no Paranoá. O arquivo `locais.js` passou a ser carregado com versão
(`data/locais.js?v=lai-1`), para os navegadores não ficarem com a base antiga em cache.

---

## 7. As transcrições estão fiéis?

| Fonte | Como conferimos | Resultado |
|---|---|---|
| DOC-027 (SUBELE) | O PDF tem texto: o script procurou no PDF cada nome, endereço, número e horário da transcrição | ✅ 46 de 46 itens idênticos ao original |
| DOC-028 (IBRAM) | Links, números SEI, códigos CRC e o nome do pedido procurados no PDF | ✅ Todos encontrados |
| DOC-026 (SUBCOP) | As tabelas são imagem: releitura manual, item por item | ✅ Duas diferenças achadas e corrigidas para ficar igual ao original ("das 08h às 12 e das 14h às 18h"; "parceria com SEEDF") |

---

## 8. Testes automáticos

- `python -m pytest -q` → 498 testes aprovados (3 pulados por recursos opcionais).
- Curadoria: `python3 -B -m unittest discover -s ferramentas/tests` → 67 testes aprovados, incluindo 3 novos para esta correção (`test_espacos_sel_lai.py`).
- Os testes `teste-curadoria.mjs` e `teste-campos.mjs` precisam de um Chrome controlado na porta 9334 e não foram executados.
- A ingestão carregou as 28 fontes sem erro.

---

## 9. O que falta fazer

| # | O que fazer | Por quê | Esforço |
|---|---|---|---|
| 1 | **Rodar `python -m pontoativo_rag.ingestao` depois do merge** | O índice de busca não vai para o GitHub; sem isso, o assistente não vê as fontes novas | 20 s |
| 2 | ✅ Feito: Estádio JK e Pavilhão de Exposições no mapa; Defelê na base | — | — |
| 3 | **Achar a localização do Estádio Defelê e do Ginásio de Samambaia** (visita, foto ou contato com a SEL-DF) e dar pino aos dois | Não estão no OpenStreetMap; hoje aparecem sem pino | Baixo |
| 4 | ✅ Feito: Rorizão, Augustinho Lima e Ginásio de Samambaia com o endereço oficial | — | — |
| 5 | **Usar os links do IBRAM como fonte nova**: a página de horários dos parques e a tabela de Unidades de Conservação de agosto de 2026 | O despacho só aponta para eles; com os documentos, o assistente responderia o horário de cada parque | Médio |
| 6 | **Pedir à SUBCOP a versão completa das tabelas** (sem o corte na margem) | Completar os trechos marcados como cortados | Baixo (novo pedido LAI) |
| 7 | **Revisar a fonte antiga de horário dos COPs (DOC-012, 2022)** | Agora existe uma resposta oficial de 2026 | Baixo |

---

## Como repetir a conferência dos locais

```bash
node docs/rag/atualizacoes/2026-12-03-respostas-lai/conferir_locais.js . docs/rag/atualizacoes/2026-12-03-respostas-lai/locais_conferidos.json
```

O resultado é um JSON com, para cada local: nome no mapa, RA do mapa, RA do despacho,
RA onde o pino cai, endereço do mapa e do despacho e se a posição é aproximada.
