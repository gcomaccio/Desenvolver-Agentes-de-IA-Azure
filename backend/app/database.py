"""Conexão com o banco SQLite e criação das tabelas."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Os testes podem trocar este valor. Ele é lido a cada conexão aberta.
CAMINHO_BANCO = Path(__file__).resolve().parents[1] / "prazos.db"

TABELA_PROCESSOS = """
CREATE TABLE IF NOT EXISTS processos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    numero TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL CHECK (tipo IN ('cível', 'trabalhista', 'tributário')),
    data_abertura DATE NOT NULL,
    procurador_responsavel TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ativo' CHECK (status IN ('ativo', 'encerrado'))
)
"""

TABELA_PRAZOS = """
CREATE TABLE IF NOT EXISTS prazos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    processo_id INTEGER NOT NULL REFERENCES processos(id) ON DELETE RESTRICT,
    descricao TEXT NOT NULL,
    data_limite DATE NOT NULL,
    cumprido BOOLEAN NOT NULL DEFAULT 0 CHECK (cumprido IN (0, 1))
)
"""


@contextmanager
def abrir_conexao():
    """Abre uma conexão para usar com "with" e sempre a fecha no final.

    Se tudo der certo, grava as mudanças. Se houver erro, desfaz.
    """
    conexao = sqlite3.connect(CAMINHO_BANCO)
    try:
        conexao.row_factory = sqlite3.Row  # permite ler as colunas pelo nome
        conexao.execute("PRAGMA foreign_keys = ON")
        with conexao:  # grava ou desfaz, mas não fecha
            yield conexao
    finally:
        conexao.close()


def criar_tabelas():
    """Cria as tabelas que ainda não existem."""
    with abrir_conexao() as conexao:
        conexao.execute(TABELA_PROCESSOS)
        conexao.execute(TABELA_PRAZOS)
