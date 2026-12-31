"""Envia o seu pedido ao Gerente de Produto e salva os requisitos que você aprovar."""

import asyncio
from pathlib import Path

from conversa import conversar

VERSAO_DO_GERENTE = "4"

PASTA = Path(__file__).parent
PEDIDO = PASTA / "pedido.md"
SAIDA = PASTA / "saida" / "requisitos.md"

asyncio.run(
    conversar(
        "gerente-produto",
        VERSAO_DO_GERENTE,
        PEDIDO.read_text(encoding="utf-8"),
        "US-",
        SAIDA,
    )
)