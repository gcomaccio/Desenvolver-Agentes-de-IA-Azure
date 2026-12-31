# Diário do projeto

## 30/12/2026: painel, revisor e ordem dos prazos

**Feito**
- Tela do painel de prazos, que passou a ser a página inicial. Com ela, as três telas ficaram prontas
- Agente Revisor criado no Claude Code. Com ele, são seis agentes
- Prazos cumpridos passaram a aparecer por último, no Painel e no Detalhe (regra RN-10)
- Os 297 testes automáticos passaram

**Erros encontrados**

| Erro | Causa | Correção |
|---|---|---|
| Prazos já cumpridos apareciam no topo, antes dos que ainda precisavam de atenção | A lista era ordenada só pela data limite, e os cumpridos com data mais antiga vinham primeiro | A lista mostra primeiro os não cumpridos e depois os cumpridos. Em cada grupo, da data mais antiga para a mais nova |
| No clique duplo, o segundo clique podia agir no prazo de outra linha | Ao marcar ou desmarcar, a lista muda de ordem, e outra linha pode ficar embaixo do mouse | Os botões das tabelas ignoram o segundo clique de um clique duplo |

**Aprendi**
- Os 297 testes passavam, mas mesmo assim havia um erro no clique duplo, aprendi que é sempre bom verificar, revisar e validar os testes

**Próximo passo**
- Automatizar a passagem dos textos do Foundry para o Claude Code, que hoje é feita à mão

## 26/12/2026: primeiras telas

**Feito**
- Tela da lista de processos
- Tela de detalhe do processo, com os prazos dele

**Erros encontrados**

| Erro | Causa | Correção |
|---|---|---|
| O sistema aceitava processo com data de abertura no futuro | Os requisitos não diziam se isso era permitido. Em 25/12, o caso foi anotado como dúvida em aberto | Regra RN-09: a data de abertura pode ser hoje ou antes. O backend recusa data futura, e a tela avisa no campo |

**Aprendi**
- No Claude Code, cada agente tem que ter uma descrição, e seu modo de agir, em arquivo Markdown
- É sempre bom ir desenvolvendo em uma branch alternativa com nome intuitivo para não comprometer a principal (main)

**Próximo passo**
- Criar o painel de prazos

## 25/12/2026: início do controle de prazos

**Por que o projeto mudou**
- Eu queria seis agentes conversando entre si para desenvolver um sistema

**Feito**
- Requisitos escritos pelo agente Gerente e arquitetura escrita pelo agente Arquiteto, os dois no Foundry. Revisei os textos e os trouxe à mão para a pasta `docs`
- Agentes Backend, QA e Frontend criados no Claude Code
- Cálculo da situação do prazo, com testes
- Banco de dados e rotas de processos e de prazos, com testes
- Excluir, encerrar e reabrir processos, com testes

**Dúvida que ficou aberta**
- A data de abertura de um processo pode estar no futuro? Neste dia, o sistema ainda permitia

**Aprendi**
- Ferramenta Microsoft Foundry para criar agentes
- Um agente é diferente de um modelo, um agente é composto por um modelo, instruções e ferramentas
- Os testes tanto em agentes quanto no código devem ser repetitivos e buscar melhorias

**Próximo passo**
- Criar as telas

## 23/12/2026: versão 1 do agente

**Feito**
- Instruções escritas, testadas e ajustadas no playground
- Agente `mentor-sql-qlik` salvo no Foundry

- Agente conferido no VS Code e melhorado até a versão 4

**Aprendi**
- `WHERE` filtra linhas antes de agrupar; `HAVING` filtra grupos depois da soma
- Em SQL, `10.000` vale 10. A consulta roda sem erro, mas o resultado sai errado
- Resposta de IA precisa ser conferida

**Próximo passo**
- Criar o dicionário de dados do banco fictício e ligá-lo ao agente (RAG)

## 22/12/2026: ambiente pronto

**Feito**
- Assinatura de estudante ativada
- Projeto `estudo-agentes` criado no Foundry
- Modelo `gpt-4.1-mini` implantado
- VS Code conectado ao projeto

**Próximo passo**
- Escrever e testar as instruções da versão 1 do agente

<!-- Modelo para as próximas entradas:

## DD/MM/AAAA: título

**Feito**
-

**Aprendi**
-

**Próximo passo**
-
-->
