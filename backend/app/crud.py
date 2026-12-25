"""Consultas SQL."""


def listar_processos(conexao, numero_parcial=""):
    """Lista os processos cujo número contém o trecho. Trecho vazio lista todos."""
    # instr procura o texto exato. Com LIKE, % e _ seriam curingas.
    linhas = conexao.execute(
        "SELECT * FROM processos WHERE instr(numero, ?) > 0 ORDER BY id",
        (numero_parcial,),
    ).fetchall()
    return [dict(linha) for linha in linhas]


def buscar_processo(conexao, processo_id):
    """Devolve o processo ou None, se ele não existir."""
    linha = conexao.execute(
        "SELECT * FROM processos WHERE id = ?", (processo_id,)
    ).fetchone()
    return dict(linha) if linha else None


def criar_processo(conexao, dados):
    """Cria o processo. O banco preenche o status com "ativo"."""
    cursor = conexao.execute(
        """
        INSERT INTO processos (numero, tipo, data_abertura, procurador_responsavel)
        VALUES (?, ?, ?, ?)
        """,
        (
            dados.numero,
            dados.tipo,
            dados.data_abertura.isoformat(),
            dados.procurador_responsavel,
        ),
    )
    return buscar_processo(conexao, cursor.lastrowid)


def editar_processo(conexao, processo_id, dados):
    """Edita o processo sem mexer no status. Devolve None se ele não existir."""
    conexao.execute(
        """
        UPDATE processos
        SET numero = ?, tipo = ?, data_abertura = ?, procurador_responsavel = ?
        WHERE id = ?
        """,
        (
            dados.numero,
            dados.tipo,
            dados.data_abertura.isoformat(),
            dados.procurador_responsavel,
            processo_id,
        ),
    )
    return buscar_processo(conexao, processo_id)
