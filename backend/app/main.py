"""Rotas da API e entrega do frontend."""

import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path as Caminho
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app import crud
from backend.app.database import abrir_conexao, criar_tabelas
from backend.app.regras import abertura_no_futuro, calcular_situacao
from backend.app.schemas import (
    CumpridoEntrada,
    FiltroSituacao,
    PrazoEntrada,
    ProcessoEntrada,
)

# Calculada a partir deste arquivo: não depende de onde o servidor foi iniciado.
PASTA_FRONTEND = Caminho(__file__).resolve().parents[2] / "frontend"

PROCESSO_NAO_ENCONTRADO = "Processo não encontrado."
PRAZO_NAO_ENCONTRADO = "Prazo não encontrado."
NUMERO_DUPLICADO = "Já existe um processo com este número."
PROCESSO_COM_PRAZOS = "Este processo não pode ser excluído, porque tem prazos."
PROCESSO_COM_PRAZO_EM_ABERTO = (
    "Este processo não pode ser encerrado, porque tem prazo não cumprido."
)
PROCESSO_JA_ENCERRADO = "Este processo já está encerrado."
PROCESSO_JA_ATIVO = "Este processo já está ativo."
ABERTURA_NO_FUTURO = "A data de abertura não pode estar no futuro."

# Nome de cada campo como aparece nas mensagens.
NOMES_DOS_CAMPOS = {
    "numero": "número",
    "tipo": "tipo",
    "data_abertura": "data de abertura",
    "procurador_responsavel": "procurador responsável",
    "processo_id": "identificador do processo",
    "descricao": "descrição",
    "data_limite": "data limite",
    "cumprido": "cumprido",
    "situacao": "situação",
    "prazo_id": "identificador do prazo",
}

# Os ids começam em 1. O limite de cima é o maior inteiro que o SQLite guarda:
# acima dele, a consulta falharia.
Identificador = Annotated[int, Path(ge=1, le=2**63 - 1)]


@asynccontextmanager
async def ao_iniciar(app):
    """Cria as tabelas quando a API sobe, e não quando o módulo é importado."""
    criar_tabelas()
    yield


app = FastAPI(title="Controle de prazos", lifespan=ao_iniciar)

# Entrega os arquivos das telas. O FastAPI só procura na pasta quando nenhuma rota
# da API atende o endereço.
# fallback=None: endereço desconhecido dá 404, em vez de abrir a página inicial.
# check_dir=False: a API pode ser importada mesmo se a pasta ainda não existir.
app.frontend("/", directory=PASTA_FRONTEND, fallback=None, check_dir=False)


# Sem isto, o navegador pode usar um script.js antigo com o index.html novo.
# "no-cache" deixa guardar o arquivo, mas exige conferir se ele mudou antes de usar.
@app.middleware("http")
async def conferir_versao_nova(request, call_next):
    resposta = await call_next(request)
    resposta.headers["Cache-Control"] = "no-cache"
    return resposta


def descrever_erro(campo, erro):
    """Monta a mensagem em português para um campo inválido."""
    if erro["type"] == "abertura_no_futuro":
        return ABERTURA_NO_FUTURO

    nome = NOMES_DOS_CAMPOS[campo]
    if campo == "situacao":  # é um filtro opcional, então nunca falta preencher
        return (
            "O filtro situação deve ser pendente, perto_de_vencer, vencido ou cumprido."
        )

    valor = erro["input"]
    vazio = valor is None or (isinstance(valor, str) and not valor.strip())

    if erro["type"] == "missing" or vazio:
        return f"Preencha o campo {nome}."
    if campo == "tipo":
        return "O campo tipo deve ser cível, trabalhista ou tributário."
    if campo in ("data_abertura", "data_limite"):
        return f"O campo {nome} deve ter uma data válida, no formato AAAA-MM-DD."
    if campo == "cumprido":
        return "O campo cumprido deve ser verdadeiro (true) ou falso (false)."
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


def data_de_hoje():
    """Única origem da data atual. Os testes podem trocar esta função."""
    return date.today()


def recusar_abertura_no_futuro(data_abertura):
    """Responde 422 se a data de abertura for depois de hoje (RN-09).

    Usa o mesmo tipo de erro da validação dos campos. Assim, a resposta é montada
    por responder_dados_invalidos, no mesmo formato.
    """
    if abertura_no_futuro(data_abertura, data_de_hoje()):
        erro = {
            "type": "abertura_no_futuro",
            "loc": ("body", "data_abertura"),
            "input": data_abertura,
        }
        raise RequestValidationError([erro])


def exigir_processo(conexao, processo_id):
    """Devolve o processo ou responde 404."""
    processo = crud.buscar_processo(conexao, processo_id)
    if processo is None:
        raise HTTPException(404, PROCESSO_NAO_ENCONTRADO)
    return processo


@app.get("/processos")
def listar_processos(numero_parcial: str = "", procurador_parcial: str = ""):
    # O número e o procurador são salvos sem espaços nas pontas. Por isso, as
    # buscas também os retiram.
    with abrir_conexao() as conexao:
        return crud.listar_processos(
            conexao, numero_parcial.strip(), procurador_parcial.strip()
        )


@app.get("/processos/{processo_id}")
def mostrar_processo(processo_id: Identificador):
    with abrir_conexao() as conexao:
        processo = crud.buscar_processo(conexao, processo_id)
    if processo is None:
        raise HTTPException(404, PROCESSO_NAO_ENCONTRADO)
    return processo


# Nas duas rotas abaixo, a data futura é recusada antes de abrir o banco.
# Depois disso os dados já foram validados. Por isso, o único
# IntegrityError possível é o do UNIQUE: número duplicado (RN-01).


@app.post("/processos", status_code=201)
def criar_processo(dados: ProcessoEntrada):
    recusar_abertura_no_futuro(dados.data_abertura)
    try:
        with abrir_conexao() as conexao:
            return crud.criar_processo(conexao, dados)
    except sqlite3.IntegrityError:
        raise HTTPException(409, NUMERO_DUPLICADO)


@app.put("/processos/{processo_id}")
def editar_processo(processo_id: Identificador, dados: ProcessoEntrada):
    recusar_abertura_no_futuro(dados.data_abertura)
    try:
        with abrir_conexao() as conexao:
            processo = crud.editar_processo(conexao, processo_id, dados)
    except sqlite3.IntegrityError:
        raise HTTPException(409, NUMERO_DUPLICADO)
    if processo is None:
        raise HTTPException(404, PROCESSO_NAO_ENCONTRADO)
    return processo


# As rotas que verificam algo e depois gravam usam reservar_escrita=True. Assim,
# o processo não é encerrado no meio da gravação de um prazo, nem o contrário.


@app.delete("/processos/{processo_id}", status_code=204)
def excluir_processo(processo_id: Identificador):
    try:
        with abrir_conexao(reservar_escrita=True) as conexao:
            exigir_processo(conexao, processo_id)
            crud.excluir_processo(conexao, processo_id)
    except sqlite3.IntegrityError:  # ON DELETE RESTRICT: há prazos (RN-08)
        raise HTTPException(409, PROCESSO_COM_PRAZOS)


@app.post("/processos/{processo_id}/encerrar")
def encerrar_processo(processo_id: Identificador):
    with abrir_conexao(reservar_escrita=True) as conexao:
        processo = exigir_processo(conexao, processo_id)
        if processo["status"] == "encerrado":
            raise HTTPException(409, PROCESSO_JA_ENCERRADO)
        if crud.tem_prazo_em_aberto(conexao, processo_id):  # RN-07
            raise HTTPException(409, PROCESSO_COM_PRAZO_EM_ABERTO)
        return crud.mudar_status(conexao, processo_id, "encerrado")


@app.post("/processos/{processo_id}/reabrir")
def reabrir_processo(processo_id: Identificador):
    with abrir_conexao(reservar_escrita=True) as conexao:
        processo = exigir_processo(conexao, processo_id)
        if processo["status"] == "ativo":
            raise HTTPException(409, PROCESSO_JA_ATIVO)
        return crud.mudar_status(conexao, processo_id, "ativo")


# --- Prazos ---


def incluir_situacao(prazo, hoje):
    """Devolve o prazo com a situação, calculada a cada consulta (RN-04)."""
    data_limite = date.fromisoformat(prazo["data_limite"])
    situacao = calcular_situacao(data_limite, prazo["cumprido"], hoje)
    return prazo | {"situacao": situacao}


def filtrar_por_situacao(prazos, situacao):
    """Inclui a situação em cada prazo e aplica o filtro. Filtro vazio mostra todos."""
    hoje = data_de_hoje()
    prazos = [incluir_situacao(prazo, hoje) for prazo in prazos]
    return [prazo for prazo in prazos if situacao in ("", prazo["situacao"])]


def exigir_prazo(conexao, prazo_id):
    """Devolve o prazo ou responde 404."""
    prazo = crud.buscar_prazo(conexao, prazo_id)
    if prazo is None:
        raise HTTPException(404, PRAZO_NAO_ENCONTRADO)
    return prazo


def exigir_processo_ativo(conexao, processo_id, acao):
    """Responde 404 se o processo não existir e 409 se estiver encerrado (RN-06)."""
    processo = exigir_processo(conexao, processo_id)
    if processo["status"] == "encerrado":
        raise HTTPException(409, f"Processo encerrado não permite {acao} prazos.")


@app.get("/prazos")
def listar_prazos(situacao: FiltroSituacao = "", procurador_parcial: str = ""):
    # Como em listar_processos, a busca retira os espaços das pontas.
    with abrir_conexao() as conexao:
        prazos = crud.listar_prazos(conexao, procurador_parcial.strip())
    return filtrar_por_situacao(prazos, situacao)


@app.get("/processos/{processo_id}/prazos")
def listar_prazos_do_processo(
    processo_id: Identificador, situacao: FiltroSituacao = ""
):
    with abrir_conexao() as conexao:
        exigir_processo(conexao, processo_id)
        prazos = crud.listar_prazos_do_processo(conexao, processo_id)
    return filtrar_por_situacao(prazos, situacao)


@app.post("/processos/{processo_id}/prazos", status_code=201)
def criar_prazo(processo_id: Identificador, dados: PrazoEntrada):
    with abrir_conexao(reservar_escrita=True) as conexao:
        exigir_processo_ativo(conexao, processo_id, "criar")
        prazo = crud.criar_prazo(conexao, processo_id, dados)
    return incluir_situacao(prazo, data_de_hoje())


@app.put("/prazos/{prazo_id}")
def editar_prazo(prazo_id: Identificador, dados: PrazoEntrada):
    with abrir_conexao(reservar_escrita=True) as conexao:
        prazo = exigir_prazo(conexao, prazo_id)
        exigir_processo_ativo(conexao, prazo["processo_id"], "editar")
        prazo = crud.editar_prazo(conexao, prazo_id, dados)
    return incluir_situacao(prazo, data_de_hoje())


@app.delete("/prazos/{prazo_id}", status_code=204)
def excluir_prazo(prazo_id: Identificador):
    with abrir_conexao(reservar_escrita=True) as conexao:
        prazo = exigir_prazo(conexao, prazo_id)
        exigir_processo_ativo(conexao, prazo["processo_id"], "excluir")
        crud.excluir_prazo(conexao, prazo_id)


@app.post("/prazos/{prazo_id}/cumprido")
def marcar_prazo(prazo_id: Identificador, dados: CumpridoEntrada):
    with abrir_conexao(reservar_escrita=True) as conexao:
        prazo = exigir_prazo(conexao, prazo_id)
        # A RN-06 proíbe só desmarcar. Marcar continua permitido.
        if not dados.cumprido:
            exigir_processo_ativo(conexao, prazo["processo_id"], "desmarcar")
        prazo = crud.marcar_prazo(conexao, prazo_id, dados.cumprido)
    return incluir_situacao(prazo, data_de_hoje())
