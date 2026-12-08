# Operação da fila de relatos

A ADM acessa **Relatos** pelo menu da conta administrativa. Cada caso pendente agrupa os relatos de um encontro. A fila mostra primeiro os casos com três ou mais relatos de contas distintas e, dentro de cada grupo, os mais antigos. Revise a fila diariamente. A quantidade dá prioridade à revisão e não desencadeia bloqueio ou cancelamento.

Para decidir, leia os relatos e registre o motivo em **Arquivar** ou **Cancelar encontro**. Só encontros futuros e ativos podem ser cancelados. O cancelamento registra a conta administrativa, data e motivo e gera um aviso na agenda de quem ainda participava, sem divulgar o motivo interno ou a autoria. A área restrita preserva a decisão de cancelamento enquanto o encontro existir. Use o texto do motivo apenas para justificar a decisão e evite incluir dados pessoais desnecessários.

Pessoas inscritas, ou cuja saída foi registrada após a atualização, podem enviar um relato por encontro até 30 dias depois do início. O sistema não tem como recuperar saídas que ocorreram antes da atualização. O relato pode citar uma conta inscrita ou que já saiu. Não compartilhe a identidade de quem relatou nem cópias dos detalhes fora da fila.

Relatos atingem o prazo de expurgo aos 90 dias. O servidor faz a limpeza periodicamente e antes das consultas administrativas. Para execução manual, com o ambiente Python do projeto ativo:

```bash
python scripts/expurgar_denuncias.py --db /caminho/do/encontros.sqlite3 --dry-run
python scripts/expurgar_denuncias.py --db /caminho/do/encontros.sqlite3
```

A opção --dry-run informa a quantidade sem apagar dados. O comando abre somente um banco existente e não aplica migrações.

A exclusão da conta remove relatos que a pessoa enviou e desvincula a pessoa de relatos de terceiros que a indicavam. O texto livre de terceiros permanece até o expurgo. Encaminhe pedidos sobre dados pessoais para o e-mail indicado na política de privacidade.
