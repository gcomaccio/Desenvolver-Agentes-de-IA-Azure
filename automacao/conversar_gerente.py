"""Envia o seu pedido ao Gerente de Produto e salva os requisitos que você aprovar."""

import asyncio
from pathlib import Path

from conversa import conversar

VERSAO_DO_GERENTE = "4"

PASTA = Path(__file__).parent
PEDIDO = PASTA / "pedido.md"
REQUISITOS = PASTA.parent / "docs" / "requisitos.md"
SAIDA = PASTA / "saida" / "requisitos.md"
TITULO = "# Mudança nos requisitos"

MENSAGEM = """O sistema já funciona. Analise só o pedido abaixo.
Leia os requisitos atuais antes de perguntar. Não pergunte o que já está neles
e avise se o pedido contrariar alguma regra.
Se algo estiver ambíguo, pergunte antes, sem usar o título abaixo.
Quando estiver tudo claro, comece o documento com o título "{titulo}" e escreva
só o que muda: histórias com critérios de aceite e regras novas ou alteradas.
Continue a numeração atual (US e RN). Não fale de código.

=== PEDIDO ===
{pedido}

=== REQUISITOS ATUAIS ===
{requisitos}
"""


def montar_mensagem():
    return MENSAGEM.format(
        titulo=TITULO,
        pedido=PEDIDO.read_text(encoding="utf-8"),
        requisitos=REQUISITOS.read_text(encoding="utf-8"),
    )


def conversar_com_gerente():
    """Devolve True se você aprovou os requisitos."""
    return asyncio.run(
        conversar(
            "gerente-produto", VERSAO_DO_GERENTE, montar_mensagem(), TITULO, SAIDA
        )
    )


if __name__ == "__main__":
    conversar_com_gerente()
