# Plano de implementação do PontoAtivo

```json
{
  "estado_verificado": {
    "divergencias": [
      "O catálogo do mapa (site/data/locais.js) já tem o campo ownership. Cruzando os IDs da agenda, há 3.108 registros públicos, 8 privados e 1 social. O exportador da agenda descarta a classificação: site/data/locais-encontros.json contém apenas id, nome e regiao.",
      "O SQLite local dados/encontros.sqlite3 tem 13 tabelas, falta map_contributions e falta users.gender_visible. O código atual cria a tabela e acrescenta a coluna na inicialização. O esquema foi lido com sqlite3 -readonly, sem inicializar a aplicação e sem consultar registros pessoais. O banco local não verifica o esquema do ambiente publicado.",
      "tests/javascript/chat.mjs já verifica a sintaxe de app.js, encontros.js e amigos.js, além de exercitar o chat. A CI também verifica a sintaxe de scripts e a atualização do catálogo da agenda. A lacuna é cobertura funcional de mapa e encontros.",
      "Além da admissão de inferência descrita em docs/refatoracao-codigo.md, os limites HTTP e de contribuições são locais ao processo. As tentativas de autenticação são outra categoria: já usam a tabela SQLite login_attempts."
    ],
    "confirmacoes": [
      "site/app.js tem 1.187 linhas e site/encontros.js tem 979. index.html usa scripts tradicionais. chat.js usa nomes do escopo global de app.js, e mapa, agenda e outras telas também se comunicam por eventos pa:* e por window.",
      "Há nove except Exception em src. Quatro em web.py registram apenas a classe do erro, alertas_clima.py usa logger.exception, coleta.py e a avaliação em rotas.py colocam a falha no resultado, carregamento.py encadeia a exceção e o aquecimento em rotas.py descarta a falha com pass.",
      "O bloqueio bilateral já filtra a agenda geral autenticada e impede nova participação quando existe bloqueio com membro do encontro. O fluxo será reutilizado como está. moderacao.py filtra linguagem e não há rotas, tabelas nem interface de denúncia dos encontros.",
      "A criação valida o ID no catálogo da agenda. O campo publico da API indica o público participante, não o tipo do local. Não há confirmação de local público. A administração atual consulta perfis e contribuições e a conta admin fica fora das operações sociais.",
      "A exclusão de conta já existe com confirmação de senha, transação de exclusão e limpeza do cookie. Há avisos pontuais de privacidade no site, sem política dedicada."
    ]
  },
  "inventario_privacidade": {
    "sqlite": [
      "users: ID, usuário de login, apelido, faixa etária, senha derivada com scrypt e sal, gênero e opção de exibir gênero no perfil. preferences: esportes e região preferidos. A conta não tem coluna de e-mail nem GPS.",
      "sessions: hash SHA-256 do token, ID da conta e vencimento. O token de sessão fica no cookie pa_session por até sete dias. login_attempts: chave derivada de IP e login, ou de IP, finalidade e ID, contagem e vencimento. Falhas nascem com validade de 15 minutos; linhas vencidas são limpas nas rotinas de autenticação.",
      "events: organizador, ID do local cadastrado, esporte, início, nível, faixa etária, formato, capacidade, público participante e estado de cancelamento. members vincula contas e encontros; event_requests guarda a chave de repetição, o vínculo e o JSON da publicação.",
      "friendships: IDs das duas pessoas e de quem pediu, estado e data. notas: IDs de quem deu e recebeu, estrelas e data de atualização. blocks: IDs das duas contas e data. O banco associa as notas a quem as deu; as outras pessoas recebem agregados, não a autoria.",
      "inscricoes_push: endpoint, conta e JSON da inscrição do navegador. previsoes_encontros: assinatura da previsão por encontro. avisos_clima: encontro, conta participante e data de atualização.",
      "map_contributions, no esquema atual: data, ID e nome do local, tipo da sugestão, respostas sobre acessibilidade, observações, registro de consentimento e foto opcional processada. A contribuição não tem vínculo de conta, mesmo quando foi enviada em sessão autenticada."
    ],
    "fora_do_sqlite": [
      "O navegador guarda tamanho de fonte, opções de acessibilidade e IDs de avisos de amizade vistos em localStorage. A conta usa cookie de sessão. A exclusão não equivale a limpar todo o armazenamento do dispositivo.",
      "O navegador pede GPS quando a pessoa usa funções de proximidade ou percurso. A proximidade usa a posição no navegador. No percurso, a posição de origem vai no corpo de POST /api/rota e é encaminhada ao openrouteservice. O código usa também cache de serviços em memória. O SQLite de contas não persiste a posição do aparelho. Região preferida e local do encontro são dados distintos.",
      "O formulário geral de contribuição encaminha perfil, e-mail, local e mensagem para a caixa do projeto via Gmail, quando configurado. O envio de contribuições tem contadores de IP em memória. O serviço HTTP usa o IP para limites e os registros HTTP podem conter dados de acesso. Retenção de logs, caixa postal e backups no ambiente publicado precisa ser confirmada.",
      "A busca de endereço do assistente consulta Nominatim. Mapa base e bibliotecas carregam recursos externos. Clima e feriados consultam Open-Meteo e BrasilAPI. Links de rota podem abrir Google Maps ou Waze. Perguntas e cartazes passam pelo servidor e pelo provedor de inferência configurado para cada fluxo. Confirmar provedor efetivo, destinatários e retenção do ambiente publicado antes de descrever essas práticas na política."
    ],
    "exclusao_atual": [
      "A exclusão remove o cadastro, sessões, preferências, inscrição push, vínculos de participação e chaves de publicação da pessoa, além de amizades, notas e bloqueios que a envolvem.",
      "Remove os encontros que a pessoa organizou, inclusive participações de terceiros nesses encontros, chaves de publicação, assinaturas de previsão e avisos correspondentes. Nos encontros de terceiros, remove o vínculo e os avisos da pessoa que saiu do sistema. Os encontros de terceiros e dados desvinculados permanecem.",
      "Não há exclusão associada de sugestões do mapa, e-mails enviados, logs ou cópias externas. A checagem de senha limpa chaves vencidas e a chave da operação bem-sucedida; pode deixar outras chaves de proteção até vencerem e serem limpas. Também não há limpeza geral de localStorage, revogação garantida em serviços de terceiros nem garantia de eliminação de backups pelo fluxo atual."
    ],
    "fontes": [
      "src/pontoativo_rag/persistencia.py, contas.py, encontros.py, amigos.py, push_clima.py, alertas_clima.py, contribuicoes.py, servicos_externos.py, configuracao.py e web.py",
      "site/app.js, site/chat.js, site/amigos.js e site/encontros.js",
      "dados/encontros.sqlite3, inspeção somente de esquema"
    ]
  },
  "passos": [
    {
      "id": "E1",
      "titulo": "Persistir denúncias vinculadas a encontros",
      "descricao": "Criar fila privada de relatos sobre um encontro e integrar suas exclusões ao comportamento já existente.",
      "arquivos_envolvidos": [
        "src/pontoativo_rag/persistencia.py",
        "src/pontoativo_rag/denuncias.py (novo)",
        "tests/pontoativo_rag/test_denuncias.py (novo)"
      ],
      "dependencias": [],
      "instrucoes_exatas": [
        "Criar event_reports com id TEXT PK gerado por uuid4().hex, event_id e reporter_id TEXT NOT NULL com FKs para events/users e ON DELETE CASCADE, reason TEXT com CHECK para conduta, local, spam, outro, details TEXT NOT NULL DEFAULT '', created_at INTEGER em segundos UTC e UNIQUE(event_id, reporter_id). Indexar created_at para expurgo.",
        "Criar event_report_reviews com event_id TEXT PK referenciando events com ON DELETE CASCADE, decision com CHECK para arquivar ou cancelar, reviewed_at INTEGER UTC. Indexar a junção pela chave única de relatos. Manter dados e revisão separados para nunca perder a unicidade ao tratar um relato.",
        "Implementar purga de relatos com created_at menor ou igual a agora menos 90 dias. Revisões sem relatos e sem registro de cancelamento são removidas no expurgo; revisões com registro de cancelamento permanecem. Executar no início das operações de denúncia e revisão em transação própria, inclusive quando a operação seguinte for rejeitada. Incluir função para manutenção diária independente de tráfego no passo E4.",
        "Não guardar nome, endereço pessoal, IP, anexo, credencial nem cópia do perfil na denúncia. Exclusão de quem reportou apaga seus relatos por FK e o expurgo recolhe revisões vazias sem cancelamento. Exclusão de quem organizou apaga denúncias e revisão ao apagar o encontro."
      ],
      "criterio_de_sucesso": "Em banco temporário novo e em fixture com esquema anterior, inicializar duas vezes sem perda de dados. Testar FKs com a exclusão de conta real, limites de 89/90 dias e preservação de relatos de terceiros sobre encontros que permanecem. Rodar uv run --frozen python -m pytest -q tests/pontoativo_rag/test_denuncias.py. Revisões sem relatos e sem registro de cancelamento são removidas no expurgo; revisões com registro de cancelamento permanecem.",
      "risco": "alto",
      "como_reverter": "Reverter a integração e deixar as tabelas aditivas inativas. Remover tabelas somente com autorização explícita sobre os dados já coletados.",
      "modelo_sugerido": "forte",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "12 testes passaram em tests/pontoativo_rag/test_denuncias.py, incluindo migração de esquema anterior, exclusão, limites de expurgo e retenção das decisões de cancelamento. O motivo livre é aceito por decisão do usuário e não é automaticamente preenchido com o relato."
    },
    {
      "id": "E2",
      "titulo": "Receber e priorizar denúncias",
      "descricao": "Permitir relatos de quem consta no encontro, com prioridade por número de pessoas distintas.",
      "arquivos_envolvidos": [
        "src/pontoativo_rag/denuncias.py",
        "src/pontoativo_rag/web.py",
        "src/pontoativo_rag/encontros.py",
        "tests/pontoativo_rag/test_denuncias.py",
        "tests/pontoativo_rag/test_web_encontros.py"
      ],
      "dependencias": [
        "E1"
      ],
      "instrucoes_exatas": [
        "Adicionar POST /api/encontros/{id}/denuncias no despacho de mutate após check_origin e social_user. Receber JSON {motivo, detalhes?, pessoa_id?}, com corpo de até 8 KiB. Validar a pessoa indicada como participante atual ou anterior do encontro e diferente da pessoa denunciante. Motivo deve ser um dos quatro valores de E1. Detalhes são texto opcional com até 500 caracteres após trim e sem NUL. Rejeitar campos extras.",
        "Dentro de uma transação, consultar o encontro e members ou former_members com o ID da sessão. Autorizar membro atual ou ex-participante, inclusive organizador, em encontro futuro ou iniciado há até 30 dias, inclusive cancelado. Usar 404 para inexistente ou sem vínculo e 409 para janela vencida. Não consultar relações de bloqueio para autorizar relato.",
        "Se já existe relato da mesma conta para aquele encontro, responder 409 sem substituir texto nem incrementar contagem. Se a revisão atual existe, também responder 409, com mensagem de caso já analisado. Fazer as duas verificações e a inserção na mesma transação imediata; a restrição UNIQUE é a garantia final. Responder 201 {recebida: true} sem expor contagem ou autoria.",
        "Calcular elegibilidade e se a própria conta já denunciou na visão autenticada dos seus encontros, com os campos posso_denunciar e ja_denunciei. Não devolver contagem ou identidade em respostas sociais. Apresentar todo primeiro relato na fila. A partir de 3 relatos ativos de contas distintas, apenas elevar prioridade. Sem cancelamento, suspensão, ocultação ou aviso automático."
      ],
      "criterio_de_sucesso": "Testar origem, sessão, seleção de membro, saída prévia, prazo, duplicata simultânea, validação do corpo, 3 contas distintas e permanência do encontro. Conferir que a API social só indica elegibilidade e o relato da própria conta.",
      "risco": "alto",
      "como_reverter": "Remover rota e campos da visão enquanto mantém as tabelas e a leitura administrativa para tratar relatos já recebidos.",
      "modelo_sugerido": "forte",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "39 testes passaram em tests/pontoativo_rag/test_denuncias.py e test_web_encontros.py, incluindo autenticação, origem, participantes e ex-participantes, prazo, dados inválidos, duplicata concorrente, prioridade com três relatos e privacidade da visão."
    },
    {
      "id": "E3",
      "titulo": "Consultar e resolver relatos na administração",
      "descricao": "Entregar fila privada com decisão humana e cancelamento explícito quando necessário.",
      "arquivos_envolvidos": [
        "src/pontoativo_rag/denuncias.py",
        "src/pontoativo_rag/web.py",
        "src/pontoativo_rag/encontros.py",
        "tests/pontoativo_rag/test_denuncias.py",
        "tests/pontoativo_rag/test_web_encontros.py"
      ],
      "dependencias": [
        "E2"
      ],
      "instrucoes_exatas": [
        "Proteger GET /api/admin/denuncias e POST /api/admin/denuncias/{event_id}/resolucao com require_admin. No POST manter check_origin e exigir corpo {decisao: arquivar|cancelar}. Esta rota é a exceção explícita ao papel atual de consulta; não alterar social_user nem habilitar outras operações para admin.",
        "No GET agrupar pendências por encontro e ordenar por prioridade (>= 3), data do primeiro relato mais antiga, ID. Paginar 20 por página com parâmetro pagina inteiro >= 1, devolver tem_mais. Mostrar ID do encontro, apelido do organizador, local, data, estado, quantidade e prioridade. Fornecer GET /api/admin/denuncias/{event_id} com dados do encontro, ação registrada e todos os relatos ordenados por data e ID, incluindo IDs internos dos relatores, motivo e detalhes, sem expor login ou hash de senha. Marcar respostas HTTP administrativas como Cache-Control: no-store.",
        "Na mesma transação da decisão, exigir encontro e pelo menos um relato ativo. Arquivar registra a decisão sem mudar o encontro. Cancelar só se ainda futuro e não cancelado; usar a mesma atualização cancelled=1 já aplicada pela agenda, em helper compartilhado que receba a conexão, mantendo a autorização atual em Meetings.cancelar. Mesma decisão e mesmo motivo retorna 200 sem novo efeito, registro, notificação ou mudança de data e autor. Mesma decisão com motivo diferente ou decisão diferente retorna 409 sem alterar o registro. O corpo não pode expor texto dos relatos nem identidade de quem denunciou. Correção de motivo fica fora da v1.",
        "Suprimir pendências resolvidas da fila e manter o detalhe acessível até a purga. Usar 404 para casos sem relatos. Não enviar mensagens nem criar bloqueios. O cancelamento aparece pelos mecanismos já existentes de estado e listagem da agenda."
      ],
      "criterio_de_sucesso": "Testar 401, 403 e origem inválida, prioridade e ordem entre empates, paginação sem omissões em dados estáveis, arquivamento e cancelamento transacional, repetição e conflito entre decisões, ausência de dados privados para público e participantes e proteção do cancelamento social existente. Repetição idêntica retorna 200 sem novo efeito; outro motivo ou outra decisão retorna 409 preservando registro, data, autor e avisos, sem revelar texto de relatos nem identidade de quem denunciou. Correção de motivo fica fora da v1.",
      "risco": "alto",
      "como_reverter": "Desativar o POST administrativo e manter a consulta até tratar pendências. Reverter código não reabre eventos já cancelados.",
      "modelo_sugerido": "forte",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "62 testes passaram nas suítes test_denuncias.py, test_web_encontros.py e test_amigos.py. Repetições idênticas preservam decisão, data, autor, encontro, relatos e avisos; alteração de motivo ou decisão retorna 409 sem vazar identidade ou texto. Fila, prioridade, ordenação, paginação, arquivamento, permissões e origem foram verificadas."
    },
    {
      "id": "E4",
      "titulo": "Ligar denúncia à agenda e à rotina de atendimento",
      "descricao": "Entregar interface de relato, fila de administração e instruções de operação.",
      "arquivos_envolvidos": [
        "site/index.html",
        "site/encontros.js",
        "site/styles.css",
        "docs/moderacao-encontros.md (novo)",
        "scripts/expurgar_denuncias.py (novo)"
      ],
      "dependencias": [
        "E3"
      ],
      "instrucoes_exatas": [
        "Nos cartões da agenda autenticada mostrar Denunciar encontro quando posso_denunciar, ou Denúncia recebida quando ja_denunciei. Abrir dialog com motivo e detalhes opcionais, informar tratamento reservado, pedir que não inclua contatos nem endereços pessoais. Usar o cliente api existente, desabilitar envio durante espera, preservar texto em erro e confirmar sucesso com mensagem anunciada pelo leitor de tela. Restaurar foco ao fechar.",
        "Adicionar seção administrativa acessível pelo menu do admin e regulada pela sessão. Mostrar fila, detalhe e comandos Arquivar e Cancelar encontro, com confirmação para cancelar. Renderizar dados de relatos via textContent. Limpar lista e detalhe ao perder a sessão e descartar respostas de uma consulta administrativa anterior.",
        "Criar script de manutenção com --db obrigatório que abra SQLite existente em modo leitura e escrita sem criação, sem inicialização do esquema nem migrações. Abortar com mensagem clara se o arquivo ou as tabelas esperadas não existirem. Executar expurgo em transação e imprimir apenas contagens. Oferecer --dry-run, contando e revertendo a transação. Documentar operação diária e revisão das pendências, triagem prioritária a partir de 3 relatos, decisão humana, orientação de não repassar identidade e canal operacional."
      ],
      "criterio_de_sucesso": "Com banco temporário e duas sessões, reproduzir criação, participação, relato, bloqueio de segundo envio e resolução na fila admin. Simular erro e teclado. Rodar o script em cópia de teste com relatos vencidos e recentes e verificar que só os vencidos somem. Confirmar que banco ausente não é criado, tabelas ausentes geram erro, sqlite_master permanece igual, --dry-run não altera dados, só relatos vencidos são apagados e cancelamentos permanecem.",
      "risco": "medio",
      "como_reverter": "Retirar entrada pública da interface e preservar acesso de atendimento e rotina de retenção enquanto houver relatos.",
      "modelo_sugerido": "medio",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "42 testes de denúncias e API passaram, incluindo --dry-run, esquema inalterado, arquivos e tabelas ausentes, retenção e expurgo. Em navegador com servidor e conta fictícios, formulário foi aberto com Enter, motivo ausente recebeu validação nativa com foco, falha HTTP 503 foi exibida em role=status mantendo texto, e Esc devolveu foco ao botão. Fluxo de publicação, denúncia, duplicata e resolução foi verificado anteriormente em banco temporário."
    },
    {
      "id": "E5",
      "titulo": "Levar a classificação do mapa à agenda",
      "descricao": "Exportar o campo que o mapa já possui e evitar rótulo público por padrão.",
      "arquivos_envolvidos": [
        "curadoria/ferramentas/exportar-locais-encontros.mjs",
        "site/data/locais-encontros.json"
      ],
      "dependencias": [],
      "instrucoes_exatas": [
        "Incluir ownership na saída com os valores public, private, social e unknown. Converter campo ausente ou fora da enumeração para unknown. Preservar a exclusão de parquinhos e a validação de IDs duplicados incluindo a classificação.",
        "Regenerar o arquivo estático pelo exportador. Usar o campo original de locais.js e nunca o fallback visual de app.js para inferir que um local é público. Não alterar a fonte de curadoria.",
        "Informar no console a quantidade de locais com ownership unknown. A ausência de classificação não autoriza novas publicações."
      ],
      "criterio_de_sucesso": "Rodar node curadoria/ferramentas/exportar-locais-encontros.mjs duas vezes e comparar resultados. Os 3.117 IDs atuais permanecem e os oito privados e o social mantêm a classificação. Um registro sem metadado em fixture resulta em unknown.",
      "risco": "baixo",
      "como_reverter": "Reverter exportador e saída gerada junto com E6 se a validação dependente já estiver ativa.",
      "modelo_sugerido": "medio",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "Duas execuções geraram SHA-256 idêntico; os 3.117 IDs e ordem originais foram preservados. Contagem: 3.108 públicos, 8 privados, 1 social, 0 desconhecidos. Fixture Node confirma campos ausentes/inválidos como unknown e exibe contagem."
    },
    {
      "id": "E6",
      "titulo": "Confirmar local público ao publicar",
      "descricao": "Não aceitar novos encontros em local sem classificação pública explícita e distinguir declaração do organizador de informação do catálogo.",
      "arquivos_envolvidos": [
        "src/pontoativo_rag/persistencia.py",
        "src/pontoativo_rag/encontros.py",
        "site/index.html",
        "site/encontros.js",
        "site/app.js",
        "site/chat.js",
        "tests/pontoativo_rag/test_encontros.py",
        "tests/pontoativo_rag/test_web_encontros.py",
        "tests/pontoativo_rag/test_publico_encontros.py",
        "tests/pontoativo_rag/test_amigos.py",
        "tests/pontoativo_rag/test_alertas_encontros.py",
        "tests/pontoativo_rag/test_melhorias_servidor.py"
      ],
      "dependencias": [
        "E5"
      ],
      "instrucoes_exatas": [
        "Adicionar à tabela events a coluna local_publico_confirmado INTEGER NOT NULL DEFAULT 0 com CHECK 0 ou 1. Em criar_encontro manter o retorno de uma repetição válida já gravada antes da nova regra. Na criação nova, aceitar somente catálogo com ownership igual a public e dados.confirma_local_publico is True. Gravar 1 no insert e expor booleano local_publico_confirmado na visão. Verificar repetição antes de exigir que o local ainda exista no catálogo. Publicações novas em local removido ou não público devem ser rejeitadas.",
        "No formulário, permitir selecionar locais não públicos para mostrar mensagem clara e impedir o envio. Nos atalhos do mapa e chat, oferecer criação apenas para locais públicos. Validar o local também no servidor. Adicionar checkbox obrigatório e enviar booleano real no JSON. Desmarcar ao trocar local, abrir uma nova publicação ou concluir envio. Pedir confirmação de que o local é público e estará acessível no horário. Explicar que a publicação não reserva o espaço.",
        "Na agenda, mostrar para eventos antigos sem confirmação o texto Confirmação do local não registrada. Nos novos, indicar quando a confirmação veio de quem organizou. Se o catálogo mudar a classificação ou retirar o local, mostrar Local público não confirmado no catálogo atual, sem apagar a declaração histórica. Não cancelar nem esconder encontros anteriores.",
        "Publicar servidor, catálogo regenerado e front-end juntos. Localizar chamadas de teste de criar_encontro e POST /api/encontros em tests/pontoativo_rag. Atualizar fixtures que pressupõem IDs sem ownership ou publicações sem o checkbox. Incluir na execução a suíte Python completa sem integração externa, já usada pelo projeto."
      ],
      "criterio_de_sucesso": "Testar criação com local público e true, recusa para private/social/unknown, ausência, false, string e número. Banco prévio mantém listagem e participação, repetição válida da publicação anterior continua funcionando e troca de local limpa o checkbox. Verificar mapa e chat no navegador.",
      "risco": "medio",
      "como_reverter": "Reverter juntas a validação de criação e a interface. Deixar a coluna aditiva e as confirmações existentes preservadas no banco.",
      "modelo_sugerido": "medio",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "Suíte Python sem integração: 558 passaram, um teste de push pulado por dependência ausente, 5 de integração excluídos. Teste cobre repetição com local removido, conflito e criação nova em local removido ou privado. No navegador, mudar o local desmarca a confirmação e selecionar local privado exibe mensagem; mapa e chat foram exercitados em verificação anterior."
    },
    {
      "id": "P1",
      "titulo": "Redigir e disponibilizar a política de privacidade",
      "descricao": "Explicar dados, uso, destinatários, retenção confirmada e exclusão em linguagem curta.",
      "arquivos_envolvidos": [
        "site/privacidade.html (novo)",
        "site/index.html",
        "src/pontoativo_rag/web.py",
        "tests/pontoativo_rag/test_web_encontros.py",
        "docs/moderacao-encontros.md"
      ],
      "dependencias": [
        "E4",
        "E6"
      ],
      "instrucoes_exatas": [
        "Usar inventario_privacidade como ponto de partida. Conferir as configurações publicadas com o responsável, sem ler valores de segredos. Registrar responsável, contato, revisão, finalidades, visibilidade pública, destinatários efetivos, prazos confirmados e como solicitar acesso, correção e exclusão. Resolver as dúvidas de privacidade antes de publicar o texto.",
        "Explicar GPS em percurso separadamente de local do encontro e região preferida. Incluir cookie de sessão, localStorage, contribuições do mapa sem vínculo de conta e caixa de e-mail. Explicar o que a exclusão de conta remove e o que pode continuar em serviços externos, sem prometer eliminação imediata de logs ou backups. Incluir dados e retenção da denúncia, acesso administrativo e hipótese de remoção pela exclusão, além da confirmação de local se essas funções estiverem ativas.",
        "Criar página HTML pública /privacidade.html, incluir seu caminho explícito em PUBLIC_FILES e links no cadastro, rodapé, formulário de contribuição e área de exclusão. Usar rótulo Política de privacidade, o CSS existente e link de volta. Não adicionar consentimento genérico nem mudar o fluxo de exclusão.",
        "Informar que o registro administrativo de cancelamento permanece após o expurgo dos relatos e que seu prazo de retenção está a confirmar; marcar o texto para revisão jurídica."
      ],
      "criterio_de_sucesso": "GET /privacidade.html retorna 200 com e sem sessão, o allowlist continua escondendo arquivos internos e os links funcionam. Em banco de teste, validar os itens da política contra uma exclusão com senha incorreta e correta. Aprovação editorial compara o texto com o inventário e configurações confirmadas.",
      "risco": "medio",
      "como_reverter": "Restaurar a última versão publicada que corresponda ao tratamento em uso. Se ainda for rascunho, remover a referência e a entrada pública.",
      "modelo_sugerido": "forte",
      "status": "cancelado para a apresentação",
      "pendencias_humanas": [
        "Responsável pelo tratamento e canal de contato.",
        "Hospedagem e banco efetivamente usados em produção.",
        "Prazos de retenção de backups e logs.",
        "Prazo de retenção do registro de cancelamento.",
        "Revisão jurídica e editorial do texto.",
        "Confirmar os provedores de inferência e push efetivamente ativos em produção."
      ],
      "bloqueio_deploy": "Não bloqueia o deploy para apresentação, conforme decisão do usuário em 08/12/2026. Para uso com usuários reais, permanecem os dados e a revisão humana pendentes.",
      "decisao_usuario_2026_12_08": "Conclusão da política dispensada para a apresentação. Página existente preservada; pendências de eventual uso com usuários reais não foram validadas."
    },
    {
      "id": "F1",
      "titulo": "Cobrir os fluxos de mapa, agenda e conta antes de mover código",
      "descricao": "Registrar verificações de comportamento e ampliar cobertura das fronteiras da aplicação.",
      "arquivos_envolvidos": [
        "tests/pontoativo_rag/test_web_encontros.py",
        "tests/javascript/chat.mjs",
        "docs/refatoracao-codigo.md"
      ],
      "dependencias": [],
      "instrucoes_exatas": [
        "Reutilizar os testes Python existentes de sessão, agenda e bloqueio. Acrescentar caso HTTP de exclusão que falha com senha errada e, com senha correta, invalida sessão e remove organizados, mas mantém encontro alheio. Acrescentar teste de que a publicação repetida conserva o mesmo ID se ainda faltar cobertura HTTP.",
        "Registrar no documento uma matriz manual para Chrome pelo servidor README: abrir mapa, filtrar esporte e região, focar um local pelo chat, publicar via mapa, entrar, sair, cancelar, ver sincronização mapa/agenda e conferir bloqueio com duas contas. Incluir abertura por file:// com mapa e mensagem informativa existente da agenda. Fazer uma passagem antes da migração, em SQLite temporário e sem chamadas externas necessárias para validar os fluxos.",
        "Manter node tests/javascript/chat.mjs. Anotar as verificações dessa suíte que dependem de vm.Script, ordem dos scripts, extração por slice e nomes compartilhados, para atualizar só quando os passos alterarem esses contratos."
      ],
      "criterio_de_sucesso": "Executar uv run --frozen python -m pytest -q tests/pontoativo_rag/test_web_encontros.py tests/pontoativo_rag/test_amigos.py e node tests/javascript/chat.mjs. Matriz identifica ação, resultado observável e ambiente para cada cenário.",
      "risco": "baixo",
      "como_reverter": "Reverter os novos casos e a matriz sem alterar a execução do aplicativo.",
      "modelo_sugerido": "medio",
      "observacao": "A matriz será verificada por HTTP no estado atual. Não foi possível executá-la antes da migração, já realizada. O suporte a file:// foi dispensado pelo usuário.",
      "status": "concluido",
      "verificacao": "Os testes HTTP, amizades e Node passaram. Matriz por HTTP executada e registrada em docs/refatoracao-codigo.md; por decisão do usuário, apenas a célula de bloqueio visual fica aguardando humano, enquanto os testes automatizados de bloqueio passaram.",
      "data_conclusao": "2026-12-08",
      "celula_bloqueio_visual": {
        "status": "aguardando humano",
        "passos": [
          "Em ambiente de teste com duas contas fictícias que praticaram juntas, bloquear a outra conta na tela Amigos e confirmar o diálogo.",
          "Conferir que o encontro futuro da pessoa bloqueada deixa de aparecer na agenda.",
          "Tentar nova participação pelo fluxo de teste e conferir que é recusada."
        ],
        "observacao": "A automação não conseguiu capturar o confirm() com o handler disponível; diálogo do aplicativo não foi alterado."
      }
    },
    {
      "id": "F2",
      "titulo": "Extrair utilitários da agenda como primeiro módulo ES",
      "descricao": "Isolar lógica pura e testar o módulo importando o arquivo diretamente.",
      "arquivos_envolvidos": [
        "site/encontros.js",
        "site/encontros-util.mjs (novo)",
        "src/pontoativo_rag/web.py",
        "tests/javascript/encontros.mjs (novo)",
        "tests/pontoativo_rag/test_web_encontros.py",
        ".github/workflows/ci.yml"
      ],
      "dependencias": [
        "F1"
      ],
      "instrucoes_exatas": [
        "Mover para encontros-util.mjs a montagem de inicio com offset -03:00, a conversão opcional de capacidade e a montagem do booleano de confirmação se E6 já existir. Preservar ordem e nomes das propriedades usadas no JSON de idempotência. Exportar montarPublicacao(campos, confirmaLocalPublico) com saída de objeto sem request_id. Manter o estado de publicação e UUID no controlador.",
        "Manter importação estática do módulo na agenda, servida por HTTP/HTTPS, conforme decisão posterior. Não exigir modo file://. Incluir o módulo na lista pública explícita e servir .mjs com MIME JavaScript.",
        "Usar node:assert/strict e node --test nos testes de transformação e registrar o comando na CI. Cobrir dupla sem capacidade, grupo com capacidade e confirmação quando ativa. Não alterar eventos pa:* nem dependências do mapa."
      ],
      "criterio_de_sucesso": "Node 20 importa o módulo e passa node --test tests/javascript/encontros.mjs. Servidor retorna MIME JavaScript, a agenda publica com o mesmo formato e a matriz de F1 passa.",
      "risco": "baixo",
      "como_reverter": "Voltar a função ao script clássico, retirar import, arquivo público e testes específicos dessa extração.",
      "modelo_sugerido": "medio",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "Dois testes Node de montagem, teste HTTP de publicação repetida e teste HTTP de MIME de módulo passaram. Matriz F1 verificada por HTTP, com célula de bloqueio visual aguardando humano por autorização do usuário."
    },
    {
      "id": "F3",
      "titulo": "Migrar mapa e chat em conjunto para módulos ES",
      "descricao": "Eliminar dependências implícitas entre mapa e chat e manter contratos de navegação.",
      "arquivos_envolvidos": [
        "site/app.js",
        "site/chat.js",
        "site/index.html",
        "site/iniciar.mjs (novo)",
        "site/mapa-util.mjs (novo)",
        "src/pontoativo_rag/web.py",
        "tests/javascript/chat.mjs",
        "tests/javascript/mapa.mjs (novo)",
        ".github/workflows/ci.yml",
        "README.md"
      ],
      "dependencias": [
        "F2"
      ],
      "instrucoes_exatas": [
        "Interface servida por HTTP/HTTPS; manter instruções de servidor local no README. Não exigir modo file://.",
        "Mover norm e km para mapa-util.mjs e importar em app e chat no commit de conversão dos dois. Criar testes diretos de normalização com acentos e distâncias, com tolerância. Antes de converter, inventariar cada referência livre de chat.js que vem do mapa. Exportar de app.js apenas catálogo, tipos, formatadores e ações efetivamente consumidos pelo chat. Para valores mutáveis como o mapa, usar função de leitura ou ação exportada em vez de duplicar estado. Acessar dependências externas e dados gerados por window explicitamente.",
        "Manter ponto de entrada iniciar.mjs com importações estáticas na ordem mapa, chat, contribuições e agenda, após os scripts clássicos deferidos. Preservar window.PontoAtivoTelas, window.PontoAtivoFocus e eventos pa:* consumidos pela agenda e amigos. Expor caminhos exatos para módulos no servidor.",
        "Atualizar vm.Script e verificações de ordem do teste do chat, além do node --check da CI: scripts convertidos devem ser validados como módulo, por exemplo com node --input-type=module --check lendo a fonte da entrada padrão. No teste de parser, carregar a lógica e suas dependências explicitamente mantendo as asserções atuais. Registrar os testes novos na mesma etapa de CI."
      ],
      "criterio_de_sucesso": "Executar os testes Node e a matriz F1 pelo servidor. Verificar ordem de inicialização, ausência de ReferenceError, filtros, foco pelo chat, sincronização da agenda e comportamento file:// conforme decisão aprovada.",
      "risco": "medio",
      "como_reverter": "Reverter a conversão conjunta de mapa e chat, restaurando as tags e verificações correspondentes. A extração independente em F2 continua utilizável.",
      "modelo_sugerido": "medio",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "Seis testes Node passaram e a sintaxe dos módulos foi validada. A matriz HTTP do F1 verificou filtros, foco pelo chat, criação pelo mapa e sincronização; célula de bloqueio visual aguardando humano conforme decisão do usuário."
    },
    {
      "id": "F4",
      "titulo": "Migrar o controlador da agenda para módulo ES",
      "descricao": "Remover a última tag clássica carregada pelo ponto de entrada dos três controladores.",
      "arquivos_envolvidos": [
        "site/iniciar.mjs",
        "site/encontros.js",
        "tests/javascript/chat.mjs",
        ".github/workflows/ci.yml"
      ],
      "dependencias": [
        "F3"
      ],
      "instrucoes_exatas": [
        "Manter import estático de encontros-util, IIFE e estado interno da agenda sem expor novas variáveis em window, conforme decisão do usuário.",
        "Manter imports estáticos no iniciador com mapa, chat, contribuições e agenda em ordem, e scripts clássicos deferidos antes do ponto de entrada. Preservar eventos pa:* e seus dados.",
        "Trocar as verificações de sintaxe da agenda em vm.Script e na CI pelo mesmo modo módulo usado em F3. Manter o teste funcional de encontros-util e executar novamente a matriz F1."
      ],
      "criterio_de_sucesso": "Testes Node passam. Sessão existente inicializa uma vez, amigos recebe pa:conta, bloqueio atualiza a agenda e os mesmos encontros aparecem na lista e no mapa após publicar, sair e recarregar.",
      "risco": "medio",
      "como_reverter": "Restaurar a carga clássica da agenda e o import dinâmico de F2, preservando módulos do mapa e chat.",
      "modelo_sugerido": "medio",
      "status": "concluido",
      "data_conclusao": "2026-12-08",
      "verificacao": "Seis testes Node e 53 testes de amigos e agenda passaram. Em navegador HTTP, sessão persistiu após recarga, agenda exibiu encontro e a tela Amigos inicializou. Matriz F1 confirmou publicação, entrada, saída e mapa; bloqueio em API passou e célula visual permanece aguardando humano por decisão expressa."
    },
    {
      "id": "D1",
      "titulo": "Registrar falha de aquecimento e melhorar diagnóstico do servidor",
      "descricao": "Dar contexto à investigação sem mudar respostas públicas ou registrar conteúdo pessoal.",
      "arquivos_envolvidos": [
        "src/pontoativo_rag/rotas.py",
        "src/pontoativo_rag/web.py",
        "src/pontoativo_rag/alertas_clima.py",
        "tests/pontoativo_rag/test_rotas.py",
        "tests/pontoativo_rag/test_web_encontros.py",
        "tests/pontoativo_rag/test_web.py",
        "tests/pontoativo_rag/test_web_cartaz.py"
      ],
      "dependencias": [],
      "instrucoes_exatas": [
        "Em rotas.py substituir apenas except Exception: pass do aquecimento por aviso via logger com operation=aquecimento, nome do modelo e classe da exceção. Continuar a avaliação. Não converter o resultado de aquecimento em pergunta avaliada.",
        "Em web.py reutilizar um método de diagnóstico nos quatro pontos amplos. Registrar nome fixo da operação, classe da exceção e, usando traceback.extract_tb, basename, função e linha do último frame. Omitir mensagem da exceção, fonte do frame, corpo, cookies, URL com parâmetros e dados do usuário. Manter respostas 500/erro em streaming e tratamento de erro esperado atuais.",
        "Rever os demais pontos encontrados: coleta e avaliação já retornam diagnósticos, carregamento encadeia erro, alertas_clima já registra exceção. Manter conversões existentes. No worker de clima, aplicar o mesmo formato sem conteúdo de exceção com traceback.extract_tb e sem logger.exception, para omitir mensagens oriundas de serviços externos. Não alterar desconexões esperadas nem contratos públicos."
      ],
      "criterio_de_sucesso": "Testar aquecimento que falha seguido de perguntas executadas e aviso capturado. Simular exceção inesperada com mensagem contendo marcador de dado sensível; o log tem operação, classe e origem, sem o marcador, e a resposta ao cliente permanece genérica. Rodar as suítes listadas.",
      "risco": "baixo",
      "como_reverter": "Reverter mudanças de logging; não há migração de dados nem mudança contratual planejada.",
      "modelo_sugerido": "medio"
    },
    {
      "id": "S1",
      "titulo": "Documentar quando e como coordenar limites externos",
      "descricao": "Preparar a decisão de escala sem instalar serviços nem mudar limites atuais.",
      "arquivos_envolvidos": [
        "docs/refatoracao-codigo.md",
        "src/pontoativo_rag/limites.py (referência)",
        "src/pontoativo_rag/execucao.py (referência)",
        "src/pontoativo_rag/contribuicoes.py (referência)",
        "src/pontoativo_rag/contas.py (referência)"
      ],
      "dependencias": [],
      "instrucoes_exatas": [
        "Documentar gatilho: antes do primeiro deploy com múltiplos processos/instâncias atendendo o mesmo tráfego ou quando houver cota comum de provedor sendo atingida. Mapear limites HTTP por rota/IP e janelas globais, contribuição por IP, fila de inferência por endpoint e tentativas de senha no SQLite.",
        "Descrever como opção futura um armazenamento compartilhado com operações atômicas, tempo do serviço, TTL, chave por rota/escopo e Retry-After comum. Distinguir contadores HTTP de vagas e fila de inferência; descrever leases com vencimento e liberação idempotente para a última. Manter orçamento por consulta no contexto da própria requisição.",
        "Documentar que falha do backend compartilhado deve causar 503 nas rotas com custo/cota, evitando duplicar o limite por fallback local. Propor ensaio com dois processos, concorrência, estouro de cota, liberação após erro e queda do backend. Registrar que autenticação e dados SQLite exigem decisão de topologia separada. Não instalar dependência, provisionar serviço nem alterar código/configuração."
      ],
      "criterio_de_sucesso": "Documento enumera cada família de limite conferida no código, o gatilho, comportamento de falha e critérios de teste em dois processos. O diff do passo só inclui documentação.",
      "risco": "baixo",
      "como_reverter": "Reverter a seção adicionada à documentação.",
      "modelo_sugerido": "medio"
    }
  ],
  "duvidas_para_decisao": [
    "Quem assume a fila administrativa e o expurgo diário? Aprova dar à conta administrativa atual a permissão específica para cancelar encontros pela fila?",
    "Aprova começar com relato sobre o encontro por membro atual, inclusive organizador, até 30 dias depois do início, prioridade a partir de 3 relatos distintos, expurgo diário ao atingir 90 dias e exclusão em cascata? Quer permitir relatos de ex-participantes ou denúncia sobre uma pessoa identificada já na primeira versão?",
    "Aprova restringir novos encontros aos locais classificados public no mapa, mantendo os antigos visíveis com a indicação de confirmação ausente? Isso deixa os oito locais privados e um social disponíveis para consulta no mapa, fora da criação de novos encontros.",
    "Quem é o responsável pelo tratamento e qual canal deve figurar na política? Quais provedores de inferência, hospedagem e push estão efetivamente ativos e quais prazos de retenção valem para logs, caixa postal, backups e sugestões do mapa?",
    "O mapa e o chat precisam continuar abrindo diretamente por file:// depois da migração, ou a interface pode exigir o servidor HTTP previsto no README?"
  ],
  "decisoes_posteriores": [
    "A v1 permite denúncia por ex-participantes e indicação opcional de pessoa denunciada. O histórico de ex-participação registra saídas a partir da implantação.",
    "O registro administrativo de cancelamento permanece após o expurgo dos relatos. Prazo de retenção do registro de cancelamento: a confirmar.",
    "Autorizados o campo técnico decision no registro administrativo e o motivo em texto livre, com orientação à ADM para não copiar identidade ou conteúdo do relato."
  ],
  "Decisões tomadas": [
    "Registro administrativo de cancelamento permanece após o expurgo. Campo decision e motivo em texto livre autorizados, sem copiar conteúdo ou autoria dos relatos.",
    "Repetição da mesma decisão e motivo retorna 200 sem efeitos adicionais; mesmo ato com outro motivo ou decisão diferente retorna 409; correção do motivo fora da v1.",
    "Expurgo abre banco existente em modo leitura e escrita sem criação ou migração, oferece --dry-run e mantém transação.",
    "Ex-participantes e indicação opcional de pessoa denunciada integram a v1.",
    "Locais não classificados não são permitidos; seletor mostra mensagem clara e o servidor valida.",
    "Uma repetição idêntica deve ser reconhecida mesmo quando seu local deixou o catálogo; publicações novas exigem local público existente.",
    "Política indica responsável e canal pendentes e marca para revisão jurídica. Provedores e prazos de produção não comprovados permanecem a confirmar.",
    "F1 é verificado por HTTP após migração; execução antes da migração não foi possível.",
    "F2–F4 preservam importações estáticas e IIFE da agenda; sem exigência file://. Validar inicialização, sincronização e fluxos por HTTP.",
    "D1 mantém módulo auxiliar de logs; testar ausência de dados de denunciantes e relatos.",
    "S1 será avaliado pela seção específica, sem desfazer as demais alterações."
  ],
  "antes_do_deploy": [
    "Concluído em 08/12/2026: os cinco testes de tests/pontoativo_rag/test_servicos_externos_integration.py passaram, conforme execução e confirmação do usuário (feriados do ano atual e seguinte, clima e qualidade do ar, rotas a pé e para cadeira de rodas). Resultado informado pelo usuário, não reexecutado pelo agente.",
    "P1 dispensado para o deploy da apresentação. Para uso com usuários reais, permanecem pendentes os dados e a revisão humana da política."
  ],
  "melhorias_futuras_fora_do_plano": [
    "Hospedar localmente as fontes e bibliotecas hoje carregadas de Google Fonts, unpkg e jsDelivr para reduzir o repasse de IP a terceiros e simplificar a política."
  ],
  "acompanhamento_2026_12_08": {
    "deploy": "Outro integrante está responsável pela arquitetura e pelo deploy.",
    "bloqueio_visual": "O usuário realizará a verificação manual pendente.",
    "apresentacao": "Avaliação, métricas, drift, demonstração, slides e ensaio previstos para o final da semana pelo usuário.",
    "testes_integracao": "Concluídos: usuário confirmou que todos os cinco testes passaram em 08/12/2026."
  }
}
```
