# Arquitetura: Sistema de Controle de Prazos para Procuradoria

> Versão 1. Escrita pelo agente `arquiteto` a partir de [requisitos.md](requisitos.md) e revisada por Guilherme Comaccio.

## Tecnologias

| Tecnologia | Motivo |
|---|---|
| Python + FastAPI | API simples de criar e de testar no próprio computador |
| Pydantic | Valida os dados recebidos. Já vem com o FastAPI |
| SQLite, com o módulo `sqlite3` | Banco em um arquivo, sem servidor. SQL direto, sem ORM |
| HTML, CSS e JavaScript | Telas sem framework |
| pytest | Testes automáticos do backend |

O FastAPI também entrega os arquivos da pasta `frontend`. Assim, tudo roda em um único endereço.

## Estrutura de pastas

```text
backend/
  app/
    main.py        rotas da API e entrega do frontend
    schemas.py     formato e validação dos dados de entrada
    database.py    conexão e criação das tabelas
    crud.py        consultas SQL
    regras.py      cálculo da situação e regras de negócio
  tests/
    test_regras.py
    test_processos.py
    test_prazos.py
frontend/
  index.html       página única com as três telas
  styles.css
  script.js
```

## Banco de dados

Executar `PRAGMA foreign_keys = ON` em cada conexão. Sem isso, o SQLite pode ignorar as chaves estrangeiras.

### Tabela `processos`

| Coluna | Definição |
|---|---|
| id | INTEGER PRIMARY KEY AUTOINCREMENT |
| numero | TEXT NOT NULL UNIQUE |
| tipo | TEXT NOT NULL CHECK (tipo IN ('cível', 'trabalhista', 'tributário')) |
| data_abertura | DATE NOT NULL |
| procurador_responsavel | TEXT NOT NULL |
| status | TEXT NOT NULL DEFAULT 'ativo' CHECK (status IN ('ativo', 'encerrado')) |

### Tabela `prazos`

| Coluna | Definição |
|---|---|
| id | INTEGER PRIMARY KEY AUTOINCREMENT |
| processo_id | INTEGER NOT NULL REFERENCES processos(id) ON DELETE RESTRICT |
| descricao | TEXT NOT NULL |
| data_limite | DATE NOT NULL |
| cumprido | BOOLEAN NOT NULL DEFAULT 0 CHECK (cumprido IN (0, 1)) |

### Cuidados

- A situação do prazo não é guardada. Ela é calculada a cada consulta.
- Datas são guardadas como `AAAA-MM-DD` e validadas pelo backend, porque o SQLite não tem um tipo próprio para data.
- Texto vazio ou só com espaços é recusado pelo backend, porque `NOT NULL` aceita texto vazio.
- Valores entram no SQL por parâmetros (`?`), nunca por junção de texto, para evitar injeção de SQL.

## Cálculo da situação

Função em `regras.py` que recebe a data limite, se foi cumprido e a data de hoje. Receber "hoje" como parâmetro permite testar qualquer data.

| Condição, nesta ordem | Valor na API | Texto na tela |
|---|---|---|
| Cumprido | `cumprido` | Cumprido |
| Data limite antes de hoje | `vencido` | Vencido |
| Faltam de 0 a 7 dias | `perto_de_vencer` | Perto de vencer |
| Faltam 8 dias ou mais | `pendente` | Pendente |

## API

### Erros

| Código | Quando |
|---|---|
| 404 | O processo ou o prazo não existe |
| 409 | Número duplicado ou regra de negócio que impede a ação |
| 422 | Campo vazio, data inválida, data de abertura no futuro ou valor não permitido |

A resposta de erro traz uma mensagem que a tela possa mostrar. No 422, ela indica o campo.

### Processos

| Rota | O que faz | Entrada | Sucesso | Erros |
|---|---|---|---|---|
| `GET /processos?numero_parcial=&procurador_parcial=` | Lista; os dois filtros são opcionais e, juntos, o processo deve atender a ambos | | 200 | |
| `GET /processos/{id}` | Mostra um processo | | 200 | 404, 422 |
| `POST /processos` | Cria com status "ativo" | numero, tipo, data_abertura, procurador_responsavel | 201 | 409, 422 |
| `PUT /processos/{id}` | Edita, sem mudar o status | numero, tipo, data_abertura, procurador_responsavel | 200 | 404, 409, 422 |
| `DELETE /processos/{id}` | Exclui se não houver prazos | | 204 | 404, 409 |
| `POST /processos/{id}/encerrar` | Encerra se não houver prazo em aberto | | 200 | 404, 409 |
| `POST /processos/{id}/reabrir` | Volta o status para "ativo" | | 200 | 404, 409 |

### Prazos

| Rota | O que faz | Entrada | Sucesso | Erros |
|---|---|---|---|---|
| `GET /prazos?situacao=&procurador_parcial=` | Lista os prazos de todos os processos; os dois filtros são opcionais e, juntos, o prazo deve atender a ambos | | 200 | 422 |
| `GET /processos/{id}/prazos?situacao=` | Lista os prazos de um processo; o filtro é opcional | | 200 | 404, 422 |
| `POST /processos/{id}/prazos` | Cria como não cumprido | descricao, data_limite | 201 | 404, 409, 422 |
| `PUT /prazos/{id}` | Edita | descricao, data_limite | 200 | 404, 409, 422 |
| `DELETE /prazos/{id}` | Exclui | | 204 | 404, 409 |
| `POST /prazos/{id}/cumprido` | Marca ou desmarca | cumprido (verdadeiro ou falso) | 200 | 404, 409, 422 |

Todo prazo devolvido inclui `id`, `processo_id`, `numero_processo`, `procurador_responsavel`, `descricao`, `data_limite`, `cumprido` e `situacao`. O número e o procurador vêm do processo.

As duas listas de prazos saem ordenadas por `cumprido`, `data_limite` e `id` (RN-10). Como `cumprido` vale 0 ou 1, os não cumpridos vêm primeiro.

## Telas

### 1. Painel de prazos

- Mostra os prazos de todos os processos, com número do processo, procurador responsável, descrição, data limite e situação em cor e texto.
- Permite filtrar por situação e por parte do nome do procurador, e marcar ou desmarcar "cumprido".
- Rotas: `GET /prazos`, `POST /prazos/{id}/cumprido`.

### 2. Lista de processos

- Mostra os processos e permite buscar por parte do número e do nome do procurador, cadastrar, editar, excluir, encerrar e reabrir.
- Rotas: as de processos.

### 3. Detalhe do processo

- Mostra os dados do processo e seus prazos. Permite criar, editar, excluir, marcar e desmarcar prazos, além de encerrar e reabrir o processo.
- Rotas: `GET /processos/{id}`, `GET /processos/{id}/prazos`, as de prazos, `/encerrar` e `/reabrir`.

### Confirmações feitas na tela

Salvar prazo com data passada, excluir prazo, excluir processo, desmarcar "cumprido" e reabrir processo. Lista vazia mostra uma mensagem.

## Onde cada regra é aplicada

| Regra | Onde | Como |
|---|---|---|
| RN-01 | Banco e backend | `UNIQUE` e erro 409 |
| RN-02 | Backend e tela | Erro 422 e aviso no campo |
| RN-03 | Tela | Pede confirmação. A API aceita data passada |
| RN-04 | Backend | Situação calculada, nunca recebida |
| RN-05 | Backend | Função em `regras.py` |
| RN-06 | Backend | Erro 409 |
| RN-07 | Backend | Erro 409 |
| RN-08 | Banco e backend | `ON DELETE RESTRICT` e erro 409 |
| RN-09 | Backend e tela | Erro 422 em `data_abertura`, comparando com `data_de_hoje`. A tela avisa no campo e limita o calendário até hoje, pela data local |
| RN-10 | Backend | `ORDER BY` em `crud.py`, nas duas listas de prazos. A tela mostra na ordem recebida |
| RN-11 | Backend | Uma só função em `regras.py` compara o nome, na Lista e no Painel. Na Lista, o filtro é em Python, em `crud.py`, depois da consulta SQL que filtra por número |
| RN-12 | Backend | Em `GET /prazos`: `crud.py` filtra por procurador, com a função da RN-11, e depois `main.py` filtra por situação |

## Rastreabilidade

| História | Rotas | Telas |
|---|---|---|
| US-01 | `POST /processos`, `PUT /processos/{id}`, `GET /processos` | Lista |
| US-02 | `POST /processos/{id}/prazos`, `PUT /prazos/{id}`, `DELETE /prazos/{id}` | Detalhe |
| US-03 | `POST /prazos/{id}/cumprido` | Painel, Detalhe |
| US-04 | `GET /prazos`, `GET /processos`, `GET /processos/{id}/prazos` | Painel, Lista, Detalhe |
| US-05 | `DELETE /processos/{id}` | Lista |
| US-06 | `POST /processos/{id}/encerrar`, `POST /processos/{id}/reabrir` | Lista, Detalhe |
| US-07 | `GET /processos` | Lista |
| US-08 | `GET /prazos` | Painel |

## Escolhas da implementação

### Processos

- Processo encerrado pode ser editado.
- A data de abertura no futuro (RN-09) é verificada depois dos outros campos. Se houver outro erro 422, ele aparece primeiro.
- Espaços nas pontas do número e do procurador são retirados ao salvar. Nas buscas por número e por procurador, os espaços nas pontas do trecho também são retirados.
- A busca por número e o número único diferenciam maiúsculas de minúsculas. A busca por procurador não diferencia (RN-11).
- Nas buscas por número e por procurador, `%` e `_` são caracteres comuns, e não curingas.
- Encerrar um processo já encerrado ou reabrir um já ativo dá 409.
- Encerrar e reabrir devolvem o processo completo.
- Processo encerrado sem prazos pode ser excluído.
- Ao encerrar, o sistema verifica primeiro se o processo já está encerrado e depois se há prazo em aberto.
- Ao recusar excluir, encerrar ou reabrir (409), a mensagem diz o motivo.

### Prazos

- **Listas:** dentro de cada grupo da RN-10, prazos com a mesma data limite saem por `id`, do menor para o maior. Os prazos de processos encerrados também aparecem.
- **Filtro por situação:** vazio mostra todos, valor desconhecido (inclusive com maiúscula) dá 422 e filtro sem resultado dá 200 com lista vazia.
- **Filtro por procurador:** existe só em `GET /prazos`. Vazio ou só com espaços mostra todos, e sem resultado dá 200 com lista vazia.
- **Descrição:** perde os espaços das pontas e não tem tamanho máximo.
- **Cumprido:** só aceita `true` ou `false`. Repetir a marcação atual dá 200, sem mudança. Prazo cumprido pode ser editado e continua cumprido.
- **Processo encerrado:** marcar é permitido, porque a RN-06 só proíbe desmarcar. Desmarcar dá sempre 409, mesmo que o prazo já esteja desmarcado.

### Erros e validação

- O erro 422 devolve `detail` (mensagem para a tela) e `campos` (mensagem de cada campo).
- Identificador de processo ou de prazo menor que 1 dá 422.
- Campos extras na entrada, como `status` e `situacao`, são ignorados.
- Se houver mais de um erro, a ordem é 422, 404 e 409.

### Telas

- O mesmo formulário cadastra e edita processos.
- Clicar em Editar substitui o que estava digitado no formulário.
- Se duas abas editarem o mesmo processo, vale a última gravação.
- Encerrar um processo não pede confirmação.
- Salvar um processo limpa os dois filtros da Lista.
- Na Lista sem processos, a mensagem é "Nenhum processo encontrado com os filtros usados." se algum filtro estiver preenchido, e "Nenhum processo cadastrado." se não houver filtro. Um filtro só com espaços conta como vazio.
- Cada tela tem um endereço com `#`. Por isso, Voltar e F5 funcionam.
- As respostas têm o cabeçalho `Cache-Control: no-cache`, menos a do erro 500 inesperado. Com ele, o navegador confere se há versão nova antes de usar um arquivo guardado, e não mistura `script.js` antigo com `index.html` novo.
- O Painel é a página inicial (`#/`), a Lista fica em `#/processos` e o Detalhe em `#/processos/{id}`. Endereço desconhecido abre o Painel.
- O menu aparece em todas as telas. No Detalhe, ele destaca Processos.
- Em processo encerrado, o Detalhe esconde o que a RN-06 proíbe.
- O Painel mostra "Desmarcar cumprido" também em processo encerrado. A API recusa, e a tela mostra o motivo.
- Trocar de tela descarta o que estava digitado e mantém os dois filtros da Lista.
- Os dois filtros do Painel são mantidos ao trocar de tela. Com F5, a situação volta para "Todas" e o procurador fica vazio.
- No Painel, o filtro por procurador é aplicado enquanto a pessoa digita, como na Lista.
- No Painel sem prazos, a mensagem é "Nenhum prazo encontrado com os filtros usados." se algum filtro estiver preenchido, e "Nenhum prazo cadastrado." se não houver filtro. Um filtro só com espaços conta como vazio. O Detalhe continua dizendo qual situação não tem prazos.
- Salvar um prazo limpa o filtro do Detalhe.
- Marcar ou desmarcar um prazo pode mudar a linha de lugar (RN-10). Por isso, o foco vai para o filtro por situação, sem rolar a página, mesmo se a API recusar. Cancelar a confirmação mantém o foco no botão.
- Nos botões das linhas das tabelas, o segundo clique de um clique duplo é ignorado. Sem isso, ele poderia agir em outra linha, porque a lista muda de ordem (RN-10). Quem define se o clique é duplo é o navegador.

## Decisões e riscos

- **SQL direto em vez de ORM:** menos uma ferramenta para aprender e prática de SQL.
- **Filtro por procurador em Python, e não em SQL:** no SQLite, `LOWER` e `LIKE` só ignoram maiúsculas em letras sem acento, então "érica" não encontraria "Érica". Na Lista, o filtro percorre todos os processos que passaram pela busca por número. No Painel, percorre todos os prazos. Isso é aceitável em uma base pequena.
- **Acento no filtro por procurador:** quem digitar "joao" não verá os processos nem os prazos de "João" (RN-11 e RN-12).
- **Confirmações só na tela:** quem usar a API direto não verá os avisos.
- **Sem login:** qualquer pessoa com acesso ao computador usa o sistema. Por isso, ele deve rodar só localmente e com dados fictícios.
- **Processo sem nenhum prazo pode ser encerrado,** porque não tem prazo em aberto.
- **Posição da página ao marcar ou desmarcar:** ela ainda pode mudar em dois casos. Se a lista encurtar, porque a linha saiu do filtro ou a conexão caiu, o navegador recua até o novo fim da página. Se a mensagem do resultado estiver fora da janela, a página rola até ela.
- **Foco no filtro por situação fora da janela:** logo depois de marcar ou desmarcar, as setas do teclado mudam o filtro em vez de rolar a página. A roda do mouse rola normalmente.
- **Encerrar o processo no instante em que alguém salva ou desmarca um prazo nele:** as rotas que verificam algo e depois gravam reservam a vez de gravar antes de verificar, com `BEGIN IMMEDIATE`. Quem chega depois espera e já vê a mudança.
- **Espera para gravar:** dura até 5 segundos, o padrão do `sqlite3`. Depois disso, a API responde 500, sem mensagem em português, e nada é gravado. É improvável no uso local.
