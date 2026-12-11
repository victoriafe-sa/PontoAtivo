# Plano de apresentação — PontoAtivo

Planejamento para aprovação. Nenhuma implementação autorizada por este documento. As divergências verificadas abrem o JSON; os demais artefatos citados são entregas futuras.

## Decisões tomadas — 08/12/2026

**Atualização posterior da pessoa usuária:**

- **Atualização de acompanhamento (08/12):** outro integrante está trabalhando na arquitetura/deploy. P1 foi cancelado como requisito da apresentação; a política existente permanece, sem validação para uso com usuários reais. O usuário fará a verificação visual do bloqueio. Avaliação, métricas, drift, demonstração, slides e ensaio serão tratados no final da semana.

- **Atualização:** deploy será na Azure. A remoção do Gemini e uso exclusivo de Gemma são possibilidade, ainda sem decisão final; não alterar provedores até confirmação.

- **D02:** é necessário fazer deploy. A proposta anterior de implantação apenas local para demonstração não satisfaz essa decisão; plataforma, destino e acesso do deploy ao Ollama ainda não foram definidos.
- **D04:** não há número exato para o teto de chamadas Gemini. O plano exige um valor para a execução; definição pendente.
- **D03:** a princípio, duas pessoas apresentam e duas respondem às perguntas; nomes e atribuições individuais pendentes.
- **D05:** perguntas ocorrem separadamente dos 15 minutos de apresentação. Haverá máquina e internet na sala.


- **D01/D02:** Ollama nativo no Mac da equipe, acessado pelo container via `host.docker.internal`; implantação local para a demonstração. A confirmação de que o professor/enunciado aceita entrega local está **pendente**: o campo sim/não foi deixado como placeholder.
- **A04:** preparar e testar localmente; parar com arquivos revisáveis, sem commit nem push. A pessoa usuária fará commit e push após revisão. Se possível, permitir execução por `workflow_dispatch` ou em branch, com publicação no GHCR restrita à `main`. A execução remota real continua necessária para concluir A04.
- **A07:** A03 é pré-requisito adicional.
- **A08:** A09 é pré-requisito da validação e da conclusão da evidência, não da implementação; implementar após A07 e aguardar a revisão humana de A09 antes de concluir.
- **D04:** metas propostas aprovadas. O teto de chamadas Gemini está **pendente**: `[N]` é placeholder, não valor numérico; não executar chamadas até sua definição.
- **D03:** nomes e divisão da fala **pendentes**; texto recebido é placeholder.
- **D05:** tempo para perguntas, internet e máquina na sala **pendentes**; texto recebido é placeholder.

```json
{
  "divergencias_encontradas": [
    {
      "achado": "Já existe diagnóstico executável; não criar outro. Ele verifica dependências, diretórios e Ollama, mas não comprova índice não vazio, Gemini autenticado ou Push operacional. main cria diretórios, por isso não foi executado nesta inspeção.",
      "fontes": [
        "src/pontoativo_rag/diagnostico.py",
        "pyproject.toml"
      ]
    },
    {
      "achado": "Já existem logs de duração, espera e número de chamadas por consulta, além de contexto sanitizado de exceções. Falta consolidar métricas, alertas e drift; não duplicar o diagnóstico de falhas previsto em D1 do PLANO.md.",
      "fontes": [
        "src/pontoativo_rag/execucao.py",
        "src/pontoativo_rag/logs.py",
        "PLANO.md"
      ]
    },
    {
      "achado": "Mapa não chama sempre Gemma: buscas simples têm atalhos determinísticos. Dúvidas textuais passam diretamente ao fluxo documental Gemini; cartazes usam visão Ollama e cliente textual do provedor geral.",
      "fontes": [
        "src/pontoativo_rag/chat.py"
      ]
    },
    {
      "achado": "avaliacao.py usa --fluxo anterior por padrão. Mesmo --fluxo agentes usa Settings geral, não a substituição por Gemini de Chat.documents. Rodar o comando antigo não avalia automaticamente a aba Dúvidas atual.",
      "fontes": [
        "src/pontoativo_rag/avaliacao.py",
        "src/pontoativo_rag/chat.py",
        "src/pontoativo_rag/configuracao.py"
      ]
    },
    {
      "achado": "GeminiClient tem nome de classe padrão, mas o construtor usa config.llm_api_model. Chat.documents fixa gemini-3.5-flash-lite. A disponibilidade desse identificador e da conta exige chamada real; não foi verificada agora.",
      "fontes": [
        "src/pontoativo_rag/clientes_llm.py",
        "src/pontoativo_rag/chat.py"
      ]
    },
    {
      "achado": "Embeddings dos documentos são batch; embedding de cada pergunta e busca são online. Não apresentar todos os embeddings como batch.",
      "fontes": [
        "src/pontoativo_rag/embeddings.py",
        "src/pontoativo_rag/recuperacao.py"
      ]
    },
    {
      "achado": "O guia Azure já descreve integração GitHub para publicação automática e há script de inicialização. Isso não comprova CD configurado ou bem-sucedido. Não foram encontrados Dockerfile ou Compose na inspeção. O guia ainda recomenda Groq.",
      "fontes": [
        "docs/implantacao-azure.md",
        "scripts/azure-iniciar.sh",
        ".github/workflows/ci.yml"
      ]
    },
    {
      "achado": "Há mudanças locais preexistentes e trabalho de denúncias/refatoração em andamento. Status pendente em PLANO.md não prova ausência de implementação. Este plano não refaz E1–E6, P1, F1–F4, D1 ou S1.",
      "fontes": [
        "PLANO.md",
        "git status --short"
      ]
    },
    {
      "achado": "O hash de PLANO.md mudou entre a leitura inicial e a conferência final desta tarefa, sem escrita nossa nesse arquivo. Há edição concorrente; os status descritos são fotografia da leitura inicial. Não usar este plano para sobrescrever ou concluir tarefas daquele documento. .env permaneceu com o mesmo hash.",
      "fontes": [
        "PLANO.md",
        "comparação SHA-256 no início e no fim da inspeção"
      ]
    }
  ],
  "escopo": {
    "data_inspecao": "2026-12-08",
    "apresentacao": "2026-12-15",
    "congelamento": "2026-12-14",
    "equipe": 4,
    "objetivo": "Sustentar nível 2 nos oito critérios; nível 3 é opcional. Planejamento não garante nota.",
    "alteracao_nesta_tarefa": "Somente criação de PLANO-APRESENTACAO.md. Nenhum teste, deploy, chamada de IA ou alteração de configuração executado.",
    "convencoes": "Caminhos nos passos são relativos à raiz /Users/aluno2/Documents/PontoAtivo. Arquivos novos citados são entregas futuras, não criados agora. Todos os números de metas, limites, horas e prazos abaixo são propostas, não resultados medidos.",
    "exclusoes": "Não implementar denúncias, política de privacidade, expurgo, mudanças de público dos encontros, migração ES modules, diagnóstico de exceções D1 ou coordenação distribuída S1. Coordenar conflitos de arquivos com responsáveis pelo PLANO.md."
  },
  "evidencias_existentes": [
    {
      "fonte": "experimentos/avaliacao-rag/atual/referencia_gemma12b_e5.md",
      "fato": "Rodada de 17/11/2026 com 18 perguntas, 13 respondíveis e 5 sem resposta; recall 0,94 e geração média 62,47 s. Histórico de E5+Gemma, não resultado atual do Gemini."
    },
    {
      "fonte": "experimentos/avaliacao-rag/atual/revisao_humana_rag.md",
      "fato": "Revisão E5 explicitamente pendente; não apresentar suporte lexical como correção humana comprovada."
    },
    {
      "fonte": "experimentos/avaliacao-rag/relatorios/relatorio_comparacao_sem_rag.md",
      "fato": "Comparação histórica usa llama3.2:3b e 20 perguntas; julgamento registrado como revisão por Claude, não revisão humana concluída."
    },
    {
      "fonte": "experimentos/comparacao-modelos/issue-51.md",
      "fato": "Teste Gemini de 03/12 relata 3/6 respostas finais sem retry e 5/6 com retry 503. Lotes pequenos e distintos, sem estimativa causal confiável."
    },
    {
      "fonte": ".github/workflows/ci.yml",
      "fato": "CI Python, verificações estáticas, testes de curadoria e JavaScript; execução remota e resultado verde não consultados nesta tarefa."
    }
  ],
  "decisoes_pendentes": [
    {
      "id": "D01",
      "decisao": "Onde Ollama/Gemma rodará?",
      "proposta": "Máquina da equipe com Gemma 12B já instalado, acessível pelo container apenas na rede privada. Para Linux, usar serviço Ollama em Compose com volume próprio; no Mac, Ollama nativo via host.docker.internal. Não expor porta 11434 publicamente.",
      "prazo": "2026-12-09",
      "bloqueia": [
        "A03",
        "A05",
        "A12"
      ]
    },
    {
      "id": "D02",
      "decisao": "Qual hospedagem e qual orçamento?",
      "proposta": "Entrega mínima: imagem em GHCR e implantação reproduzível local para demo ao vivo. Se hospedagem pública for exigida pelo avaliador, selecionar Azure ou VM e prover conexão privada com Ollama; não substituir silenciosamente Gemma por Groq. Confirmar se entrega de imagem mais implantação local atende a interpretação de CI/CD.",
      "prazo": "2026-12-09",
      "bloqueia": [
        "A04",
        "A05"
      ]
    },
    {
      "id": "D03",
      "decisao": "Quem são os quatro integrantes e como dividir a fala?",
      "proposta": "Pessoa 1: problema e demo; Pessoa 2: arquitetura e infraestrutura; Pessoa 3: avaliação; Pessoa 4: monitoramento e coordenação dos ensaios. Nomes ficam pendentes.",
      "prazo": "2026-12-09",
      "bloqueia": [
        "A01",
        "A15"
      ]
    },
    {
      "id": "D04",
      "decisao": "Aprovar metas de sucesso e orçamento de chamadas Gemini?",
      "proposta": "Metas propostas: recall@4 >=0,90; pelo menos 10/13 respostas respondíveis corretas na revisão humana; 5/5 abstenções adequadas; zero afirmações factuais sem apoio publicadas na amostra; p95 <=120 s nas consultas medidas. Fixar antes da rodada, sem mudar metas após ver resultados. Teto de chamadas depende da cota da conta; não executar sem definição.",
      "prazo": "2026-12-09",
      "bloqueia": [
        "A01",
        "A10"
      ]
    },
    {
      "id": "D05",
      "decisao": "Os 15 minutos incluem perguntas? Há internet e máquina disponíveis na sala?",
      "proposta": "Roteiro reserva 2 minutos finais para perguntas. Se perguntas forem externas ao tempo, manter apresentação em 13 minutos. Levar máquina local e conexão alternativa.",
      "prazo": "2026-12-09",
      "bloqueia": [
        "A14",
        "A15"
      ]
    }
  ],
  "passos": [
    {
      "id": "A01",
      "titulo": "Fixar escopo, sucesso e decisões",
      "descricao": "Fechar escolhas antes de implementar.",
      "criterio_da_rubrica": [
        {
          "criterio": "Problema e proposta",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "docs/apresentacao/decisoes.md"
      ],
      "dependencias": [],
      "instrucoes_exatas": [
        "Resolver D01–D05 com o usuário; registrar escolha, responsável e data. Não contratar serviço nem escolher provedor alternativo por conta própria.",
        "Descrever público: pessoas buscando espaços e informações esportivas no DF; problema: informações dispersas e dificuldade de verificar fontes.",
        "Registrar metas de D04 como metas propostas/aprovadas, nunca resultados; manter perguntas e fontes congeladas antes da avaliação."
      ],
      "evidencia_para_apresentar": [
        "Uma lâmina com problema, usuário e tabela meta/medição."
      ],
      "criterio_de_sucesso": "Documento contém as cinco decisões, responsáveis, metas e data; aprovação humana registrada.",
      "risco": "baixo",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 1,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Pessoa 1"
    },
    {
      "id": "A02",
      "titulo": "Consolidar arquitetura atual e batch/online",
      "descricao": "Representar fielmente os caminhos existentes.",
      "criterio_da_rubrica": [
        {
          "criterio": "Arquitetura",
          "nivel": 2
        },
        {
          "criterio": "Serving, automação e custo",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "docs/apresentacao/arquitetura.md",
        "src/pontoativo_rag/chat.py",
        "src/pontoativo_rag/embeddings.py",
        "src/pontoativo_rag/agentes/coordenador.py",
        "docs/implantacao-azure.md"
      ],
      "dependencias": [
        "A01"
      ],
      "instrucoes_exatas": [
        "Criar diagrama Mermaid com browser, HTTP Python, SQLite, E5, Chroma, Ollama/Gemma e Gemini. Mostrar atalhos determinísticos do mapa e bypass do classificador em Dúvidas.",
        "Mostrar cartaz: visão Ollama, análise textual no provedor geral; mostrar agentes interpretação/pesquisa/análise/validação/comunicação e correção limitada.",
        "Separar documentos -> normalização/chunks -> embeddings -> índice (batch) de pergunta -> embedding/busca -> resposta (online). Justificar batch por reutilização do corpus e online pela consulta específica.",
        "Corrigir guia Azure conforme D01/D02, removendo Groq como configuração recomendada; não apagar histórico de experimentos. Explicitar que reindexar não retreina E5 nem LLM."
      ],
      "evidencia_para_apresentar": [
        "Diagrama legível e localização do batch/online."
      ],
      "criterio_de_sucesso": "Pessoa 2 percorre os três caminhos no diagrama e associa cada caixa a arquivo real; nenhuma seta sugere Gemma em todas as buscas.",
      "risco": "baixo",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 2,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "documentacao",
      "responsavel": "Pessoa 2"
    },
    {
      "id": "A03",
      "titulo": "Empacotar aplicação e persistência",
      "descricao": "Container mínimo com isolamento de segredos.",
      "criterio_da_rubrica": [
        {
          "criterio": "Serving, automação e custo",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "Dockerfile",
        ".dockerignore",
        "compose.yaml",
        "scripts/container-iniciar.sh",
        "pyproject.toml",
        "uv.lock"
      ],
      "dependencias": [
        "A01"
      ],
      "instrucoes_exatas": [
        "Usar Python 3.11 slim e instalação pelo uv.lock com uv sync --frozen --no-dev --extra push; se o lock não suportar a plataforma, interromper e registrar falha antes de alterá-lo.",
        "Copiar src, site, curadoria e fontes/catalogo do RAG; excluir .env, .git, .venv, bancos, chaves PEM, avaliações e caches no .dockerignore. Executar com usuário não root e WORKDIR /app.",
        "Montar volumes nomeados em /app/dados/rag/vetorial, /app/dados/rag/gerado, /app/runtime e cache HF; definir PONTOATIVO_ENCONTROS_DB=/app/runtime/encontros.sqlite3. Preservar catálogo e fontes da imagem.",
        "Criar serviço de ingestão one-shot e serviço web separado; iniciar web explicitamente com --host 0.0.0.0 --porta 8766. Não ingerir novamente a cada consulta nem ocultar falhas de ingestão.",
        "Passar segredos por ambiente em runtime. Configurar Ollama conforme D01; não incluir pesos no build nem publicar 11434. Montar PEM somente se Push habilitado."
      ],
      "evidencia_para_apresentar": [
        "Build real, serviços e volumes exibidos sem segredos."
      ],
      "criterio_de_sucesso": "docker compose config --quiet; docker compose build; docker compose run --rm ingestao; docker compose up -d web; logs sem erro e GET / retorna 200. Comandos devem ser executados após aprovação, não presumidos aprovados.",
      "risco": "medio",
      "como_reverter": "Reverter arquivos de container; parar serviços sem docker compose down -v. Manter volumes e bancos intactos.",
      "estimativa_de_esforco": {
        "horas_pessoa": 4,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "forte",
      "tipo": "codigo",
      "responsavel": "Pessoa 2"
    },
    {
      "id": "A04",
      "titulo": "Adicionar entrega de imagem à CI",
      "descricao": "Testar, construir e publicar artefato rastreável.",
      "criterio_da_rubrica": [
        {
          "criterio": "Serving, automação e custo",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        ".github/workflows/ci.yml",
        ".github/workflows/entrega.yml",
        "docs/apresentacao/entrega.md"
      ],
      "dependencias": [
        "A03"
      ],
      "instrucoes_exatas": [
        "Preservar testes existentes e coordenar alterações concorrentes do PLANO.md. Criar entrega acionada por workflow_run da CI Testes em main com conclusão success; usar exatamente head_sha desse run no checkout.",
        "Permitir publicação apenas no repositório original, branch main e run bem-sucedido. Conceder packages:write só ao job de publicação; usar GITHUB_TOKEN para GHCR. PRs só testam, não publicam nem recebem segredos.",
        "Construir e publicar ghcr.io/<owner>/pontoativo:<sha>; registrar digest e URL do run. Não depender de latest para reprodução.",
        "Executar uma entrega real após aprovação de integração; capturar run verde, commit e digest. Se a hospedagem escolhida exigir deploy remoto mínimo, acrescentar job de implantação no destino D02 com credenciais em Environment, seguido de smoke test."
      ],
      "evidencia_para_apresentar": [
        "CI verde e imagem publicada identificada pelo digest."
      ],
      "criterio_de_sucesso": "URL de execução real bem-sucedida + docker pull da imagem por digest. Sem acesso a GHCR ou destino, marcar bloqueado e resolver até 10/12, não declarar CD concluído.",
      "risco": "medio",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 3,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "forte",
      "tipo": "codigo",
      "responsavel": "Pessoa 2"
    },
    {
      "id": "A05",
      "titulo": "Implantar imagem e provar persistência",
      "descricao": "Validar entrega e operação com dados de demonstração.",
      "criterio_da_rubrica": [
        {
          "criterio": "Serving, automação e custo",
          "nivel": 2
        },
        {
          "criterio": "Demonstração",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "scripts/implantar-demo.sh",
        "docs/apresentacao/entrega.md",
        "compose.yaml"
      ],
      "dependencias": [
        "A04"
      ],
      "instrucoes_exatas": [
        "Criar script que recebe digest publicado, faz pull, sobe serviços e verifica GET /; deve falhar com código não zero em erro HTTP.",
        "Executar no destino D02. Com conta exclusiva de teste, criar um registro, recriar somente container web e verificar permanência do registro e do índice. Não usar dados pessoais reais.",
        "Guardar comando, digest, data e resultado sanitizado. Conferir Gemini por pergunta real e Gemma por classificação que não seja atalho, registrando provedor efetivo.",
        "Se deploy público não estiver pronto em 11/12, apresentar entrega GHCR mais implantação local apenas se aceita em D02; registrar limitação."
      ],
      "evidencia_para_apresentar": [
        "Imagem publicada rodando, smoke test e persistência após recriação."
      ],
      "criterio_de_sucesso": "Registro de teste permanece; mapa abre; pergunta textual tem resposta/fonte; execução real do script retorna 0.",
      "risco": "medio",
      "como_reverter": "Voltar ao digest anterior sem apagar volumes; remover somente registros de teste pelo fluxo da aplicação.",
      "estimativa_de_esforco": {
        "horas_pessoa": 2,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Pessoa 2"
    },
    {
      "id": "A06",
      "titulo": "Registrar evento estruturado por consulta",
      "descricao": "Instrumentação aditiva sem conteúdo pessoal.",
      "criterio_da_rubrica": [
        {
          "criterio": "Monitoramento, drift e retreino",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "src/pontoativo_rag/telemetria.py",
        "src/pontoativo_rag/chat.py",
        "src/pontoativo_rag/agentes/coordenador.py",
        "tests/pontoativo_rag/test_telemetria.py"
      ],
      "dependencias": [],
      "instrucoes_exatas": [
        "Criar saída JSONL em caminho de runtime fora de site, configurável por PONTOATIVO_METRICAS_ARQUIVO; desligada se ausente. Escrita com Lock no processo, retenção diária de 7 dias e falha de escrita sem derrubar consulta.",
        "Emitir exatamente um evento final por entrada Chat.answer ou Chat.poster; propagar contexto por ContextVar para evitar duplicatas em documents. Usar perf_counter para duração.",
        "Campos: schema_version, timestamp UTC, uuid aleatório, fluxo, provedor/modelo efetivos ou nenhum para atalho, config_id, manifesto_id, duracao_s, modo, resultado ok/falha, erro_classe sanitizada, distancia_min ou null, quantidade_trechos. Obter distância de answer.retrieved antes da serialização pública; desconhecido não vira zero.",
        "Não gravar pergunta, resposta, IP, usuário, GPS, segredo nem conteúdo de exceção. Não modificar logs.py/D1 nem regras de privacidade do PLANO.md.",
        "Testar atalho, esclarecimento, resposta RAG, abstenção, exceção e concorrência; um evento por chamada e ausência de segredos."
      ],
      "evidencia_para_apresentar": [
        "Eventos reais sanitizados com fluxo, duração e resultado."
      ],
      "criterio_de_sucesso": "python -m pytest -q tests/pontoativo_rag/test_telemetria.py; execução de uma consulta real produz um único evento coerente com o provedor.",
      "risco": "medio",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 4,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "forte",
      "tipo": "codigo",
      "responsavel": "Pessoa 4"
    },
    {
      "id": "A07",
      "titulo": "Agregar métricas e emitir alertas",
      "descricao": "Painel estático e avaliação periódica local.",
      "criterio_da_rubrica": [
        {
          "criterio": "Monitoramento, drift e retreino",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "scripts/monitorar_ia.py",
        "tests/pontoativo_rag/test_monitorar_ia.py",
        "compose.yaml"
      ],
      "dependencias": [
        "A06",
        "A03"
      ],
      "instrucoes_exatas": [
        "Criar CLI --eventos --saida --referencia opcional e --watch 60; gerar resumo.json e painel.html fora de site público, contendo contagem, p50 mediana, p95 nearest-rank, taxa de falhas e abstenções por fluxo/modelo/configuração.",
        "Usar janela de últimos 100 eventos; com menos de 20, indicar amostra insuficiente. Alertas operacionais propostos: falhas >10% ou p95 >120 s; logs estruturados em stdout e alertas.jsonl. Não chamar esses alertas de drift.",
        "Deduplicar alertas ativos por tipo/fluxo/configuração e emitir recuperação ao normalizar. No modo watch, recalcular a cada 60 s; serviço monitor no Compose com acesso somente leitura aos eventos e escrita em diretório próprio.",
        "Testar quantis, n=0, n=1, limites, falhas, recuperação e deduplicação. Registrar que os limites são propostas de demonstração, a calibrar."
      ],
      "evidencia_para_apresentar": [
        "Painel com valores reais e alerta operacional provocado em ambiente de teste."
      ],
      "criterio_de_sucesso": "python -m pytest -q tests/pontoativo_rag/test_monitorar_ia.py; serviço monitor atualiza timestamp e escreve alerta demonstrado.",
      "risco": "medio",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 3,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "codigo",
      "responsavel": "Pessoa 4"
    },
    {
      "id": "A08",
      "titulo": "Detectar mudança de distribuição",
      "descricao": "Drift demonstrável sem alegar retreino ou tráfego real.",
      "criterio_da_rubrica": [
        {
          "criterio": "Monitoramento, drift e retreino",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "scripts/monitorar_ia.py",
        "tests/pontoativo_rag/test_drift_ia.py",
        "docs/apresentacao/drift.md"
      ],
      "dependencias": [
        "A07"
      ],
      "instrucoes_exatas": [
        "Adicionar referência congelada com no mínimo 30 consultas documentais válidas; comparar à janela recente de no mínimo 30 consultas da mesma configuração, manifesto, fluxo e modelo. Se incompatível, emitir referência incompatível; se pequena, amostra insuficiente.",
        "Calcular D de Kolmogorov-Smirnov empírico como maior diferença absoluta entre CDFs das distâncias não nulas. Alertar sinal de drift se D>0,30 ou aumento absoluto da taxa de abstenção >0,20. Excluir falhas de transporte dos denominadores de qualidade. Sem p-valor e sem afirmar prova estatística.",
        "Fixar referência a partir de 30 perguntas controladas: 20 dentro da base e 10 fora, revisadas em A09. Janela deslocada: 10 dentro e 20 fora; documentar sobreposição e natureza controlada. Não selecionar exemplos depois de olhar os scores.",
        "Testar distribuições iguais, deslocadas, ausentes e versões incompatíveis com fixtures sintéticas rotuladas. Para demo coletar também consultas reais de recuperação; sintético prova mecanismo, não drift de produção.",
        "Documentar resposta ao alerta: revisar amostra/fontes, corrigir dados ou reindexar, reavaliar e aprovar nova referência. Não alterar modelo nem referência automaticamente."
      ],
      "evidencia_para_apresentar": [
        "Duas distribuições, contagens, limiar e alerta, todos marcados como experimento controlado."
      ],
      "criterio_de_sucesso": "python -m pytest -q tests/pontoativo_rag/test_drift_ia.py; referência x ela mesma não alerta; fixture deslocada alerta; resultados reais exibidos mesmo se não ultrapassarem limite.",
      "risco": "medio",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 3,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "forte",
      "tipo": "codigo",
      "responsavel": "Pessoa 4",
      "dependencias_validacao": [
        "A09"
      ]
    },
    {
      "id": "A09",
      "titulo": "Congelar conjunto e protocolo de avaliação",
      "descricao": "Separar desenvolvimento, revisão e medição.",
      "criterio_da_rubrica": [
        {
          "criterio": "Avaliação e resultados",
          "nivel": 2
        },
        {
          "criterio": "Problema e proposta",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "dados/rag/perguntas/avaliacao.jsonl",
        "docs/apresentacao/protocolo.md",
        "experimentos/apresentacao/perguntas-drift.jsonl"
      ],
      "dependencias": [
        "A01"
      ],
      "instrucoes_exatas": [
        "Ler as 18 perguntas e suas fontes; confirmar 13 respondíveis e 5 sem resposta na base atual. Marcar fatos datados como históricos; não pedir ao modelo para tratá-los como informação atual.",
        "Congelar hashes do conjunto e corpus e critérios antes da execução: correta/parcial/incorreta, abstenção adequada/inadequada, afirmações sem apoio e erro técnico. Falha técnica não é abstenção correta.",
        "Definir baseline cauteloso do módulo comparacao.py sem documentos e mesmo Gemini; RAG usa fluxo atual e validação. Igualar modelo, temperatura, timeout e limite de saída por chamada; reconhecer que RAG faz mais chamadas e usa prompts específicos.",
        "Dois revisores humanos independentes, ordem A/B embaralhada e condições ocultas na folha de revisão; terceiro resolve divergências. Não usar validador do próprio sistema como único juiz.",
        "Preparar 30 perguntas para referência de drift e uma janela deslocada segundo A08; registrar rótulos antes de executar. Não adicionar essas perguntas à métrica principal das 18."
      ],
      "evidencia_para_apresentar": [
        "Protocolo, perguntas/gabarito e identificação das versões."
      ],
      "criterio_de_sucesso": "Dois integrantes assinam protocolo; metas e rótulos congelados antes de qualquer resultado.",
      "risco": "baixo",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 2,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Pessoas 1 e 3"
    },
    {
      "id": "A10",
      "titulo": "Criar executor da avaliação atual",
      "descricao": "Evitar avaliar o fluxo histórico por engano.",
      "criterio_da_rubrica": [
        {
          "criterio": "Avaliação e resultados",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "scripts/avaliar_apresentacao.py",
        "src/pontoativo_rag/comparacao.py",
        "src/pontoativo_rag/chat.py",
        "tests/pontoativo_rag/test_avaliar_apresentacao.py"
      ],
      "dependencias": [
        "A09"
      ],
      "instrucoes_exatas": [
        "Adicionar script separado, sem mudar o default histórico de avaliacao.py. CLI --perguntas --saida --max-chamadas obrigatório --rodadas default 1. Saída JSONL exclusiva: recusar sobrescrever.",
        "Criar Chat(Settings.from_env()) para condição RAG e chamar answer(pergunta,foco=duvidas), preservando interpretação/atalhos e resposta visível. Capturar resultado documental via wrapper em memória durante a avaliação para recall/citações, sem depender de F versus T por regex.",
        "Baseline: GeminiClient com replace(Settings, llm_provider=gemini, llm_api_model igual ao fixado por Chat.documents); usar BASELINE_SYSTEMS[cautelosa], somente pergunta e sem fontes, mesmo timeout e max tokens.",
        "Executar pares em ordem alternada por ID, registrar warmup separado, hash do commit/config/corpus, timestamps, modo, texto, fonte, tempo total, chamadas e falhas. Contar também retries contra teto global; encerrar com estado incompleto ao esgotar, sem esconder linhas pendentes.",
        "Calcular recall por IDs de fontes esperadas somente no RAG; baseline terá N/A para recall/citações documentais. Não aplicar heurística F1 do avaliador antigo às citações T1 sem adaptar.",
        "Testes com clientes falsos verificam seleção Gemini, equivalência das configurações, ausência de documentos no baseline, teto, linhas de falha e formato dos dois tipos de citação. Não rodar LLM na CI."
      ],
      "evidencia_para_apresentar": [
        "Executor reproduzível e registros pareados, sem resultados simulados apresentados como reais."
      ],
      "criterio_de_sucesso": "python -m pytest -q tests/pontoativo_rag/test_avaliar_apresentacao.py; smoke real posterior confirma mesmo model ID em ambas as condições.",
      "risco": "alto",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 4,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "forte",
      "tipo": "codigo",
      "responsavel": "Pessoa 3"
    },
    {
      "id": "A11",
      "titulo": "Executar comparação e revisar respostas",
      "descricao": "Produzir evidência atual, inclusive falhas.",
      "criterio_da_rubrica": [
        {
          "criterio": "Avaliação e resultados",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "experimentos/apresentacao/avaliacao.jsonl",
        "experimentos/apresentacao/revisao.csv",
        "docs/apresentacao/resultados.md"
      ],
      "dependencias": [
        "A10"
      ],
      "instrucoes_exatas": [
        "Executar o script A10 com 18 perguntas e teto aprovado D04; registrar versão e arquivo exato. Não descartar falhas/repetir apenas casos ruins. Se corrigir bug, repetir ambas condições e preservar rodada anterior.",
        "Revisores de A09 leem respostas e fontes, atribuem rótulos e evidências; pessoa 4 desempata. Registrar identificação dos revisores, data e divergências.",
        "Gerar tabela por condição: correta/parcial/incorreta em 13, abstenção adequada em 5, afirmações sem apoio, falhas, p50/p95 e número de chamadas. Mostrar n e denominador em cada taxa; não prometer significância com amostra pequena.",
        "Comparar com metas aprovadas e explicar não atingidas. Separar recuperação de geração. Marcar ausência de medição como pendente, nunca zero."
      ],
      "evidencia_para_apresentar": [
        "Tabela baseline x RAG atual, referências e exemplos revisados."
      ],
      "criterio_de_sucesso": "36 linhas de resultado para uma rodada completa, 18 por condição; toda linha revisada, inclusive falhas; relatório reproduz tabelas a partir dos registros. Se incompleto, declarar e agendar recuperação até 13/12.",
      "risco": "alto",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 4,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Pessoas 1 e 3; desempate Pessoa 4"
    },
    {
      "id": "A12",
      "titulo": "Medir mapa e concorrência separadamente",
      "descricao": "Não misturar provedores ou confundir HTTP 200 com sucesso semântico.",
      "criterio_da_rubrica": [
        {
          "criterio": "Avaliação e resultados",
          "nivel": 2
        },
        {
          "criterio": "Demonstração",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "scripts/avaliar_concorrencia.py",
        "src/pontoativo_rag/rotas.py",
        "docs/apresentacao/resultados-mapa.md"
      ],
      "dependencias": [
        "A05",
        "A06"
      ],
      "instrucoes_exatas": [
        "Executar o script existente de concorrência com --usuarios 3 --rodadas 3 no ambiente de teste, se couber no teto D04; salvar stdout e configuração. Contar modos, além de falhas HTTP.",
        "Preparar uma busca direta do mapa e uma pergunta que exija classificador; confirmar por telemetria se chamou Gemma, sem forçar nome de rota pela interface. Registrar uma rodada fria e três aquecidas, separadamente.",
        "Não usar métricas de Dúvidas como prova de latência de Gemma. Se o classificador real estiver lento, documentar; demo principal pode usar atalho, identificado como tal."
      ],
      "evidencia_para_apresentar": [
        "Tabela separada para mapa e concorrência Gemini, com n, tempo e modo."
      ],
      "criterio_de_sucesso": "Registros mostram provedor correto ou nenhum para atalho; comando existente e saída bruta arquivados.",
      "risco": "medio",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 2,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Pessoa 1"
    },
    {
      "id": "A13",
      "titulo": "Coletar e demonstrar sinais de drift",
      "descricao": "Validar alertas sem inventar tráfego de produção.",
      "criterio_da_rubrica": [
        {
          "criterio": "Monitoramento, drift e retreino",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "experimentos/apresentacao/monitoramento/",
        "docs/apresentacao/drift.md"
      ],
      "dependencias": [
        "A08",
        "A09",
        "A06"
      ],
      "instrucoes_exatas": [
        "Coletar distâncias reais com E5/Chroma para conjuntos congelados A09, sem geração quando só a recuperação for necessária. Rotular fluxo recuperacao-controlada e não misturar com consultas reais Gemini.",
        "Para abstenção do app usar apenas eventos do app com mesmo fluxo/configuração; se não houver n suficiente, deixar esse sinal insuficiente.",
        "Executar monitor sobre referência, janela normal e janela deslocada. Guardar valores e alertas reais, não ajustar limiar para forçar resultado.",
        "Se não houver alerta nos dados reais, apresentar honestamente esse resultado e demonstrar o detector com fixture controlada identificada, sem chamar isso de drift observado em produção."
      ],
      "evidencia_para_apresentar": [
        "Gráfico/tabela de distribuição e execução do alerta, com origem dos dados."
      ],
      "criterio_de_sucesso": "Artefatos guardam referência, janela, n, D e configuração; teste sintético dispara e igualdade não dispara; periodicidade do monitor comprovada por dois timestamps.",
      "risco": "medio",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 2,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Pessoa 4"
    },
    {
      "id": "A14",
      "titulo": "Preparar demo ao vivo e recuperação",
      "descricao": "Fechar pré-requisitos reais antes do ensaio.",
      "criterio_da_rubrica": [
        {
          "criterio": "Demonstração",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "docs/apresentacao/demo.md",
        "src/pontoativo_rag/diagnostico.py"
      ],
      "dependencias": [
        "A05",
        "A11",
        "A12"
      ],
      "instrucoes_exatas": [
        "Reutilizar diagnóstico existente; rodá-lo após aprovação sabendo que cria diretórios e não valida tudo. Conferir separadamente índice não vazio, modelos, chave Gemini por chamada real, browser e rede.",
        "Roteiro principal: abrir mapa, buscar local, fazer pergunta textual do corpus em Dúvidas e abrir fonte. Aquecer serviços antes da sessão; resposta exibida deve ser gerada ao vivo, não colada de arquivo.",
        "Disparar pergunta na transição para a demo e explicar mapa durante a espera. Reservar até 120 s; em falha mostrar estado real e tentar uma vez se couber. Backup local continua ao vivo; vídeo não substitui nota 2.",
        "Congelar digest/config e dados de teste; evitar deploy ou mudanças do PLANO.md durante apresentação. Testar na mesma máquina e rede prevista."
      ],
      "evidencia_para_apresentar": [
        "Browser ao vivo, resposta e fonte verificável."
      ],
      "criterio_de_sucesso": "Dois ensaios completos do fluxo com execução real registrados; falhas e tempo anotados. Sem êxito ao vivo, critério continua em risco.",
      "risco": "alto",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 2,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Pessoa 1"
    },
    {
      "id": "A15",
      "titulo": "Montar slides e ensaiar os quatro integrantes",
      "descricao": "Apresentação com evidências e domínio técnico.",
      "criterio_da_rubrica": [
        {
          "criterio": "Comunicação e tempo",
          "nivel": 2
        },
        {
          "criterio": "Respostas às perguntas",
          "nivel": 2
        },
        {
          "criterio": "Problema e proposta",
          "nivel": 2
        },
        {
          "criterio": "Arquitetura",
          "nivel": 2
        }
      ],
      "arquivos_envolvidos": [
        "docs/apresentacao/slides.pdf",
        "docs/apresentacao/ensaio.md"
      ],
      "dependencias": [
        "A02",
        "A11",
        "A13",
        "A14"
      ],
      "instrucoes_exatas": [
        "Criar até 8 slides: problema/metas; arquitetura; demo; serving; monitoramento/drift; baseline/resultados; limitações; conclusão/perguntas. Fonte mínima proposta 24 pt, uma mensagem principal por slide.",
        "Usar somente resultados verificados e links/digests dos artefatos; aplicar roteiro de 15 min deste plano. Não converter metas em resultados nem apresentar fixture como produção.",
        "Fazer dois ensaios cronometrados em 13/12 e 14/12; pessoa 4 marca transições, todos respondem perguntas da lista. Trocar quem responde na segunda rodada para verificar domínio.",
        "No dia 14 congelar deck e imagem após conferir mudanças do PLANO.md; se houve alteração em arquivo compartilhado, repetir CI e smoke, sem replanejar funcionalidades daquele plano."
      ],
      "evidencia_para_apresentar": [
        "Slides finais, cronômetro e checklist de perguntas respondidas."
      ],
      "criterio_de_sucesso": "Ensaio termina em até 15 minutos incluindo reserva de perguntas; todos explicam seu bloco sem leitura e sem afirmações não comprovadas.",
      "risco": "baixo",
      "como_reverter": "Reverter somente o commit deste passo; preservar evidências brutas e alterações de terceiros.",
      "estimativa_de_esforco": {
        "horas_pessoa": 3,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio",
      "tipo": "humano",
      "responsavel": "Todas as pessoas"
    }
  ],
  "cronograma": [
    {
      "data": "2026-12-08",
      "tarefas": [
        "A01 [HUMANO]: abrir decisões",
        "A06: instrumentação após aprovação"
      ],
      "observacao": "Planejamento concluído nesta tarefa; implementação ainda não autorizada."
    },
    {
      "data": "2026-12-09",
      "tarefas": [
        "A01 [HUMANO]: fechar decisões",
        "A02: arquitetura",
        "A03: container",
        "A06: concluir",
        "A09 [HUMANO]: protocolo"
      ],
      "marco": "Protocolo e destino definidos."
    },
    {
      "data": "2026-12-10",
      "tarefas": [
        "A04: CI/entrega",
        "A07: métricas/alertas",
        "A10: executor"
      ],
      "marco": "Build publicado e ferramentas verificadas; resolver bloqueios de acesso."
    },
    {
      "data": "2026-12-11",
      "tarefas": [
        "A05 [HUMANO]: implantação",
        "A08: detector",
        "A10: concluir",
        "A11 [HUMANO]: iniciar execução"
      ],
      "marco": "Container real operando e baseline em coleta."
    },
    {
      "data": "2026-12-12",
      "tarefas": [
        "A11 [HUMANO]: revisão",
        "A12 [HUMANO]: mapa/concorrência",
        "A13 [HUMANO]: drift"
      ],
      "marco": "Evidências completas; corrigir falhas sem ocultar rodadas."
    },
    {
      "data": "2026-12-13",
      "tarefas": [
        "A14 [HUMANO]: demo",
        "A15 [HUMANO]: slides e ensaio 1"
      ],
      "marco": "Todos os oito critérios têm evidência ou risco explicitado."
    },
    {
      "data": "2026-12-14",
      "tarefas": [
        "A15 [HUMANO]: ensaio 2 e congelamento",
        "Reserva para repetir teste/medição afetados por correção"
      ],
      "marco": "Deck, digest, dados e evidências congelados; nenhum bônus antes disso."
    }
  ],
  "capacidade": {
    "esforco_base_horas_pessoa": 41,
    "observacao": "Soma de esforço estimado, não duração de calendário; confirmar disponibilidade individual. Espera de downloads, inferência e aprovação externa pode aumentar duração. Pessoas podem executar frentes independentes após aprovação; não foi delegada execução nesta tarefa.",
    "caminhos_criticos": [
      "A01 -> A03 -> A04 -> A05 -> A14 -> A15",
      "A01 -> A09 -> A10 -> A11 -> A14 -> A15",
      "A06 -> A07 -> A08 -> A13 -> A15"
    ],
    "contingencia": "Se qualquer evidência de nível 2 estiver pendente em 13/12, cancelar bônus. Não remover drift, baseline ou demo ao vivo para caber no prazo; registrar risco e priorizar o bloqueio."
  },
  "roteiro_15_minutos": [
    {
      "inicio": "00:00",
      "fim": "01:15",
      "quem": "Pessoa 1",
      "criterio": "Problema e proposta",
      "mostrar": "Slide público/problema/metas; diferenciar meta de resultado."
    },
    {
      "inicio": "01:15",
      "fim": "03:00",
      "quem": "Pessoa 2",
      "criterio": "Arquitetura",
      "mostrar": "Diagrama atual; ML E5 e LLMs; batch documentos x consulta online."
    },
    {
      "inicio": "03:00",
      "fim": "06:00",
      "quem": "Pessoa 1",
      "criterio": "Demonstração",
      "mostrar": "Ao vivo: enviar pergunta em Dúvidas, mostrar busca no mapa durante espera, abrir resposta e fonte. Sem resposta pré-gravada."
    },
    {
      "inicio": "06:00",
      "fim": "07:45",
      "quem": "Pessoa 2",
      "criterio": "Serving, automação e custo",
      "mostrar": "CI real, digest publicado, container ativo e volumes; explicar batch/online e limite de uma instância."
    },
    {
      "inicio": "07:45",
      "fim": "09:30",
      "quem": "Pessoa 4",
      "criterio": "Monitoramento, drift e retreino",
      "mostrar": "Painel, log e alerta; executar detector em janela congelada identificada como controlada. Não iniciar 30 inferências no palco."
    },
    {
      "inicio": "09:30",
      "fim": "11:30",
      "quem": "Pessoa 3",
      "criterio": "Avaliação e resultados",
      "mostrar": "Baseline x RAG com n, qualidade, abstenção, tempo e falhas; exemplo revisado."
    },
    {
      "inicio": "11:30",
      "fim": "12:30",
      "quem": "Pessoa 4",
      "criterio": "Monitoramento e comunicação",
      "mostrar": "Limitações, ação após drift e o que não foi comprovado."
    },
    {
      "inicio": "12:30",
      "fim": "13:00",
      "quem": "Pessoa 3",
      "criterio": "Problema e proposta / resultados",
      "mostrar": "Metas atingidas e não atingidas; fechamento honesto."
    },
    {
      "inicio": "13:00",
      "fim": "15:00",
      "quem": "Equipe, conforme tema",
      "criterio": "Respostas às perguntas",
      "mostrar": "Evidências de apoio; Pessoa 2 arquitetura/infra, 3 avaliação, 4 monitoramento, 1 produto/demo."
    }
  ],
  "perguntas_tecnicas": [
    {
      "id": "Q01",
      "pergunta": "Qual problema e para quem?",
      "resposta_curta": "Ajudar pessoas a encontrar espaços esportivos no DF e consultar informações documentais com fontes. Critérios quantitativos serão fixados em A01.",
      "fontes": [
        "README.md"
      ],
      "limitacao_a_admitir": "Dados não confirmam disponibilidade atual."
    },
    {
      "id": "Q02",
      "pergunta": "Onde há ML e onde há LLM?",
      "resposta_curta": "E5 transforma textos em vetores; Gemma e Gemini classificam ou geram/validam texto conforme o fluxo.",
      "fontes": [
        "src/pontoativo_rag/embeddings.py",
        "src/pontoativo_rag/chat.py"
      ],
      "limitacao_a_admitir": "Não treinamos um modelo próprio aqui."
    },
    {
      "id": "Q03",
      "pergunta": "Todo pedido no mapa chama Gemma?",
      "resposta_curta": "Não. Há atalhos por regras; outras perguntas passam pelo classificador e podem seguir ao RAG.",
      "fontes": [
        "src/pontoativo_rag/chat.py"
      ],
      "limitacao_a_admitir": "Rapidez do atalho não mede velocidade do LLM."
    },
    {
      "id": "Q04",
      "pergunta": "Qual Gemini é usado?",
      "resposta_curta": "Chat.documents fixa gemini-3.5-flash-lite para Dúvidas textuais; GeminiClient recebe esse valor da configuração.",
      "fontes": [
        "src/pontoativo_rag/chat.py",
        "src/pontoativo_rag/clientes_llm.py"
      ],
      "limitacao_a_admitir": "Identificador no código não prova disponibilidade da API; executar teste real."
    },
    {
      "id": "Q05",
      "pergunta": "Cartazes usam Gemini?",
      "resposta_curta": "A leitura visual usa Ollama; o cliente textual segue o provedor geral. Com ollama, também é local.",
      "fontes": [
        "src/pontoativo_rag/chat.py"
      ],
      "limitacao_a_admitir": "A substituição por Gemini é específica de Dúvidas textuais."
    },
    {
      "id": "Q06",
      "pergunta": "Como funciona a recuperação?",
      "resposta_curta": "E5 gera embeddings, Chroma busca segmentos e o recuperador agrega chunks, com ordenação híbrida e expansão de candidatos.",
      "fontes": [
        "src/pontoativo_rag/recuperacao.py",
        "src/pontoativo_rag/recursos.py"
      ],
      "limitacao_a_admitir": "Busca lexical BM25 independente é opção experimental, não presumir ativa."
    },
    {
      "id": "Q07",
      "pergunta": "Qual papel do top_k e da distância?",
      "resposta_curta": "O padrão é quatro chunks; distância cosseno menor significa maior proximidade, não probabilidade de resposta correta.",
      "fontes": [
        "src/pontoativo_rag/configuracao.py",
        "src/pontoativo_rag/recuperacao.py"
      ],
      "limitacao_a_admitir": "Limiar depende do embedding e deve ser recalibrado."
    },
    {
      "id": "Q08",
      "pergunta": "O que é batch e o que é online?",
      "resposta_curta": "Documentos e índice são preparados em lote; embedding da pergunta, busca, análise e resposta ocorrem por consulta.",
      "fontes": [
        "src/pontoativo_rag/embeddings.py",
        "src/pontoativo_rag/agentes/coordenador.py"
      ],
      "limitacao_a_admitir": "Reindexação não é retreino."
    },
    {
      "id": "Q09",
      "pergunta": "Como evita inventar respostas?",
      "resposta_curta": "Há recuperação, citações e análise/validação, com uma correção por padrão; evidência insuficiente pode produzir abstenção.",
      "fontes": [
        "src/pontoativo_rag/agentes/coordenador.py"
      ],
      "limitacao_a_admitir": "Validação reduz risco, não garante verdade."
    },
    {
      "id": "Q10",
      "pergunta": "O que acontece se Gemini falhar?",
      "resposta_curta": "Há uma repetição específica para HTTP 503 dentro do prazo; falha de geração em Dúvidas pode mostrar trechos recuperados.",
      "fontes": [
        "src/pontoativo_rag/clientes_llm.py",
        "src/pontoativo_rag/chat.py"
      ],
      "limitacao_a_admitir": "Não há garantia de sucesso nem fallback automático para outro provedor."
    },
    {
      "id": "Q11",
      "pergunta": "Como limita concorrência?",
      "resposta_curta": "Semáforos e fila por endpoint no processo, com orçamento de chamadas, caracteres e tempo; Dúvidas usa limite próprio.",
      "fontes": [
        "src/pontoativo_rag/execucao.py",
        "src/pontoativo_rag/chat.py"
      ],
      "limitacao_a_admitir": "Não é limite global distribuído; timeout não garante cancelamento remoto."
    },
    {
      "id": "Q12",
      "pergunta": "Qual baseline foi usado?",
      "resposta_curta": "O histórico usa Llama 3.2 3B; A10/A11 prevê Gemini cauteloso sem fontes versus o mesmo modelo com fluxo atual.",
      "fontes": [
        "experimentos/avaliacao-rag/relatorios/relatorio_comparacao_sem_rag.md"
      ],
      "limitacao_a_admitir": "Não apresentar a comparação nova como feita antes de A11."
    },
    {
      "id": "Q13",
      "pergunta": "O que mede recall@4?",
      "resposta_curta": "Proporção das fontes relevantes do gabarito presentes nos chunks recuperados, média entre perguntas respondíveis.",
      "fontes": [
        "src/pontoativo_rag/avaliacao.py"
      ],
      "limitacao_a_admitir": "Não mede correção da resposta nem precisão de todos os chunks."
    },
    {
      "id": "Q14",
      "pergunta": "Suporte factual automático prova resposta correta?",
      "resposta_curta": "Não. O avaliador histórico usa sobreposição de termos e cobertura de citações; revisão humana é necessária.",
      "fontes": [
        "src/pontoativo_rag/avaliacao.py",
        "experimentos/avaliacao-rag/atual/revisao_humana_rag.md"
      ],
      "limitacao_a_admitir": "Revisão E5 histórica está pendente."
    },
    {
      "id": "Q15",
      "pergunta": "Como são calculados p50 e p95?",
      "resposta_curta": "No script de concorrência, p50 é mediana e p95 é o elemento ceil(0,95*n) da lista ordenada.",
      "fontes": [
        "scripts/avaliar_concorrencia.py"
      ],
      "limitacao_a_admitir": "Amostras pequenas produzem quantis instáveis; HTTP 200 pode conter falha de geração."
    },
    {
      "id": "Q16",
      "pergunta": "O que conta como drift?",
      "resposta_curta": "Mudança da distribuição de consultas/recuperação ou comportamento em relação à referência, investigada por versão e fluxo. A08 prevê detector.",
      "fontes": [
        "src/pontoativo_rag/recuperacao.py",
        "scripts/avaliar_concorrencia.py"
      ],
      "limitacao_a_admitir": "Detector ainda não existe na inspeção; lentidão e HTTP 503 não são drift. Demonstração controlada não prova drift de produção."
    },
    {
      "id": "Q17",
      "pergunta": "Como atualizam conhecimento?",
      "resposta_curta": "Atualizam fontes/catalogo e executam ingestão para reconstruir índice e manifesto; validam novamente respostas.",
      "fontes": [
        "scripts/azure-iniciar.sh",
        "src/pontoativo_rag/versionamento.py"
      ],
      "limitacao_a_admitir": "Não é fine-tuning; aprovação de atualização automática não está neste escopo."
    },
    {
      "id": "Q18",
      "pergunta": "O deploy já está automatizado?",
      "resposta_curta": "Há CI e guia de integração Azure/GitHub; não foi comprovada execução de CD. A04/A05 produzirão execução real e digest.",
      "fontes": [
        ".github/workflows/ci.yml",
        "docs/implantacao-azure.md"
      ],
      "limitacao_a_admitir": "Não mostrar guia como evidência de deploy bem-sucedido."
    },
    {
      "id": "Q19",
      "pergunta": "Quanto custa e por que local mais API?",
      "resposta_curta": "Gemma exige máquina e recursos locais; Gemini depende de consumo e cota da API; E5/Chroma também consomem memória e armazenamento.",
      "fontes": [
        "src/pontoativo_rag/recursos.py",
        "src/pontoativo_rag/clientes_llm.py"
      ],
      "limitacao_a_admitir": "Sem medição/fatura não afirmar custo zero nem valor por consulta; comparar custos é bônus."
    },
    {
      "id": "Q20",
      "pergunta": "Quais limitações principais?",
      "resposta_curta": "Fontes podem estar datadas; amostras pequenas; APIs podem falhar; fila é por processo; revisão automática pode errar.",
      "fontes": [
        "README.md",
        "src/pontoativo_rag/execucao.py",
        "experimentos/comparacao-modelos/issue-51.md"
      ],
      "limitacao_a_admitir": "Admitir metas não atingidas e não extrapolar a amostra para todos os usuários."
    }
  ],
  "opcionais_nivel_3": [
    {
      "id": "B01",
      "criterio": "Demonstração",
      "titulo": "Mostrar modo degradado",
      "dependencias": [
        "A14"
      ],
      "risco": "baixo",
      "tipo": "humano",
      "descricao": "Bônus somente após concluir os itens de nível 2.",
      "criterio_da_rubrica": {
        "criterio": "Demonstração",
        "nivel": 3
      },
      "arquivos_envolvidos": [
        "docs/apresentacao/demo.md",
        "docs/apresentacao/ensaio.md"
      ],
      "instrucoes_exatas": [
        "Em instância isolada, simular indisponibilidade do cliente com stub de teste; mostrar mensagem e fontes, depois restaurar. Identificar simulação. Não revogar chave real nem derrubar serviço compartilhado."
      ],
      "evidencia_para_apresentar": "Resposta degradada ao vivo e retorno ao funcionamento.",
      "criterio_de_sucesso": "Artefato ou demonstração revisado por dois integrantes, baseado em evidências, sem exceder 15 minutos no ensaio.",
      "como_reverter": "Remover apenas o bônus do roteiro e reverter seu commit, preservando evidências.",
      "estimativa_de_esforco": {
        "horas_pessoa": 0.5,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio"
    },
    {
      "id": "B02",
      "criterio": "Arquitetura / Problema e proposta",
      "titulo": "Justificar escolhas e alternativas",
      "dependencias": [
        "A02"
      ],
      "risco": "baixo",
      "tipo": "documentacao",
      "descricao": "Bônus somente após concluir os itens de nível 2.",
      "criterio_da_rubrica": {
        "criterio": "Arquitetura / Problema e proposta",
        "nivel": 3
      },
      "arquivos_envolvidos": [
        "docs/apresentacao/slides.pdf",
        "docs/apresentacao/ensaio.md"
      ],
      "instrucoes_exatas": [
        "Adicionar notas de fala: embeddings para busca semântica; LLM para linguagem e síntese com fontes; comparar regras/busca lexical/chat sem RAG. Explicar que o mapa já usa regras onde bastam."
      ],
      "evidencia_para_apresentar": "Uma tabela de trade-offs baseada no código.",
      "criterio_de_sucesso": "Artefato ou demonstração revisado por dois integrantes, baseado em evidências, sem exceder 15 minutos no ensaio.",
      "como_reverter": "Remover apenas o bônus do roteiro e reverter seu commit, preservando evidências.",
      "estimativa_de_esforco": {
        "horas_pessoa": 0.5,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio"
    },
    {
      "id": "B03",
      "criterio": "Serving, automação e custo",
      "titulo": "Comparar custo e construir versus comprar",
      "dependencias": [
        "A11",
        "A05"
      ],
      "risco": "baixo",
      "tipo": "documentacao",
      "descricao": "Bônus somente após concluir os itens de nível 2.",
      "criterio_da_rubrica": {
        "criterio": "Serving, automação e custo",
        "nivel": 3
      },
      "arquivos_envolvidos": [
        "docs/apresentacao/slides.pdf",
        "docs/apresentacao/resultados.md"
      ],
      "instrucoes_exatas": [
        "Consultar preços oficiais na data de execução e registrar links/data; usar consumo medido ou fatura. Se só houver estimativa, rotular fórmula e hipóteses. Comparar operar Ollama com consumir API e manter RAG próprio com serviço gerenciado. Não prometer nota 3 apenas por tabela: exige também deploy automatizado reprodutível."
      ],
      "evidencia_para_apresentar": "Tabela custos medidos/estimados e trade-offs.",
      "criterio_de_sucesso": "Artefato ou demonstração revisado por dois integrantes, baseado em evidências, sem exceder 15 minutos no ensaio.",
      "como_reverter": "Remover apenas o bônus do roteiro e reverter seu commit, preservando evidências.",
      "estimativa_de_esforco": {
        "horas_pessoa": 1.5,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio"
    },
    {
      "id": "B04",
      "criterio": "Avaliação e resultados",
      "titulo": "Analisar erros ligados às metas",
      "dependencias": [
        "A11"
      ],
      "risco": "baixo",
      "tipo": "humano",
      "descricao": "Bônus somente após concluir os itens de nível 2.",
      "criterio_da_rubrica": {
        "criterio": "Avaliação e resultados",
        "nivel": 3
      },
      "arquivos_envolvidos": [
        "docs/apresentacao/slides.pdf",
        "docs/apresentacao/resultados.md"
      ],
      "instrucoes_exatas": [
        "Escolher exemplos reais de erro e limitação, identificar recuperação, geração, validação ou infraestrutura e relacionar à meta correspondente; não esconder erros da tabela principal."
      ],
      "evidencia_para_apresentar": "Dois exemplos anotados com fontes.",
      "criterio_de_sucesso": "Artefato ou demonstração revisado por dois integrantes, baseado em evidências, sem exceder 15 minutos no ensaio.",
      "como_reverter": "Remover apenas o bônus do roteiro e reverter seu commit, preservando evidências.",
      "estimativa_de_esforco": {
        "horas_pessoa": 0.5,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio"
    },
    {
      "id": "B05",
      "criterio": "Comunicação / Respostas às perguntas",
      "titulo": "Distribuir respostas e discutir limitações",
      "dependencias": [
        "A15"
      ],
      "risco": "baixo",
      "tipo": "humano",
      "descricao": "Bônus somente após concluir os itens de nível 2.",
      "criterio_da_rubrica": {
        "criterio": "Comunicação / Respostas às perguntas",
        "nivel": 3
      },
      "arquivos_envolvidos": [
        "docs/apresentacao/slides.pdf",
        "docs/apresentacao/ensaio.md"
      ],
      "instrucoes_exatas": [
        "No ensaio, cada pessoa responde tema próprio e um de outra área; admitir desconhecido e apontar evidência."
      ],
      "evidencia_para_apresentar": "Participação dos quatro integrantes.",
      "criterio_de_sucesso": "Artefato ou demonstração revisado por dois integrantes, baseado em evidências, sem exceder 15 minutos no ensaio.",
      "como_reverter": "Remover apenas o bônus do roteiro e reverter seu commit, preservando evidências.",
      "estimativa_de_esforco": {
        "horas_pessoa": 0.5,
        "natureza": "estimativa"
      },
      "modelo_sugerido": "medio"
    }
  ],
  "fora_do_prazo_nivel_3": "Não priorizar A/B, canário, shadow em produção, retreino automático ou migração distribuída nesta semana. Não fingir implementação para sustentar nível 3.",
  "checklist_aprovacao_final": [
    "Oito critérios vinculados a evidência real e acessível.",
    "CI/CD, container e serviços comprovados por execução, não por leitura de configuração.",
    "Baseline atual revisado, com limites e amostra explícitos.",
    "Logs, métricas, alerta e detector de drift demonstrados; dados simulados identificados.",
    "Demo principal ao vivo ensaiada e apresentação <=15 min.",
    "Nenhum item do PLANO.md replanejado; mudanças concorrentes respeitadas."
  ]
}
```
