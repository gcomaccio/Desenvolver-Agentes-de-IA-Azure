"""Consultas SQL."""

from backend.app.regras import procurador_contem


def listar_processos(conexao, numero_parcial="", procurador_parcial=""):
    """Lista os processos que atendem aos dois filtros. Trecho vazio não filtra."""
    # instr procura o texto exato. Com LIKE, % e _ seriam curingas.
    linhas = conexao.execute(
        "SELECT * FROM processos WHERE instr(numero, ?) > 0 ORDER BY id",
        (numero_parcial,),
    ).fetchall()
    # RN-11: o filtro é em Python porque o SQLite não iguala "É" e "é".
    return [
        dict(linha)
        for linha in linhas
        if procurador_contem(linha["procurador_responsavel"], procurador_parcial)
    ]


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


def excluir_processo(conexao, processo_id):
    """Exclui o processo. Se ele tiver prazos, o banco recusa (IntegrityError)."""
    conexao.execute("DELETE FROM processos WHERE id = ?", (processo_id,))


def mudar_status(conexao, processo_id, status):
    """Muda o status para "ativo" ou "encerrado"."""
    conexao.execute(
        "UPDATE processos SET status = ? WHERE id = ?", (status, processo_id)
    )
    return buscar_processo(conexao, processo_id)


def tem_prazo_em_aberto(conexao, processo_id):
    """Diz se o processo tem algum prazo não cumprido, seja qual for a data."""
    linha = conexao.execute(
        "SELECT 1 FROM prazos WHERE processo_id = ? AND cumprido = 0 LIMIT 1",
        (processo_id,),
    ).fetchone()
    return linha is not None


# Começo comum das consultas de prazos. O JOIN traz o número e o procurador do
# processo.
SELECIONAR_PRAZOS = """
SELECT prazos.id, prazos.processo_id, processos.numero AS numero_processo,
       processos.procurador_responsavel, prazos.descricao, prazos.data_limite,
       prazos.cumprido
FROM prazos
JOIN processos ON processos.id = prazos.processo_id
"""


def converter_prazo(linha):
    """Transforma a linha em dicionário, com cumprido em True ou False."""
    prazo = dict(linha)
    prazo["cumprido"] = bool(prazo["cumprido"])  # o SQLite guarda 0 ou 1
    return prazo


def listar_prazos(conexao, procurador_parcial=""):
    """Lista os prazos de todos os processos, na ordem da RN-10.

    Primeiro os não cumpridos, depois os cumpridos. Em cada grupo, da data limite
    mais antiga para a mais nova. O filtro por procurador segue a RN-12, e trecho
    vazio não filtra.
    """
    linhas = conexao.execute(
        SELECIONAR_PRAZOS + "ORDER BY prazos.cumprido, prazos.data_limite, prazos.id"
    ).fetchall()
    return [
        converter_prazo(linha)
        for linha in linhas
        if procurador_contem(linha["procurador_responsavel"], procurador_parcial)
    ]


def listar_prazos_do_processo(conexao, processo_id):
    """Lista os prazos de um processo, na mesma ordem de listar_prazos (RN-10)."""
    linhas = conexao.execute(
        SELECIONAR_PRAZOS
        + "WHERE prazos.processo_id = ? "
        "ORDER BY prazos.cumprido, prazos.data_limite, prazos.id",
        (processo_id,),
    ).fetchall()
    return [converter_prazo(linha) for linha in linhas]


def buscar_prazo(conexao, prazo_id):
    """Devolve o prazo ou None, se ele não existir."""
    linha = conexao.execute(
        SELECIONAR_PRAZOS + "WHERE prazos.id = ?", (prazo_id,)
    ).fetchone()
    return converter_prazo(linha) if linha else None


def criar_prazo(conexao, processo_id, dados):
    """Cria o prazo. O banco preenche cumprido com 0."""
    cursor = conexao.execute(
        "INSERT INTO prazos (processo_id, descricao, data_limite) VALUES (?, ?, ?)",
        (processo_id, dados.descricao, dados.data_limite.isoformat()),
    )
    return buscar_prazo(conexao, cursor.lastrowid)


def editar_prazo(conexao, prazo_id, dados):
    """Edita o prazo sem mexer em cumprido."""
    conexao.execute(
        "UPDATE prazos SET descricao = ?, data_limite = ? WHERE id = ?",
        (dados.descricao, dados.data_limite.isoformat(), prazo_id),
    )
    return buscar_prazo(conexao, prazo_id)


def excluir_prazo(conexao, prazo_id):
    conexao.execute("DELETE FROM prazos WHERE id = ?", (prazo_id,))


def marcar_prazo(conexao, prazo_id, cumprido):
    """Marca (True) ou desmarca (False) o prazo como cumprido."""
    conexao.execute(
        "UPDATE prazos SET cumprido = ? WHERE id = ?", (cumprido, prazo_id)
    )
    return buscar_prazo(conexao, prazo_id)
