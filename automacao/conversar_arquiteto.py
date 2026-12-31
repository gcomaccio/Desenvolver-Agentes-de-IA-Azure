"""Envia os requisitos aprovados ao Arquiteto e salva o plano que você aprovar."""

import asyncio
from pathlib import Path

from conversa import conversar

VERSAO_DO_ARQUITETO = "2"

PASTA = Path(__file__).parent
DOCS = PASTA.parent / "docs"
REQUISITOS = PASTA / "saida" / "requisitos.md"
SAIDA = PASTA / "saida" / "arquitetura.md"
TITULO = "# Mudança na arquitetura"

PEDIDO = """O sistema já funciona. Planeje só a mudança abaixo, já aprovada.
Escolha a solução mais simples e não reescreva a arquitetura inteira.
Diga: o que muda no backend, na API, na tela e em arquitetura.md, onde a regra é
aplicada, o que o QA deve testar e os riscos. Não escreva o código.
Comece o documento com o título "{titulo}".
Se algo estiver ambíguo, pergunte antes, sem usar esse título.

=== MUDANÇA APROVADA ===
{mudanca}

=== REQUISITOS ATUAIS ===
{requisitos}

=== ARQUITETURA ATUAL ===
{arquitetura}
"""


def montar_pedido():
    return PEDIDO.format(
        titulo=TITULO,
        mudanca=REQUISITOS.read_text(encoding="utf-8"),
        requisitos=(DOCS / "requisitos.md").read_text(encoding="utf-8"),
        arquitetura=(DOCS / "arquitetura.md").read_text(encoding="utf-8"),
    )


def conversar_com_arquiteto():
    """Devolve True se você aprovou o plano."""
    return asyncio.run(
        conversar(
            "arquiteto", VERSAO_DO_ARQUITETO, montar_pedido(), TITULO, SAIDA
        )
    )


if __name__ == "__main__":
    conversar_com_arquiteto()
