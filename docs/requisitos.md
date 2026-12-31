# Requisitos: Sistema de Controle de Prazos para Procuradoria

> Versão 1. Escrito pelo agente `gerente-produto` e revisado por Guilherme Comaccio. A procuradoria e os dados são fictícios.

## Problema e usuário

Procuradores e assistentes precisam gerenciar processos e seus prazos de forma simples, com a situação de cada prazo atualizada automaticamente, para evitar perdas ou atrasos.

## Escopo da primeira versão

- Cadastro, edição, exclusão e listagem de processos com número (único), tipo (cível, trabalhista ou tributário), data de abertura, procurador responsável e status (ativo ou encerrado).
- Cadastro, edição, exclusão e listagem de prazos com descrição, data limite e marcação de cumprido.
- Situação do prazo definida pelo sistema.
- Encerramento e reabertura de processos.
- Três telas: painel de prazos, lista de processos e detalhe do processo com seus prazos.
- Filtro de prazos por situação e por parte do nome do procurador, e busca de processos por parte do número e do nome do procurador.
- Destaque visual, com cor e texto, para prazos perto de vencer e vencidos.

## Fora do escopo

- Login e controle de acesso
- Cálculo de prazo judicial
- Envio de e-mails ou outras notificações externas
- Histórico de alterações

## Histórias de usuário

### US-01: Cadastrar e editar processos

Como procurador ou assistente, quero cadastrar e editar processos, para manter os dados organizados.

**Prioridade:** alta

**Critérios de aceite**
- Ao salvar com campo vazio, o sistema não salva e mostra qual campo falta.
- Ao cadastrar ou editar com um número que já existe, o sistema não salva e avisa.
- Ao cadastrar ou editar com data de abertura no futuro, o sistema não salva e avisa no campo. A data de hoje é aceita.
- Depois de salvar, a lista mostra o processo com os dados novos.

### US-02: Cadastrar, editar e excluir prazos

Como procurador ou assistente, quero cadastrar, editar e excluir prazos de processos ativos, para controlar os compromissos.

**Prioridade:** alta

**Critérios de aceite**
- Ao salvar com campo vazio, o sistema não salva e mostra qual campo falta.
- Ao salvar com data limite passada, o sistema avisa e só salva se o usuário confirmar.
- Excluir um prazo pede confirmação.
- Não é possível criar, editar ou excluir prazos de um processo encerrado.
- Depois de salvar ou excluir, a lista de prazos mostra a mudança.

### US-03: Marcar prazo como cumprido

Como procurador ou assistente, quero marcar e desmarcar um prazo como cumprido, para registrar o que já foi feito.

**Prioridade:** alta

**Critérios de aceite**
- Ao marcar, a situação passa a ser "cumprido".
- Desmarcar pede confirmação.
- Ao desmarcar, a situação passa a ser a da regra RN-05.

### US-04: Ver, filtrar e buscar

Como procurador ou assistente, quero ver os prazos por situação e buscar processos por parte do número, para saber o que é urgente.

**Prioridade:** alta

**Critérios de aceite**
- Prazos perto de vencer e vencidos aparecem com cor e texto que indicam a situação.
- Filtrar por uma situação mostra só os prazos dela.
- Digitar parte do número mostra os processos que contêm esse trecho.
- Busca ou filtro sem resultado mostra uma mensagem.
- Os prazos cumpridos aparecem depois de todos os não cumpridos, no Painel e no Detalhe.
- Em cada grupo, os prazos vão da data limite mais antiga para a mais nova.
- Ao marcar ou desmarcar um prazo, a página não acompanha a linha que mudou de lugar.

### US-05: Excluir processos

Como procurador ou assistente, quero excluir processos sem prazos vinculados, para corrigir cadastros errados sem perder dados importantes.

**Prioridade:** média

**Critérios de aceite**
- Processo com qualquer prazo vinculado não é excluído, e o sistema mostra o motivo.
- Processo sem prazos é excluído e sai da lista.

### US-06: Encerrar e reabrir processos

Como procurador ou assistente, quero encerrar processos sem prazos em aberto e reabri-los quando preciso, para manter o controle atualizado.

**Prioridade:** média

**Critérios de aceite**
- Processo com prazo pendente, perto de vencer ou vencido não pode ser encerrado.
- Processo encerrado não permite criar, editar, excluir nem desmarcar prazos.
- Reabrir pede confirmação e devolve o status "ativo".

### US-07: Filtrar processos por procurador

Como procurador ou assistente, quero filtrar os processos pelo nome do procurador responsável, para encontrar rapidamente os processos dele.

**Prioridade:** média

**Critérios de aceite**
- Digitar parte do nome mostra os processos cujo procurador contém esse trecho, conforme a RN-11.
- O filtro pode ser usado junto com a busca por número. Nesse caso, aparecem só os processos que atendem aos dois.
- Com o campo do procurador vazio, vale só a busca por número.
- Se algum filtro estiver preenchido e nenhum processo atender, aparece "Nenhum processo encontrado com os filtros usados."

### US-08: Filtrar o Painel por procurador

Como procurador ou assistente, quero filtrar o Painel de prazos pelo nome do procurador responsável, para encontrar rapidamente os prazos dos processos dele.

**Prioridade:** média

**Critérios de aceite**
- Digitar parte do nome mostra os prazos dos processos cujo procurador contém esse trecho, conforme a RN-12.
- O filtro pode ser usado junto com o filtro por situação. Nesse caso, aparecem só os prazos que atendem aos dois.
- Com o campo do procurador vazio, vale só o filtro por situação.
- Se algum filtro estiver preenchido e nenhum prazo atender, aparece "Nenhum prazo encontrado com os filtros usados."
- O Painel mostra o procurador responsável de cada prazo.

## Regras de negócio

- **RN-01:** o número do processo é único.
- **RN-02:** todos os campos de processos e prazos são obrigatórios.
- **RN-03:** a data limite pode estar no passado, mas o sistema avisa antes de salvar.
- **RN-04:** o sistema define a situação do prazo. O usuário só marca ou desmarca "cumprido". Cada prazo tem uma única situação por vez.
- **RN-05:** se não foi cumprido, a situação depende da data limite. Exemplo, se hoje é 10/01:

| Data limite | Situação |
|---|---|
| Até 09/01 | Vencido |
| De 10/01 a 17/01 | Perto de vencer (faltam de 0 a 7 dias) |
| A partir de 18/01 | Pendente |

- **RN-06:** processo encerrado não permite criar, editar, excluir nem desmarcar prazos. Pode ser reaberto com confirmação.
- **RN-07:** processo com prazo pendente, perto de vencer ou vencido não pode ser encerrado.
- **RN-08:** processo com prazos vinculados não pode ser excluído.
- **RN-09:** a data de abertura do processo não pode estar no futuro. Pode ser hoje ou antes.
- **RN-10:** no Painel e no Detalhe do processo, os prazos não cumpridos (vencidos, perto de vencer e pendentes) aparecem primeiro, e os cumpridos, por último. Em cada grupo, a ordem é da data limite mais antiga para a mais nova.
- **RN-11:** a busca por procurador aceita parte do nome e não diferencia maiúsculas de minúsculas, mas a acentuação deve ser igual. Exemplo: "joão" e "JOÃO" encontram "João", mas "joao" não encontra. Se a busca por número também estiver preenchida, o processo deve atender às duas.
- **RN-12:** no Painel, a busca por procurador segue a RN-11 para parte do nome, maiúsculas e acentos. Se o filtro por situação também estiver preenchido, o prazo deve atender aos dois.

## Dúvidas em aberto

Nenhuma.
