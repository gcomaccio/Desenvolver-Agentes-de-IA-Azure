"""Partes usadas nas conversas com o Gerente e com o Arquiteto."""

import os

from agent_framework.foundry import FoundryAgent
from azure.identity import AzureCliCredential
from dotenv import load_dotenv

MAXIMO_DE_MENSAGENS = 15  # impede um gasto sem fim


def ler_resposta(ultima_resposta, marca):
    """Pergunta de novo se a pessoa não digitar nada ou aprovar cedo demais."""
    while True:
        texto = input("\nVocê (ou aprovar / sair): ").strip()
        if texto.lower() == "aprovar" and marca not in ultima_resposta:
            print(f'Ainda não é o documento: falta "{marca}". Responda ao agente.')
        elif texto:
            return texto


async def conversar(nome, versao, mensagem, marca, saida):
    """Conversa com um agente do Foundry até você aprovar. Devolve True se aprovou.

    marca: texto que precisa estar na resposta para ela poder ser aprovada.
    saida: arquivo onde a resposta aprovada é salva.
    """
    load_dotenv()
    agente = FoundryAgent(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        agent_name=nome,
        agent_version=versao,
        credential=AzureCliCredential(),
    )
    sessao = agente.create_session()  # guarda a conversa entre as mensagens
    total_de_tokens = 0

    for numero in range(1, MAXIMO_DE_MENSAGENS + 1):
        resposta = await agente.run(mensagem, session=sessao)
        total_de_tokens += resposta.usage_details["total_token_count"]
        print(f"\n{nome}:\n{resposta.text}")
        print(f"\n[mensagem {numero} de {MAXIMO_DE_MENSAGENS}, {total_de_tokens} tokens]")

        mensagem = ler_resposta(resposta.text, marca)
        if mensagem.lower() == "aprovar":
            saida.parent.mkdir(exist_ok=True)
            saida.write_text(resposta.text, encoding="utf-8")
            print(f"\nSalvo em {saida}")
            return True
        if mensagem.lower() == "sair":
            print("Nada foi salvo.")
            return False

    print("Limite de mensagens atingido. Nada foi salvo.")
    return False