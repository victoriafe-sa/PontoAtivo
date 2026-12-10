# System design e arquitetura dinâmica do PontoAtivo

Referência da implementação inspecionada em 10/12/2026. Este documento descreve o estado atual e uma proposta de evolução; os diagramas de proposta não representam funcionalidades já implementadas. Os diagramas usam Mermaid.

## Objetivo e escopo

O PontoAtivo ajuda pessoas a encontrar espaços esportivos no Distrito Federal, consultar informações fundamentadas em documentos e organizar atividades. O sistema deve apresentar fontes e reconhecer quando elas não são suficientes; dados dos documentos e do mapa não garantem condições em tempo real.

Esta visão cobre navegador, servidor, dados, serviços externos, ingestão e o caminho de uma consulta. Contagem de usuários, tráfego, disponibilidade e orçamento ainda não foram definidos; por isso, nenhuma escolha de escala ou meta numérica abaixo é um compromisso de capacidade.

## Arquitetura atual

```mermaid
flowchart LR
    U[Pessoa usuária] --> UI[Site: HTML, CSS e JavaScript / MapLibre]
    UI -->|HTTP: arquivos e API| WEB[Servidor Python: ThreadingHTTPServer]
    UI --> MAPA[Base de locais do site]
    WEB --> CHAT[Chat e roteamento de intenção]
    WEB --> SOCIAL[Contas, encontros, amigos e moderação]
    SOCIAL --> DB[(SQLite)]
    WEB --> EXT[Adaptadores de serviços externos]
    EXT --> CLIMA[Open-Meteo]
    EXT --> FERIADOS[BrasilAPI]
    EXT --> ROTAS[openrouteservice]
    CHAT --> AG[Fluxo documental de agentes]
    AG --> REC[Recuperação e embeddings E5]
    REC --> VEC[(Chroma local)]
    AG --> LLM[Azure DeepSeek configurado]
    AG --> LOG[Registros de execução]
    FONTES[Fontes e catálogo] --> ING[Ingestão: leitura, divisão e embeddings]
    ING --> VEC
```

O servidor e os serviços de domínio compartilham o mesmo processo. A interface usa a base de locais disponível no site; a consulta documental usa um índice separado. O Compose existente define um serviço web e volumes para banco, índice, arquivos gerados e cache de modelos. Não há neste desenho uma fila ou serviços independentes já implantados. A leitura de cartazes está desativada no `Chat.poster`, apesar de haver código e documentação histórica sobre multimodalidade.

| Responsabilidade | Implementação de referência |
|---|---|
| Interface e mapa | `site/`, incluindo `app.js`, `chat.js` e a base de locais |
| HTTP e composição dos serviços | `src/pontoativo_rag/web.py` |
| Roteamento e consulta | `src/pontoativo_rag/chat.py` e `agentes/coordenador.py` |
| Indexação e recuperação | `ingestao.py`, `recuperacao.py`, `armazenamento.py`, `embeddings.py` |
| Contas e atividades | `contas.py`, `encontros.py`, `amigos.py`, `persistencia.py` |
| Integrações e limites | `servicos_externos.py`, `limites.py`, `execucao.py` |

## Fluxo de trabalho da consulta

```mermaid
flowchart TD
    A[Pessoa envia pergunta e foco] --> B[API valida entrada]
    B --> C{Moderação ou esclarecimento?}
    C -->|Sim| SAIDA[Devolve orientação ou recusa]
    C -->|Não| D{Foco Dúvidas?}
    D -->|Sim| RAG[Fluxo documental]
    D -->|Não| E{Regra simples de mapa?}
    E -->|Sim| M[Retorna busca para o mapa]
    E -->|Não| F[Classificador de intenção]
    F -->|mapa| M
    F -->|documentos| RAG
    F -->|dúvidas, fora de escopo ou esclarecer| ROUTE[Retorna rota para a interface]
    RAG --> I[Interpretação prepara pesquisa]
    I --> P[Pesquisa recupera trechos]
    P -->|Sem evidência| ABST[Abstenção]
    P -->|Com evidência| AN[Análise produz conclusões e referências]
    AN --> V{Validação aprova?}
    V -->|Sim| COM[Comunicação formata resposta e fontes]
    V -->|Não; dentro dos limites| COR[Correção e eventual pesquisa complementar]
    COR --> AN
    V -->|Falha ou limite| FALLBACK[Recuperação sem geração]
    COM --> RESP[API entrega resposta, fontes e proveniência]
    ABST --> RESP
    FALLBACK --> RESP
```

Na aba Dúvidas a consulta vai diretamente ao fluxo documental depois das verificações iniciais. No foco de locais, regras simples podem evitar a classificação por modelo; outras perguntas passam pelo classificador. O fluxo documental limita correções e chamadas, e compartilha um prazo entre chamadas ao modelo. Esse prazo não garante cancelamento da inferência remota. Se a geração ou a validação falhar, o backend usa o modo de recuperação sem geração; a interface pode apresentar trechos conforme a rota. O endpoint HTTP também pode retornar erro quando o índice ou o classificador não estiver disponível.

### Atualização dos documentos

```mermaid
flowchart LR
    A[Selecionar e revisar fontes] --> B[Atualizar catálogo e arquivos]
    B --> C[Executar ingestão]
    C --> D[Gerar trechos e embeddings E5]
    D --> E[(Persistir índice Chroma)]
    E --> F[Executar avaliação e conferir fontes]
    F --> G[Disponibilizar índice validado]
```

A ingestão é uma operação executada separadamente; o diagrama não pressupõe atualização automática ou troca atômica de índice. Procedimentos e avaliação existentes estão em [RAG](rag/README.md).

## Arquitetura dinâmica proposta

Aqui, dinâmica significa selecionar o fluxo conforme a intenção e habilitar capacidades por configuração, com contratos explícitos e limites de execução. A proposta aproveita o coordenador e os adaptadores existentes, sem exigir microsserviços para começar.

```mermaid
flowchart TD
    UI[Site] --> API[Camada HTTP: autenticação, validação e limites]
    API --> ROUTER[Orquestrador: intenção e políticas]
    ROUTER --> MAP[Capacidade de mapa]
    ROUTER --> DOC[Capacidade documental]
    ROUTER --> SOC[Capacidade de contas e encontros]
    ROUTER --> OTHER[Resposta de esclarecimento ou fora de escopo]
    DOC --> PIPE[Interpretação / pesquisa / análise / validação / comunicação]
    PIPE --> SEARCH[Interface de recuperação]
    PIPE --> MODEL[Interface de modelo]
    SEARCH --> INDEX[(Índice versionado)]
    MODEL --> PROVIDER[Provedor configurado]
    SOC --> REPO[Interface de persistência]
    REPO --> DATA[(Banco de aplicação)]
    PIPE --> OBS[Eventos e métricas por execução]
    LOAD[Ingestão e avaliação separadas] --> INDEX
```

| Decisão proposta | Benefício e condição |
|---|---|
| Manter um monólito modular inicialmente | Separar responsabilidades por interfaces e testes, sem custo operacional de serviços distribuídos. |
| Registrar capacidades disponíveis na inicialização | Cada capacidade declara entrada, saída e disponibilidade; configuração inválida falha no início. O roteador só seleciona opções habilitadas. |
| Preservar contratos das rotas existentes | Definir esquemas de entrada e saída e estados como resposta, abstenção e falha; manter compatibilidade com o site durante a migração. |
| Isolar modelo, busca e persistência por interfaces | Permitir substituição testável de adaptadores, sem prometer que novos provedores já estejam suportados. |
| Versionar e avaliar o índice antes da troca | Associar catálogo, modelo de embeddings e índice; só promover uma versão após ingestão e avaliação concluídas, com possibilidade de retorno à anterior. Isso precisa ser implementado. |
| Centralizar limites e observabilidade | Registrar duração, etapa, resultado e versão sem armazenar conteúdo sensível desnecessário; definir retenção e acesso antes de ampliar os registros. |

### Contrato sugerido do orquestrador

Entrada: identificador de execução, pergunta validada, foco e capacidades habilitadas. Saída: rota, estado, resposta quando aplicável, fontes e proveniência. A camada HTTP traduz falhas para os códigos e formatos já utilizados pelo site. As etapas recebem apenas os dados necessários e não executam ações externas arbitrárias por instrução de uma pergunta. Prazos, número de chamadas e correções devem ser definidos por política e observados em cada etapa.

## Limites e riscos a resolver

- **Operação em múltiplas instâncias:** SQLite, índice local, registros e limites locais precisam de estratégia compartilhada antes de escalar horizontalmente. Não presumir que um volume local compartilhado resolva concorrência, backups ou consistência.
- **Disponibilidade:** falhas no modelo, no índice ou em serviços externos têm efeitos diferentes. Definir respostas de degradação e verificar cada caminho; o prazo atual não cancela necessariamente a chamada remota.
- **Qualidade e atualização:** fontes podem estar desatualizadas; avaliar recuperação, citações, abstenções e regressões com perguntas representativas antes de promover dados ou modelos.
- **Privacidade:** revisar dados pessoais de contas, encontros, localização, logs e chamadas a terceiros; documentar retenção, acesso e exclusão de acordo com os requisitos do projeto.
- **Documentação divergente:** descrições históricas de modelos e de cartazes não devem ser tomadas como configuração atual. Para execução, conferir `configuracao.py`, `.env.example` e o código em uso.

## Plano de implementação e aceite

1. **Inventariar contratos e requisitos:** registrar endpoints, respostas, usuários, disponibilidade e volume esperados. Aceite: contratos revisados contra o site e cenários de falha identificados.
2. **Extrair roteamento e capacidades:** formalizar interfaces e configuração, preservando comportamento e endpoints. Aceite: testes de rotas, foco, moderação, esclarecimento e indisponibilidade passam sem mudar o contrato público.
3. **Isolar adaptadores:** formalizar interfaces para recuperação, modelo e persistência, reutilizando componentes atuais. Aceite: testes com implementações simuladas e teste integrado do fluxo configurado.
4. **Versionar ingestão:** produzir índice candidato, registrar versões e validar antes da promoção, com procedimento de retorno. Aceite: falha na ingestão ou avaliação não substitui o índice em uso.
5. **Operar e medir:** definir métricas, privacidade, backup e recuperação; medir latência e concorrência antes de decidir mudanças de infraestrutura. Aceite: procedimento de recuperação ensaiado e falhas principais observáveis sem exposição indevida de dados.

Essas etapas são propostas de trabalho, não alterações já realizadas. A migração deve ser incremental e verificável; a necessidade de banco compartilhado, fila ou serviços separados depende dos requisitos e das medições.
