# Controle de prazos com agentes de IA

Projeto de estudo sobre agentes de IA. Seis agentes, cada um com um papel, ajudam a criar um sistema de controle de prazos para uma procuradoria fictícia.

## O sistema

O sistema guarda processos e os prazos de cada um. A situação do prazo é calculada pela data limite: **vencido**, **perto de vencer** (faltam de 0 a 7 dias) ou **pendente**. O usuário só marca ou desmarca o prazo como **cumprido**.

São três telas:

| Tela | O que faz |
|---|---|
| Painel de prazos | Mostra os prazos de todos os processos, com cor e texto para a situação. Permite filtrar por situação e por parte do nome do procurador, e marcar ou desmarcar "cumprido". É a página inicial |
| Lista de processos | Permite buscar por parte do número e do nome do procurador, cadastrar, editar, excluir, encerrar e reabrir processos |
| Detalhe do processo | Mostra os dados de um processo e seus prazos. Permite cadastrar, editar, excluir, marcar e desmarcar prazos, além de encerrar e reabrir o processo |

O backend usa Python, FastAPI e SQLite. As telas usam HTML, CSS e JavaScript, sem framework.

## Os agentes

| Agente | Papel | Onde roda |
|---|---|---|
| [Gerente](agente/gerente-produto.md) | Escreve os [requisitos](docs/requisitos.md): o que o sistema deve fazer e as regras | Microsoft Foundry |
| [Arquiteto](agente/arquiteto.md) | Escreve a [arquitetura](docs/arquitetura.md) a partir dos requisitos: tecnologias, banco, rotas e telas | Microsoft Foundry |
| [Backend](.claude/agents/backend.md) | Escreve e corrige o código Python | Claude Code |
| [Frontend](.claude/agents/frontend.md) | Escreve e corrige as telas | Claude Code |
| [QA](.claude/agents/qa.md) | Escreve e roda os testes e aponta erros, sem corrigir o sistema | Claude Code |
| [Revisor](.claude/agents/revisor.md) | Revisa as mudanças antes do commit, sem alterar arquivos | Claude Code |

O nome de cada agente leva às instruções dele.

### Como o trabalho passa de um para o outro

Hoje, eu levo os textos do Foundry para o Claude Code à mão. Os agentes do Claude Code leem esses textos na pasta `docs` antes de trabalhar.

**Próxima etapa:** automatizar essa passagem com Python.

### Como usei o Claude

Usei o Claude para me orientar e para escrever as instruções e os pedidos aos agentes. As decisões e aprovações foram minhas.

## Como instalar no Windows

Você precisa do [Git](https://git-scm.com/download/win) e do [Python](https://www.python.org/downloads/windows/). O projeto foi testado com Python 3.11 e 3.13.

No PowerShell, baixe o projeto e entre na pasta:

```powershell
git clone https://github.com/gcomaccio/Desenvolver-Agentes-de-IA-Azure.git
cd Desenvolver-Agentes-de-IA-Azure
```

Crie um ambiente virtual, que separa as bibliotecas deste projeto das outras do computador, e instale as bibliotecas:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Como rodar

Na pasta do projeto:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app
```

Abra <http://127.0.0.1:8000> no navegador. Para parar, aperte `Ctrl+C` no PowerShell.

Na primeira vez, o sistema cria um banco vazio em `backend/prazos.db`. Esse arquivo fica só no seu computador, porque o Git o ignora.

## Como testar

Na pasta do projeto:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests
```

Os testes usam um banco temporário e não mexem nos seus dados. Eles conferem as regras, a API e a entrega das telas. O que acontece no navegador, como os cliques, não tem teste automático.

## Limitações

- **Uso local:** o sistema foi feito para rodar só no próprio computador.
- **Sem login:** quem tem acesso ao computador vê e altera tudo.
- **Só dados fictícios:** não cadastre processos, nomes nem prazos reais.
- **Sem cálculo de prazo judicial:** a data limite é digitada pelo usuário.
- **Sem avisos externos:** o sistema não envia e-mails nem outras notificações.

Este repositório não contém chaves, senhas nem dados reais.

## Primeira etapa do estudo: o mentor de SQL

Antes do controle de prazos, criei no Microsoft Foundry um agente mentor de SQL e Qlik para iniciantes. O ponto de partida foi o módulo [Desenvolver agentes de IA com o Microsoft Foundry e o Visual Studio Code](https://learn.microsoft.com/pt-br/training/modules/develop-ai-agents-azure-vs-code/), do Microsoft Learn.

- [Configuração do ambiente](docs/01-ambiente.md): Azure, Foundry, modelo e VS Code
- [Instruções do mentor](agente/instrucoes.md): as versões, os testes e o motivo de cada mudança
- [Diário do projeto](docs/diario.md): entradas de 22 e 23/12/2026

O projeto mudou porque eu queria seis agentes conversando entre si para desenvolver um sistema.

Situação das etapas que estavam planejadas para o mentor:

| Etapa | Situação |
|---|---|
| Consulta a um dicionário de dados (RAG) | Pausada |
| Microsoft Learn via MCP | Pausada |
| Uso do agente por código Python | Continua, agora na automação dos agentes do controle de prazos |

## Documentação do controle de prazos

- [Requisitos](docs/requisitos.md)
- [Arquitetura](docs/arquitetura.md)
- [Diário do projeto](docs/diario.md)

## Autor

Guilherme Comaccio, estudante de Engenharia de Software na Universidade Católica de Brasília (UCB).
