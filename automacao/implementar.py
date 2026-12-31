"""Chama o Claude Code para implementar o plano que você aprovou."""

import json
import os
import shutil
import subprocess

from conversar_arquiteto import REQUISITOS, SAIDA as PLANO

RAIZ = PLANO.parent.parent.parent
RELATORIO = PLANO.parent / "relatorio.md"
TEMPO_MAXIMO = 60 * 60  # segundos: uma hora

PROMPT = """Implemente a mudança aprovada em automacao/saida/requisitos.md e
automacao/saida/arquitetura.md. Leia os dois antes de começar. Se eles se
contradisserem ou contrariarem o código atual, pare e explique, sem inventar.

1. Registre as histórias e regras em docs/requisitos.md, no formato que já existe,
   e a mudança em docs/arquitetura.md, inclusive nas escolhas que ficaram
   desatualizadas. Não copie o plano inteiro.
2. Use o agente backend e o agente frontend só para o que o plano pede.
3. Use o agente qa para testar as regras novas. Acrescente no máximo 6 testes.
4. Por último, use o agente revisor. Se ele pedir correção, devolva ao agente
   responsável e revise de novo, no máximo 3 rodadas.

Não faça commit nem push, não instale nada e não use backend/prazos.db. Não ligue
servidores: eu testo a tela. No fim, mostre o resultado dos testes, o relatório do
revisor, as escolhas que não estavam nos documentos e um roteiro curto de teste.
"""

# O que o Claude Code pode fazer sem perguntar, além de editar arquivos do projeto.
PERMITIDO = [
    f"{terminal}({comando} *)"
    for terminal in ("Bash", "PowerShell")
    for comando in (
        ".venv/Scripts/python.exe -m pytest",
        ".venv\\Scripts\\python.exe -m pytest",
        "python -m pytest",
        "git status",
        "git diff",
        "git log",
    )
]
# O que ele nunca pode fazer. A proibição vale mais que a permissão.
PROIBIDO = [
    f"{terminal}({comando} *)"
    for terminal in ("Bash", "PowerShell")
    for comando in ("git commit", "git push", "git merge", "git reset", "pip")
] + ["mcp__*"]  # nenhum conector, como e-mail ou agenda


def git(*argumentos):
    """Roda um comando do Git e devolve o texto da resposta."""
    resultado = subprocess.run(
        ["git", *argumentos],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return resultado.stdout.strip()


def encontrar_problema():
    """Diz o que impede a implementação, ou devolve None se estiver tudo pronto."""
    if not REQUISITOS.exists() or not PLANO.exists():
        return "Faltam os requisitos ou o plano aprovado."
    if git("branch", "--show-current") == "main":
        return "Você está na main. Crie um branch para a mudança."
    if git("status", "--porcelain", "--", "backend", "docs", "frontend"):
        return "Há mudanças sem commit em backend, docs ou frontend."
    if not shutil.which("claude"):
        return "O comando claude não foi encontrado."
    return None


def implementar():
    """Devolve True se o Claude Code terminou sem erro."""
    problema = encontrar_problema()
    if problema:
        print(f"\nNão comecei. {problema}")
        return False

    print("\nClaude Code trabalhando. Pode levar meia hora, sem mostrar nada...")
    comando = [
        shutil.which("claude"),
        "-p",
        "--output-format", "json",
        "--permission-mode", "acceptEdits",
        "--allowedTools", ",".join(PERMITIDO),
        "--disallowedTools", ",".join(PROIBIDO),
    ]
    # Sem a chave, ele usa o plano do Claude. O limite de espera (em milissegundos)
    # evita que ele encerre antes de os agentes terminarem.
    ambiente = os.environ | {
        "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": str(TEMPO_MAXIMO * 1000)
    }
    ambiente.pop("ANTHROPIC_API_KEY", None)

    try:
        processo = subprocess.run(
            comando,
            input=PROMPT,
            cwd=RAIZ,
            env=ambiente,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TEMPO_MAXIMO,
        )
    except subprocess.TimeoutExpired:
        print("Passou de uma hora. Parei. Veja o que mudou com git status.")
        return False

    try:
        resposta = json.loads(processo.stdout)
    except json.JSONDecodeError:
        print(f"O Claude Code falhou:\n{processo.stdout}\n{processo.stderr}")
        return False

    partes = [*resposta.get("earlier_results", []), resposta.get("result", "")]
    RELATORIO.write_text("\n\n".join(partes), encoding="utf-8")
    print(f"\n{RELATORIO.read_text(encoding='utf-8')}\n\nSalvo em {RELATORIO}")
    for negado in resposta.get("permission_denials", []):
        print(f"Negado: {negado.get('tool_name')} {negado.get('tool_input')}")
    return not resposta.get("is_error")


if __name__ == "__main__":
    implementar()
