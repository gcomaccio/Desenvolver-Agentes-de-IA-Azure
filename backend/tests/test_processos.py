"""Testes das rotas de processos: listar, mostrar, criar e editar.

Os resultados esperados vêm de docs/requisitos.md (US-01, US-04, RN-01, RN-02),
de docs/arquitetura.md ("API") e de seis escolhas aprovadas pelo usuário, que
estão em "Escolhas da implementação", no mesmo documento:

1. Processo encerrado pode ser editado e continua encerrado.
2. Espaços nas pontas do número e do procurador responsável são retirados.
3. A busca por número diferencia maiúsculas de minúsculas.
4. O erro 422 traz "detail" (mensagem) e "campos" (mensagem de cada campo).
5. A busca por número ignora os espaços das pontas do trecho, mas não os do meio.
6. Identificador menor que 1 dá 422.
"""

import pytest
from fastapi.testclient import TestClient

from backend.app import database
from backend.app.main import app

DADOS = {
    "numero": "123",
    "tipo": "cível",
    "data_abertura": "2026-01-10",
    "procurador_responsavel": "Ana Souza",
}

# Nome de cada campo na API e como requisitos.md o chama.
NOMES_DOS_CAMPOS = {
    "numero": "número",
    "tipo": "tipo",
    "data_abertura": "data de abertura",
    "procurador_responsavel": "procurador responsável",
}

AUSENTE = object()  # indica que o campo não deve ser enviado


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    """API ligada a um banco temporário, novo em cada teste."""
    monkeypatch.setattr(database, "CAMINHO_BANCO", tmp_path / "teste.db")
    with TestClient(app) as cliente:
        yield cliente


def criar(cliente, **mudancas):
    """Prepara o teste: cria um processo válido e o devolve."""
    resposta = cliente.post("/processos", json=DADOS | mudancas)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def encerrar(processo_id):
    """Muda o status direto no banco temporário, pois ainda não há rota para isso."""
    with database.abrir_conexao() as conexao:
        conexao.execute(
            "UPDATE processos SET status = 'encerrado' WHERE id = ?", (processo_id,)
        )


def listar(cliente):
    return cliente.get("/processos").json()


def conferir_erro(resposta, codigo):
    """Arquitetura: todo erro traz uma mensagem que a tela possa mostrar."""
    assert resposta.status_code == codigo, resposta.text
    mensagem = resposta.json()["detail"]
    assert isinstance(mensagem, str) and mensagem.strip()


def conferir_campos_invalidos(resposta, *campos):
    """Escolha 4: o 422 indica todos os campos com erro, e só eles."""
    conferir_erro(resposta, 422)
    corpo = resposta.json()
    assert set(corpo["campos"]) == set(campos)
    for campo in campos:
        assert NOMES_DOS_CAMPOS[campo] in corpo["campos"][campo]
        assert NOMES_DOS_CAMPOS[campo] in corpo["detail"]


# --- Listar e mostrar ---


def test_lista_sem_processos_devolve_200_e_lista_vazia(cliente):
    resposta = cliente.get("/processos")

    assert resposta.status_code == 200
    assert resposta.json() == []


def test_mostrar_processo_devolve_o_processo_do_id_pedido(cliente):
    criar(cliente, numero="111")
    pedido = criar(cliente, numero="222")

    resposta = cliente.get(f"/processos/{pedido['id']}")

    assert resposta.status_code == 200
    assert resposta.json() == pedido


def test_mostrar_processo_que_nao_existe_devolve_404(cliente):
    conferir_erro(cliente.get("/processos/999"), 404)


# Os documentos não dizem qual dos dois códigos usar aqui, mas não preveem falha interna.
@pytest.mark.parametrize(
    "processo_id",
    [
        pytest.param("abc", id="texto"),
        pytest.param(2**63, id="acima_do_maior_inteiro_do_sqlite"),
    ],
)
def test_id_impossivel_devolve_404_ou_422(cliente, processo_id):
    assert cliente.get(f"/processos/{processo_id}").status_code in (404, 422)


# Escolha 6. Aqui 404 não serve: sem a regra, o id 0 seria só um processo que não existe.
@pytest.mark.parametrize(
    "processo_id",
    [
        pytest.param(0, id="zero"),
        pytest.param(-(2**63) - 1, id="abaixo_do_menor_inteiro_do_sqlite"),
    ],
)
def test_mostrar_com_id_menor_que_1_devolve_422(cliente, processo_id):
    conferir_erro(cliente.get(f"/processos/{processo_id}"), 422)


# --- Criar ---


# US-01 e arquitetura: cria com status "ativo" e aparece na lista.
@pytest.mark.parametrize("tipo", ["cível", "trabalhista", "tributário"])
def test_criar_processo_salva_os_dados_com_status_ativo(cliente, tipo):
    dados = DADOS | {"tipo": tipo}

    resposta = cliente.post("/processos", json=dados)

    assert resposta.status_code == 201
    processo = resposta.json()
    assert processo == dados | {"id": processo["id"], "status": "ativo"}
    assert listar(cliente) == [processo]


def test_criar_ignora_status_enviado(cliente):
    assert criar(cliente, status="encerrado")["status"] == "ativo"


def test_criar_aceita_29_de_fevereiro_em_ano_bissexto(cliente):
    assert criar(cliente, data_abertura="2028-02-29")["data_abertura"] == "2028-02-29"


# Escolha 2.
def test_criar_retira_espacos_das_pontas_e_mantem_os_do_meio(cliente):
    criar(cliente, numero="  12 3 ", procurador_responsavel=" Ana Souza  ")

    [salvo] = listar(cliente)
    assert salvo["numero"] == "12 3"
    assert salvo["procurador_responsavel"] == "Ana Souza"


# RN-02 e US-01.
@pytest.mark.parametrize(
    "campo, valor",
    [
        pytest.param("numero", AUSENTE, id="numero_ausente"),
        pytest.param("tipo", AUSENTE, id="tipo_ausente"),
        pytest.param("data_abertura", AUSENTE, id="data_ausente"),
        pytest.param("procurador_responsavel", AUSENTE, id="procurador_ausente"),
        pytest.param("numero", "", id="numero_vazio"),
        pytest.param("tipo", "", id="tipo_vazio"),
        pytest.param("data_abertura", "", id="data_vazia"),
        pytest.param("procurador_responsavel", "", id="procurador_vazio"),
        pytest.param("numero", "   ", id="numero_so_com_espacos"),
        pytest.param("procurador_responsavel", "   ", id="procurador_so_com_espacos"),
        pytest.param("numero", None, id="numero_nulo"),
    ],
)
def test_criar_sem_um_campo_indica_o_campo_e_nao_salva(cliente, campo, valor):
    dados = DADOS | {campo: valor}
    if valor is AUSENTE:
        del dados[campo]

    resposta = cliente.post("/processos", json=dados)

    conferir_campos_invalidos(resposta, campo)
    assert listar(cliente) == []


# Arquitetura: data inválida ou valor não permitido dá 422.
@pytest.mark.parametrize(
    "campo, valor",
    [
        pytest.param("data_abertura", "2026-02-30", id="dia_que_nao_existe"),
        pytest.param("data_abertura", "2026-02-29", id="29_de_fevereiro_em_ano_comum"),
        pytest.param("data_abertura", "10/01/2026", id="data_no_formato_brasileiro"),
        # Em segundos desde 1970, este número é 10/01/2026. Não deve virar data.
        pytest.param("data_abertura", 1768003200, id="numero_no_lugar_da_data"),
        pytest.param("tipo", "criminal", id="tipo_que_nao_existe"),
        pytest.param("tipo", "civel", id="tipo_sem_acento"),
        pytest.param("tipo", "Cível", id="tipo_com_maiuscula"),
    ],
)
def test_criar_com_valor_invalido_indica_o_campo_e_nao_salva(cliente, campo, valor):
    resposta = cliente.post("/processos", json=DADOS | {campo: valor})

    conferir_campos_invalidos(resposta, campo)
    assert listar(cliente) == []


# Escolha 4: o formato do erro é o mesmo quando não há um campo para indicar.
def test_criar_com_json_malformado_devolve_422_sem_campos(cliente):
    resposta = cliente.post(
        "/processos", content="{", headers={"Content-Type": "application/json"}
    )

    conferir_erro(resposta, 422)
    assert resposta.json()["campos"] == {}


# RN-01 e escolha 2.
@pytest.mark.parametrize("numero", ["123", "123 ", " 123"])
def test_criar_com_numero_repetido_devolve_409_e_nao_salva(cliente, numero):
    existente = criar(cliente, numero="123")

    resposta = cliente.post(
        "/processos",
        json=DADOS | {"numero": numero, "procurador_responsavel": "Bruno Lima"},
    )

    conferir_erro(resposta, 409)
    assert listar(cliente) == [existente]


# --- Editar ---


# US-01: a lista mostra os dados novos, e só o processo editado muda.
def test_editar_troca_todos_os_dados_so_do_processo_pedido(cliente):
    outro = criar(cliente, numero="111")
    antigo = criar(cliente, numero="222")
    novos = {
        "numero": "333",
        "tipo": "tributário",
        "data_abertura": "2025-12-31",
        "procurador_responsavel": "Bruno Lima",
    }

    resposta = cliente.put(f"/processos/{antigo['id']}", json=novos)

    assert resposta.status_code == 200
    editado = novos | {"id": antigo["id"], "status": "ativo"}
    assert resposta.json() == editado
    assert sorted(listar(cliente), key=lambda p: p["numero"]) == [outro, editado]


# RN-01: o número é único, mas o processo não é repetido dele mesmo.
def test_editar_mantendo_o_proprio_numero_salva(cliente):
    processo = criar(cliente)

    resposta = cliente.put(
        f"/processos/{processo['id']}",
        json=DADOS | {"procurador_responsavel": "Bruno Lima"},
    )

    assert resposta.status_code == 200
    assert listar(cliente) == [processo | {"procurador_responsavel": "Bruno Lima"}]


# RN-01 e escolha 2.
@pytest.mark.parametrize("numero", ["111", "111 "])
def test_editar_com_numero_de_outro_devolve_409_e_nao_salva(cliente, numero):
    criar(cliente, numero="111")
    processo = criar(cliente, numero="222")
    antes = listar(cliente)

    resposta = cliente.put(
        f"/processos/{processo['id']}",
        json=DADOS | {"numero": numero, "procurador_responsavel": "Bruno Lima"},
    )

    conferir_erro(resposta, 409)
    assert listar(cliente) == antes


# RN-02 e escolha 4: com vários campos vazios, todos são indicados.
def test_editar_com_todos_os_campos_vazios_indica_todos_e_nao_salva(cliente):
    processo = criar(cliente)

    resposta = cliente.put(
        f"/processos/{processo['id']}", json=dict.fromkeys(DADOS, "")
    )

    conferir_campos_invalidos(resposta, *DADOS)
    assert listar(cliente) == [processo]


def test_editar_processo_que_nao_existe_devolve_404_e_nao_cria(cliente):
    conferir_erro(cliente.put("/processos/999", json=DADOS), 404)
    assert listar(cliente) == []


# Escolha 6. Os dados são válidos, então o 422 só pode vir do id.
def test_editar_com_id_0_devolve_422(cliente):
    conferir_erro(cliente.put("/processos/0", json=DADOS), 422)


# Escolha 1.
def test_editar_processo_encerrado_salva_e_continua_encerrado(cliente):
    processo = criar(cliente)
    encerrar(processo["id"])

    resposta = cliente.put(
        f"/processos/{processo['id']}", json=DADOS | {"numero": "456"}
    )

    assert resposta.status_code == 200
    assert listar(cliente) == [processo | {"numero": "456", "status": "encerrado"}]


# Arquitetura: o PUT não muda o status, nem quando alguém o envia.
def test_editar_ignora_status_enviado(cliente):
    processo = criar(cliente)

    cliente.put(f"/processos/{processo['id']}", json=DADOS | {"status": "encerrado"})

    assert listar(cliente)[0]["status"] == "ativo"


# --- Buscar por parte do número (US-04) ---


@pytest.mark.parametrize(
    "trecho, esperados",
    [
        pytest.param("0001", {"0001-AB.2026"}, id="inicio"),
        pytest.param("-AB.", {"0001-AB.2026"}, id="meio"),
        pytest.param("2026", {"0001-AB.2026", "0002-CD.2026"}, id="fim_de_dois_numeros"),
        pytest.param("0001-AB.2026", {"0001-AB.2026"}, id="numero_inteiro"),
        pytest.param("", {"0001-AB.2026", "0002-CD.2026", "50%_X"}, id="vazio_mostra_todos"),
        pytest.param("9999", set(), id="sem_resultado"),
        # Escolha 3.
        pytest.param("ab", set(), id="diferencia_maiusculas"),
        # Escolha 5.
        pytest.param("  0001 ", {"0001-AB.2026"}, id="ignora_espacos_das_pontas"),
        pytest.param("00 01", set(), id="nao_ignora_espaco_do_meio"),
        # O trecho é texto comum: não é curinga nem comando SQL.
        pytest.param("%", {"50%_X"}, id="porcentagem"),
        pytest.param("_", {"50%_X"}, id="sublinhado"),
        pytest.param("' OR '1'='1", set(), id="comando_sql"),
    ],
)
def test_busca_mostra_so_os_processos_com_o_trecho(cliente, trecho, esperados):
    for numero in ("0001-AB.2026", "0002-CD.2026", "50%_X"):
        criar(cliente, numero=numero)

    resposta = cliente.get("/processos", params={"numero_parcial": trecho})

    assert resposta.status_code == 200
    encontrados = [processo["numero"] for processo in resposta.json()]
    assert len(encontrados) == len(esperados)
    assert set(encontrados) == esperados
