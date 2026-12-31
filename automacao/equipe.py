"""Leva um pedido do Gerente até o código, com a sua aprovação em cada etapa.

Uso, na raiz do projeto:
    python automacao/equipe.py             começa pelo Gerente
    python automacao/equipe.py plano       começa pelo Arquiteto
    python automacao/equipe.py codigo      só implementa o plano aprovado
"""

import sys

from conversar_arquiteto import SAIDA as PLANO, conversar_com_arquiteto
from conversar_gerente import conversar_com_gerente
from implementar import implementar

ETAPAS = ["requisitos", "plano", "codigo"]


def confirmar(pergunta):
    return input(f"\n{pergunta} (s/n): ").strip().lower() == "s"


def main():
    inicio = sys.argv[1] if len(sys.argv) > 1 else "requisitos"
    if inicio not in ETAPAS:
        print(f"Etapa desconhecida. Use uma destas: {', '.join(ETAPAS)}.")
        return

    if inicio == "requisitos":
        print("=== 1. Requisitos, com o Gerente ===")
        if not conversar_com_gerente():
            return
        PLANO.unlink(missing_ok=True)  # o plano antigo não vale para os novos requisitos

    if inicio != "codigo":
        print("\n=== 2. Plano, com o Arquiteto ===")
        if not conversar_com_arquiteto():
            return

    print("\n=== 3. Código, com o Claude Code ===")
    if not confirmar("Começar a implementação? Ela usa o seu plano do Claude."):
        print("Parei. Para continuar depois: python automacao/equipe.py codigo")
        return
    if implementar():
        print("\nAgora é com você: revise, teste a tela e faça o commit.")


if __name__ == "__main__":
    main()
