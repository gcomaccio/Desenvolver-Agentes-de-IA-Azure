"""Testes das rotas de processos: listar, mostrar, criar, editar, excluir,
encerrar e reabrir.

Os resultados esperados vêm de docs/requisitos.md (US-01, US-04 a US-07,
RN-01, RN-02, RN-05 a RN-09, RN-11), de docs/arquitetura.md ("API" e "Decisões e
riscos") e de dez escolhas aprovadas pelo usuário, que estão em "Escolhas da
implementação", no mesmo documento:

1. Processo encerrado pode ser editado e continua encerrado.
2. Espaços nas pontas do número e do procurador responsável são retirados.
3. A busca por número diferencia maiúsculas de minúsculas.
4. O erro 422 traz "detail" (mensagem) e "campos" (mensagem de cada campo).
5. A busca por número ignora os espaços das pontas do trecho, mas não os do meio.
6. Identificador menor que 1 dá 422.
7. Encerrar processo já encerrado e reabrir processo já ativo dão 409.
8. Encerrar e reabrir devolvem o processo completo, e só o status muda.
9. Processo encerrado sem prazos pode ser excluído.
10. A busca por procurador também ignora os espaços das pontas do trecho, e nela
    "%" é um caractere comum.

Em todos os testes, hoje é 10/01/2026, como no exemplo da RN-05.
"""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Event

import pytest
from fastapi.testclient import TestClient

from backend.app import crud, database, main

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

# RN-09: a data de abertura pode ser hoje ou antes, mas não depois.
ABERTURAS_ACEITAS = pytest.mark.parametrize(
    "data_abertura",
    [pytest.param("2026-01-09", id="ontem"), pytest.param("2026-01-10", id="hoje")],
)
AMANHA = "2026-01-11"


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    """API ligada a um banco temporário, novo em cada teste, com o dia fixo."""
    monkeypatch.setattr(database, "CAMINHO_BANCO", tmp_path / "teste.db")
    monkeypatch.setattr(main, "data_de_hoje", lambda: date(2026, 1, 10))
    with TestClient(main.app) as cliente:
        yield cliente


def criar(cliente, **mudancas):
    """Prepara o teste: cria um processo válido e o devolve."""
    resposta = cliente.post("/processos", json=DADOS | mudancas)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def criar_prazo(cliente, processo_id, data_limite="2026-01-18", cumprido=False):
    """Prepara o teste: cria um prazo, marca se for o caso, e o devolve."""
    resposta = cliente.post(
        f"/processos/{processo_id}/prazos",
        json={"descricao": "Contestação", "data_limite": data_limite},
    )
    assert resposta.status_code == 201, resposta.text
    if cumprido:
        rota = f"/prazos/{resposta.json()['id']}/cumprido"
        resposta = cliente.post(rota, json={"cumprido": True})
        assert resposta.status_code == 200, resposta.text
    return resposta.json()


def encerrar(cliente, processo_id):
    """Prepara o teste: encerra o processo pela API e o devolve."""
    resposta = cliente.post(f"/processos/{processo_id}/encerrar")
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def listar(cliente):
    return cliente.get("/processos").json()


def listar_prazos(cliente):
    return cliente.get("/prazos").json()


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
    assert criar(cliente, data_abertura="2024-02-29")["data_abertura"] == "2024-02-29"


# RN-09.
@ABERTURAS_ACEITAS
def test_criar_com_abertura_ate_hoje_salva(cliente, data_abertura):
    processo = criar(cliente, data_abertura=data_abertura)

    assert processo["data_abertura"] == data_abertura
    assert listar(cliente) == [processo]


def test_criar_com_abertura_amanha_indica_o_campo_e_nao_salva(cliente):
    resposta = cliente.post("/processos", json=DADOS | {"data_abertura": AMANHA})

    conferir_campos_invalidos(resposta, "data_abertura")
    assert "futuro" in resposta.json()["detail"]
    assert listar(cliente) == []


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


# RN-09. O processo começa com outra data, para provar que a nova foi salva.
@ABERTURAS_ACEITAS
def test_editar_com_abertura_ate_hoje_salva(cliente, data_abertura):
    processo = criar(cliente, data_abertura="2026-01-02")

    resposta = cliente.put(
        f"/processos/{processo['id']}", json=DADOS | {"data_abertura": data_abertura}
    )

    assert resposta.status_code == 200
    assert listar(cliente) == [processo | {"data_abertura": data_abertura}]


# O número também muda no pedido: nenhum dos dois campos pode ser salvo.
def test_editar_com_abertura_amanha_indica_o_campo_e_nao_salva(cliente):
    processo = criar(cliente)

    resposta = cliente.put(
        f"/processos/{processo['id']}",
        json=DADOS | {"numero": "456", "data_abertura": AMANHA},
    )

    conferir_campos_invalidos(resposta, "data_abertura")
    assert "futuro" in resposta.json()["detail"]
    assert listar(cliente) == [processo]


def test_editar_processo_que_nao_existe_devolve_404_e_nao_cria(cliente):
    conferir_erro(cliente.put("/processos/999", json=DADOS), 404)
    assert listar(cliente) == []


# Arquitetura: se houver mais de um erro, o 422 vem antes do 404.
def test_editar_processo_que_nao_existe_com_abertura_amanha_devolve_422(cliente):
    resposta = cliente.put("/processos/999", json=DADOS | {"data_abertura": AMANHA})

    conferir_campos_invalidos(resposta, "data_abertura")


# Escolha 6. Os dados são válidos, então o 422 só pode vir do id.
def test_editar_com_id_0_devolve_422(cliente):
    conferir_erro(cliente.put("/processos/0", json=DADOS), 422)


# Escolha 1.
def test_editar_processo_encerrado_salva_e_continua_encerrado(cliente):
    processo = criar(cliente)
    encerrar(cliente, processo["id"])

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


# --- Filtrar por procurador (US-07, RN-11) ---


@pytest.mark.parametrize(
    "trecho, esperados",
    [
        pytest.param("érica", ["Érica Lima"], id="minusculas_encontram_maiuscula"),
        pytest.param("JOÃO", ["João Reis"], id="maiusculas_encontram_minusculas"),
        pytest.param("erica", [], id="sem_acento_nao_encontra"),
        # Escolha 10. O nome inteiro prova que os espaços saem das duas pontas.
        pytest.param("  Érica Lima  ", ["Érica Lima"], id="ignora_espacos_das_pontas"),
        pytest.param("%", ["Rui 50% Melo"], id="porcentagem"),
    ],
)
def test_filtro_mostra_so_os_processos_do_procurador(cliente, trecho, esperados):
    for numero, nome in (("1", "Érica Lima"), ("2", "João Reis"), ("3", "Rui 50% Melo")):
        criar(cliente, numero=numero, procurador_responsavel=nome)

    resposta = cliente.get("/processos", params={"procurador_parcial": trecho})

    assert resposta.status_code == 200
    assert [p["procurador_responsavel"] for p in resposta.json()] == esperados


def test_filtros_juntos_mostram_so_o_processo_que_atende_aos_dois(cliente):
    criar(cliente, numero="2026-A", procurador_responsavel="João Reis")  # só o número
    criar(cliente, numero="2025-B", procurador_responsavel="Érica Lima")  # só o nome
    dos_dois = criar(cliente, numero="2026-C", procurador_responsavel="Érica Lima")
    criar(cliente, numero="2025-D", procurador_responsavel="João Reis")  # nenhum

    resposta = cliente.get(
        "/processos", params={"numero_parcial": "2026", "procurador_parcial": "érica"}
    )

    assert resposta.status_code == 200
    assert resposta.json() == [dos_dois]


# --- Excluir (US-05, RN-08) ---


# O outro processo tem prazo: ele não impede a exclusão nem é afetado por ela.
@pytest.mark.parametrize(
    "encerrado",
    [pytest.param(False, id="ativo"), pytest.param(True, id="encerrado")],  # escolha 9
)
def test_excluir_processo_sem_prazos_remove_so_o_pedido(cliente, encerrado):
    outro = criar(cliente, numero="111")
    prazo_do_outro = criar_prazo(cliente, outro["id"])
    processo = criar(cliente, numero="222")
    if encerrado:
        encerrar(cliente, processo["id"])

    resposta = cliente.delete(f"/processos/{processo['id']}")

    assert resposta.status_code == 204
    assert resposta.content == b""
    assert listar(cliente) == [outro]
    assert listar_prazos(cliente) == [prazo_do_outro]


@pytest.mark.parametrize(
    "cumprido, encerrado",
    [
        pytest.param(False, False, id="prazo_em_aberto"),
        pytest.param(True, False, id="prazo_cumprido"),
        pytest.param(True, True, id="prazo_cumprido_em_processo_encerrado"),
    ],
)
def test_excluir_processo_com_prazo_devolve_409_e_nada_muda(cliente, cumprido, encerrado):
    processo = criar(cliente)
    prazo = criar_prazo(cliente, processo["id"], cumprido=cumprido)
    if encerrado:
        processo = encerrar(cliente, processo["id"])

    resposta = cliente.delete(f"/processos/{processo['id']}")

    conferir_erro(resposta, 409)
    assert "prazo" in resposta.json()["detail"]  # US-05: mostra o motivo
    assert listar(cliente) == [processo]
    assert listar_prazos(cliente) == [prazo]


# --- Encerrar (US-06, RN-07) ---


# Escolha 8. O prazo em aberto é de outro processo, então não impede.
@pytest.mark.parametrize(
    "datas_dos_cumpridos",
    [
        pytest.param([], id="sem_prazos"),
        # Sem a marcação, estes prazos estariam vencido e pendente.
        pytest.param(["2026-01-09", "2026-01-18"], id="so_com_cumpridos"),
    ],
)
def test_encerrar_sem_prazo_em_aberto_muda_so_o_status_do_pedido(
    cliente, datas_dos_cumpridos
):
    outro = criar(cliente, numero="111")
    criar_prazo(cliente, outro["id"])
    processo = criar(cliente, numero="222")
    for data_limite in datas_dos_cumpridos:
        criar_prazo(cliente, processo["id"], data_limite, cumprido=True)
    prazos = listar_prazos(cliente)

    resposta = cliente.post(f"/processos/{processo['id']}/encerrar")

    assert resposta.status_code == 200
    encerrado = processo | {"status": "encerrado"}
    assert resposta.json() == encerrado
    assert listar(cliente) == [outro, encerrado]
    assert listar_prazos(cliente) == prazos


# As datas são os limites da RN-05.
@pytest.mark.parametrize(
    "data_limite, situacao",
    [
        ("2026-01-09", "vencido"),
        ("2026-01-10", "perto_de_vencer"),
        ("2026-01-17", "perto_de_vencer"),
        ("2026-01-18", "pendente"),
    ],
)
@pytest.mark.parametrize(
    "com_cumprido",
    [pytest.param(False, id="sozinho"), pytest.param(True, id="junto_de_um_cumprido")],
)
def test_encerrar_com_prazo_em_aberto_devolve_409_e_continua_ativo(
    cliente, com_cumprido, data_limite, situacao
):
    processo = criar(cliente)
    if com_cumprido:
        criar_prazo(cliente, processo["id"], cumprido=True)
    assert criar_prazo(cliente, processo["id"], data_limite)["situacao"] == situacao
    prazos = listar_prazos(cliente)

    resposta = cliente.post(f"/processos/{processo['id']}/encerrar")

    conferir_erro(resposta, 409)
    assert "prazo" in resposta.json()["detail"]
    assert listar(cliente) == [processo]
    assert listar_prazos(cliente) == prazos


# --- Reabrir (US-06) ---


# Escolha 8. O processo volta a ser igual ao que era antes de encerrar.
def test_reabrir_volta_so_o_processo_pedido_para_ativo(cliente):
    outro = encerrar(cliente, criar(cliente, numero="111")["id"])
    processo = criar(cliente, numero="222")
    prazo = criar_prazo(cliente, processo["id"], cumprido=True)
    encerrar(cliente, processo["id"])

    resposta = cliente.post(f"/processos/{processo['id']}/reabrir")

    assert resposta.status_code == 200
    assert resposta.json() == processo
    assert listar(cliente) == [outro, processo]
    assert listar_prazos(cliente) == [prazo]


# Escolha 7.
@pytest.mark.parametrize("acao, encerrado", [("encerrar", True), ("reabrir", False)])
def test_repetir_o_status_atual_devolve_409_e_nada_muda(cliente, acao, encerrado):
    processo = criar(cliente)
    if encerrado:
        processo = encerrar(cliente, processo["id"])

    conferir_erro(cliente.post(f"/processos/{processo['id']}/{acao}"), 409)

    assert listar(cliente) == [processo]


# US-06 e RN-06: o ciclo completo, só pela API.
def test_ciclo_encerrar_tentar_criar_prazo_reabrir_e_criar(cliente):
    processo = criar(cliente)
    rota = f"/processos/{processo['id']}"
    dados = {"descricao": "Recurso", "data_limite": "2026-01-18"}

    assert cliente.post(f"{rota}/encerrar").status_code == 200
    conferir_erro(cliente.post(f"{rota}/prazos", json=dados), 409)
    assert listar_prazos(cliente) == []

    assert cliente.post(f"{rota}/reabrir").status_code == 200
    resposta = cliente.post(f"{rota}/prazos", json=dados)
    assert resposta.status_code == 201
    assert listar_prazos(cliente) == [resposta.json()]
    assert listar(cliente) == [processo]


# --- Identificador nas rotas de excluir, encerrar e reabrir ---


@pytest.mark.parametrize(
    "metodo, rota",
    [
        pytest.param("DELETE", "/processos/{}", id="excluir"),
        pytest.param("POST", "/processos/{}/encerrar", id="encerrar"),
        pytest.param("POST", "/processos/{}/reabrir", id="reabrir"),
    ],
)
@pytest.mark.parametrize(
    "processo_id, codigo",
    [
        pytest.param(999, 404, id="que_nao_existe"),
        pytest.param(0, 422, id="menor_que_1"),  # escolha 6
    ],
)
def test_id_invalido_devolve_erro_e_nada_muda(cliente, metodo, rota, processo_id, codigo):
    processo = criar(cliente)

    conferir_erro(cliente.request(metodo, rota.format(processo_id)), codigo)

    assert listar(cliente) == [processo]


# --- Encerrar no mesmo instante em que alguém mexe em um prazo ---

LIMITE = 10  # segundos. Só é atingido se algo der errado, para o teste não travar.

# Cada caso: a função que grava o prazo, o pedido, se já existe um prazo cumprido
# antes, o que muda nesse prazo e o código de encerrar quando o prazo chega primeiro.
# Editar não desmarca o prazo. Por isso, depois de editar ainda dá para encerrar.
MUDANCAS_DE_PRAZO = pytest.mark.parametrize(
    "gravacao, metodo, rota, dados, tem_prazo, mudanca, codigo_de_encerrar",
    [
        pytest.param(
            "criar_prazo", "POST", "/processos/1/prazos",
            {"descricao": "Recurso", "data_limite": "2026-01-18"},
            False, None, 409, id="criar",
        ),
        pytest.param(
            "editar_prazo", "PUT", "/prazos/1",
            {"descricao": "Recurso", "data_limite": "2026-01-18"},
            True, {"descricao": "Recurso"}, 200, id="editar",
        ),
        pytest.param(
            "marcar_prazo", "POST", "/prazos/1/cumprido", {"cumprido": False},
            True, {"cumprido": False, "situacao": "pendente"}, 409, id="desmarcar",
        ),
    ],
)


def pedir_ao_mesmo_tempo(monkeypatch, gravacao, primeiro, segundo):
    """Faz o segundo pedido quando o primeiro já verificou tudo, mas ainda não gravou.

    gravacao é o nome da função de crud.py com que o primeiro pedido grava. Ela só
    continua quando o segundo pedido termina ou fica esperando a vez no banco. Assim,
    o conflito acontece sempre, sem depender de sorte.

    Devolve as duas respostas e se o segundo terminou antes de o primeiro gravar.
    """
    gravar = getattr(crud, gravacao)
    conectar = sqlite3.connect
    pode_continuar = Event()
    andamento = {}

    def avisar_espera(comando):
        # O SQLite chama esta função antes de cada comando do segundo pedido. Se o
        # primeiro não reservou o banco, não há espera: o segundo vai até o fim.
        if andamento["reservado"] and comando.startswith("BEGIN IMMEDIATE"):
            pode_continuar.set()

    def conectar_com_aviso(*args, **opcoes):
        conexao = conectar(*args, **opcoes)
        conexao.set_trace_callback(avisar_espera)
        return conexao

    def gravar_depois_do_segundo(conexao, *args):
        andamento["reservado"] = conexao.in_transaction
        # A conexão do primeiro já está aberta. Só a do segundo terá o aviso.
        monkeypatch.setattr(sqlite3, "connect", conectar_com_aviso)
        futuro = andamento["segundo"] = executor.submit(segundo)
        futuro.add_done_callback(lambda _: pode_continuar.set())
        pode_continuar.wait(LIMITE / 5)
        andamento["terminou_antes"] = futuro.done()
        return gravar(conexao, *args)

    monkeypatch.setattr(crud, gravacao, gravar_depois_do_segundo)
    with ThreadPoolExecutor() as executor:
        resposta = primeiro()
        resposta_do_segundo = andamento["segundo"].result(timeout=LIMITE)
    return resposta, resposta_do_segundo, andamento["terminou_antes"]


# RN-06, RN-07 e "Decisões e riscos" da arquitetura.
@MUDANCAS_DE_PRAZO
def test_encerrar_chega_primeiro_e_o_prazo_e_recusado(
    cliente, monkeypatch, gravacao, metodo, rota, dados, tem_prazo, mudanca,
    codigo_de_encerrar,
):
    processo = criar(cliente)
    if tem_prazo:
        criar_prazo(cliente, processo["id"], cumprido=True)
    prazos = listar_prazos(cliente)

    encerramento, prazo, prazo_terminou_antes = pedir_ao_mesmo_tempo(
        monkeypatch,
        "mudar_status",
        primeiro=lambda: cliente.post("/processos/1/encerrar"),
        segundo=lambda: cliente.request(metodo, rota, json=dados),
    )

    assert encerramento.status_code == 200
    conferir_erro(prazo, 409)
    assert listar(cliente) == [processo | {"status": "encerrado"}]
    assert listar_prazos(cliente) == prazos
    assert not prazo_terminou_antes


@MUDANCAS_DE_PRAZO
def test_prazo_chega_primeiro_e_encerrar_ja_ve_a_mudanca(
    cliente, monkeypatch, gravacao, metodo, rota, dados, tem_prazo, mudanca,
    codigo_de_encerrar,
):
    processo = criar(cliente)
    if tem_prazo:
        antigo = criar_prazo(cliente, processo["id"], cumprido=True)

    prazo, encerramento, encerrar_terminou_antes = pedir_ao_mesmo_tempo(
        monkeypatch,
        gravacao,
        primeiro=lambda: cliente.request(metodo, rota, json=dados),
        segundo=lambda: cliente.post("/processos/1/encerrar"),
    )

    assert prazo.is_success, prazo.text
    if tem_prazo:
        assert prazo.json() == antigo | mudanca
    assert listar_prazos(cliente) == [prazo.json()]
    assert encerramento.status_code == codigo_de_encerrar
    status = "encerrado" if codigo_de_encerrar == 200 else "ativo"
    assert listar(cliente) == [processo | {"status": status}]
    # No caso de editar, só esta conferência percebe a falta da trava.
    assert not encerrar_terminou_antes
