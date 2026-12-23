# 1. Configuração do ambiente

## Pré-requisitos

- Visual Studio Code
- Conta Azure for Students ativa

## Passo a passo

1. Ativar a assinatura **Azure for Students** com o e-mail da faculdade.
2. Criar o projeto no [Microsoft Foundry](https://ai.azure.com), em uma região permitida pela assinatura (aqui, North Central US).
3. Implantar o modelo `gpt-4.1-mini` com o tipo Padrão Global, que cobra só pelo uso.
4. Instalar a extensão [Foundry Toolkit](https://marketplace.visualstudio.com/items?itemName=ms-windows-ai-studio.windows-ai-studio) no VS Code.
5. Entrar no Azure pela extensão, com a mesma conta da assinatura.
6. Conferir se o modelo aparece em **My Resources > Models** com status **Success**.

## Problemas encontrados

| Problema | Causa | Solução |
|---|---|---|
| O cadastro pedia CNPJ | Era o cadastro comum do Azure, não o de estudante | Usar a página do [Azure for Students](https://azure.microsoft.com/free/students) |
| Erro `InvalidTemplateDeployment` ao criar o projeto | A região West US 3 não é permitida na assinatura | Consultar as regiões em **Política > Atribuições** no portal do Azure |
| "Cota insuficiente" no gpt-5-mini | A assinatura não tem cota para esse modelo | Consultar **Gerenciar > Cota** no Foundry e usar um modelo com cota |

## Custos

O uso desconta do crédito de US$ 100 da assinatura. Quando o crédito acaba, o Azure desativa a assinatura.

## Atenção

A Microsoft prevê desativar o `gpt-4.1-mini` em 14/04/2027 ([calendário](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule)). Depois disso, será preciso trocar o modelo.
