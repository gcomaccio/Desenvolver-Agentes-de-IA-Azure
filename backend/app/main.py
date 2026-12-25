"""Rotas da API."""

import sqlite3
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app import crud
from backend.app.database import abrir_conexao, criar_tabelas
from backend.app.schemas import ProcessoEntrada

PROCESSO_NAO_ENCONTRADO = "Processo não encontrado."
NUMERO_DUPLICADO = "Já existe um processo com este número."

# Nome de cada campo como aparece nas mensagens.
NOMES_DOS_CAMPOS = {
    "numero": "número",
    "tipo": "tipo",
    "data_abertura": "data de abertura",
    "procurador_responsavel": "procurador responsável",
    "processo_id": "identificador do processo",
}

# Os ids começam em 1. O limite de cima é o maior inteiro que o SQLite guarda:
# acima dele, a consulta falharia.
IdProcesso = Annotated[int, Path(ge=1, le=2**63 - 1)]


@asynccontextmanager
async def ao_iniciar(app):
    """Cria as tabelas quando a API sobe, e não quando o módulo é importado."""
    criar_tabelas()
    yield


app = FastAPI(title="Controle de prazos", lifespan=ao_iniciar)


def descrever_erro(campo, erro):
    """Monta a mensagem em português para um campo inválido."""
    nome = NOMES_DOS_CAMPOS[campo]
    valor = erro["input"]
    vazio = valor is None or (isinstance(valor, str) and not valor.strip())

    if erro["type"] == "missing" or vazio:
        return f"Preencha o campo {nome}."
    if campo == "tipo":
        return "O campo tipo deve ser cível, trabalhista ou tributário."
    if campo == "data_abertura":
        return "O campo data de abertura deve ter uma data válida, no formato AAAA-MM-DD."
    return f"O campo {nome} tem um valor inválido."


@app.exception_handler(RequestValidationError)
async def responder_dados_invalidos(request, excecao):
    """Troca a resposta 422 padrão, em inglês, por mensagens para a tela."""
    campos = {}
    for erro in excecao.errors():
        campo = erro["loc"][-1]
        if campo in NOMES_DOS_CAMPOS:
            campos[campo] = descrever_erro(campo, erro)

    # Sem campo conhecido, o problema é no pedido inteiro (ex.: JSON malformado).
    mensagem = " ".join(campos.values()) or "Os dados enviados são inválidos."
    return JSONResponse(status_code=422, content={"detail": mensagem, "campos": campos})


@app.get("/processos")
def listar_processos(numero_parcial: str = ""):
    # O número é salvo sem espaços nas pontas. Por isso, a busca também os retira.
    with abrir_conexao() as conexao:
        return crud.listar_processos(conexao, numero_parcial.strip())


@app.get("/processos/{processo_id}")
def mostrar_processo(processo_id: IdProcesso):
    with abrir_conexao() as conexao:
        processo = crud.buscar_processo(conexao, processo_id)
    if processo is None:
        raise HTTPException(404, PROCESSO_NAO_ENCONTRADO)
    return processo


# Nas duas rotas abaixo os dados já foram validados. Por isso, o único
# IntegrityError possível é o do UNIQUE: número duplicado (RN-01).


@app.post("/processos", status_code=201)
def criar_processo(dados: ProcessoEntrada):
    try:
        with abrir_conexao() as conexao:
            return crud.criar_processo(conexao, dados)
    except sqlite3.IntegrityError:
        raise HTTPException(409, NUMERO_DUPLICADO)


@app.put("/processos/{processo_id}")
def editar_processo(processo_id: IdProcesso, dados: ProcessoEntrada):
    try:
        with abrir_conexao() as conexao:
            processo = crud.editar_processo(conexao, processo_id, dados)
    except sqlite3.IntegrityError:
        raise HTTPException(409, NUMERO_DUPLICADO)
    if processo is None:
        raise HTTPException(404, PROCESSO_NAO_ENCONTRADO)
    return processo
