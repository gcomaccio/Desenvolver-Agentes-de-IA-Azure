"""Testes das rotas de prazos: listar, criar, editar, excluir e marcar.

Os resultados esperados vêm de docs/requisitos.md (US-02, US-03, filtro e ordem da
US-04, US-08, RN-02 a RN-06, RN-10 e RN-12) e de docs/arquitetura.md ("API" e
"Escolhas da implementação"). As listas trazem primeiro os prazos não cumpridos e
depois os cumpridos. Em cada grupo, vão da data limite mais antiga para a mais nova
(RN-10).

Em todos os testes, hoje é 10/01/2026, como no exemplo da RN-05.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from backend.app import database, main

PROCESSO = {
    "numero": "123",
    "tipo": "cível",
    "data_abertura": "2026-01-02",
    "procurador_responsavel": "Ana Souza",
}
PRAZO = {"descricao": "Contestação", "data_limite": "2026-01-18"}

AUSENTE = object()  # indica que o campo não deve ser enviado


def fixar_hoje(monkeypatch, dia):
    monkeypatch.setattr(main, "data_de_hoje", lambda: dia)


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    """API ligada a um banco temporário, novo em cada teste, com o dia fixo."""
    monkeypatch.setattr(database, "CAMINHO_BANCO", tmp_path / "teste.db")
    fixar_hoje(monkeypatch, date(2026, 1, 10))
    with TestClient(main.app) as cliente:
        yield cliente


def criar_processo(cliente, numero="123", procurador="Ana Souza"):
    """Prepara o teste: cria um processo ativo e devolve o id."""
    dados = PROCESSO | {"numero": numero, "procurador_responsavel": procurador}
    resposta = cliente.post("/processos", json=dados)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def criar_prazo(cliente, processo_id, **mudancas):
    """Prepara o teste: cria um prazo válido e o devolve."""
    resposta = cliente.post(f"/processos/{processo_id}/prazos", json=PRAZO | mudancas)
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def marcar(cliente, prazo_id, cumprido=True):
    return cliente.post(f"/prazos/{prazo_id}/cumprido", json={"cumprido": cumprido})


def encerrar(processo_id):
    """Encerra direto no banco, pois a rota recusa processo com prazo em aberto (RN-07)."""
    with database.abrir_conexao() as conexao:
        conexao.execute(
            "UPDATE processos SET status = 'encerrado' WHERE id = ?", (processo_id,)
        )


def listar(cliente, rota="/prazos", **filtro):
    resposta = cliente.get(rota, params=filtro)
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def descricoes(prazos):
    return [prazo["descricao"] for prazo in prazos]


def conferir_erro(resposta, codigo):
    """Arquitetura: todo erro traz uma mensagem que a tela possa mostrar."""
    assert resposta.status_code == codigo, resposta.text
    mensagem = resposta.json()["detail"]
    assert isinstance(mensagem, str) and mensagem.strip()


def conferir_campos_invalidos(resposta, *campos):
    """Arquitetura: o 422 indica todos os campos com erro, e só eles."""
    conferir_erro(resposta, 422)
    mensagens = resposta.json()["campos"]
    assert set(mensagens) == set(campos)
    assert all(mensagem.strip() for mensagem in mensagens.values())


# --- Listar ---


def test_listas_sem_prazos_devolvem_200_e_lista_vazia(cliente):
    processo_id = criar_processo(cliente)

    assert listar(cliente) == []
    assert listar(cliente, f"/processos/{processo_id}/prazos") == []


# RN-10 e escolha "Listas": aqui, todos os prazos são não cumpridos. Por isso, a ordem
# é pela data limite e, no empate, por id. Os cumpridos estão nos testes seguintes.
# Os prazos são criados fora de ordem e alternando os processos.
def test_listas_saem_por_data_limite_e_a_do_processo_so_traz_os_dele(cliente):
    a = criar_processo(cliente, "111")
    b = criar_processo(cliente, "222")
    criar_prazo(cliente, b, descricao="b-fevereiro", data_limite="2026-02-01")
    criar_prazo(cliente, b, descricao="b-empate", data_limite="2026-01-20")
    criar_prazo(cliente, a, descricao="a-empate", data_limite="2026-01-20")
    criar_prazo(cliente, b, descricao="b-empate-2", data_limite="2026-01-20")
    criar_prazo(cliente, b, descricao="b-ano-anterior", data_limite="2025-12-31")

    todos = listar(cliente)
    do_processo_b = listar(cliente, f"/processos/{b}/prazos")

    assert descricoes(todos) == [
        "b-ano-anterior", "b-empate", "a-empate", "b-empate-2", "b-fevereiro",
    ]
    # Também confere que as duas listas devolvem os mesmos dados de cada prazo.
    assert do_processo_b == [prazo for prazo in todos if prazo["processo_id"] == b]


# RN-10: as duas listas seguem a mesma ordem.
AS_DUAS_LISTAS = pytest.mark.parametrize("rota", ["/prazos", "/processos/1/prazos"])


def criar_varios(cliente, prazos):
    """Prepara o teste: cria o processo 1 com os prazos (descrição, data, cumprido)."""
    processo_id = criar_processo(cliente)
    assert processo_id == 1
    ids = {}
    for descricao, data_limite, cumprido in prazos:
        prazo = criar_prazo(
            cliente, processo_id, descricao=descricao, data_limite=data_limite
        )
        ids[descricao] = prazo["id"]
        if cumprido:
            assert marcar(cliente, prazo["id"]).status_code == 200
    return ids


# RN-10 e escolha "Listas" (empate por id). Os prazos são criados fora de ordem.
@AS_DUAS_LISTAS
def test_nao_cumpridos_vem_antes_dos_cumpridos_e_cada_grupo_segue_a_data(cliente, rota):
    # Sem o id na ordenação, o SQLite pode acertar o empate por sorte. Com este índice,
    # só no banco do teste, os empates sairiam ao contrário, e o teste falharia.
    with database.abrir_conexao() as conexao:
        conexao.execute(
            "CREATE INDEX empate_ao_contrario ON prazos (cumprido, data_limite, id DESC)"
        )
    criar_varios(
        cliente,
        [
            ("cumprido-novo", "2026-01-30", True),
            ("pendente", "2026-01-18", False),
            ("cumprido-empate-1", "2026-01-09", True),
            ("vencido-empate-1", "2026-01-09", False),
            ("perto", "2026-01-17", False),
            ("cumprido-empate-2", "2026-01-09", True),
            ("vencido-empate-2", "2026-01-09", False),
            ("cumprido-mais-antigo-de-todos", "2025-12-31", True),
        ],
    )

    prazos = listar(cliente, rota)

    assert [(prazo["descricao"], prazo["situacao"]) for prazo in prazos] == [
        ("vencido-empate-1", "vencido"),
        ("vencido-empate-2", "vencido"),
        ("perto", "perto_de_vencer"),
        ("pendente", "pendente"),
        ("cumprido-mais-antigo-de-todos", "cumprido"),
        ("cumprido-empate-1", "cumprido"),
        ("cumprido-empate-2", "cumprido"),
        ("cumprido-novo", "cumprido"),
    ]


# RN-10 e US-03: o prazo entra no lugar da data dele, no meio do outro grupo.
@AS_DUAS_LISTAS
def test_prazo_muda_de_grupo_ao_marcar_e_volta_ao_desmarcar(cliente, rota):
    ids = criar_varios(
        cliente,
        [
            ("prazo", "2026-01-12", False),
            ("aberto-antes", "2026-01-11", False),
            ("aberto-depois", "2026-01-13", False),
            ("cumprido-antes", "2026-01-11", True),
            ("cumprido-depois", "2026-01-13", True),
        ],
    )
    desmarcado = [
        "aberto-antes", "prazo", "aberto-depois", "cumprido-antes", "cumprido-depois",
    ]
    marcado = [
        "aberto-antes", "aberto-depois", "cumprido-antes", "prazo", "cumprido-depois",
    ]
    assert descricoes(listar(cliente, rota)) == desmarcado

    assert marcar(cliente, ids["prazo"]).status_code == 200
    assert descricoes(listar(cliente, rota)) == marcado

    assert marcar(cliente, ids["prazo"], False).status_code == 200
    assert descricoes(listar(cliente, rota)) == desmarcado


# Escolha "Listas".
def test_listas_mostram_prazos_de_processo_encerrado(cliente):
    processo_id = criar_processo(cliente)
    prazo = criar_prazo(cliente, processo_id)
    encerrar(processo_id)

    assert listar(cliente) == [prazo]
    assert listar(cliente, f"/processos/{processo_id}/prazos") == [prazo]


# RN-04 e arquitetura: a situação é calculada a cada consulta, nunca guardada.
def test_situacao_na_lista_muda_com_o_dia_sem_salvar_nada(cliente, monkeypatch):
    criar_prazo(cliente, criar_processo(cliente), data_limite="2026-01-18")
    assert listar(cliente)[0]["situacao"] == "pendente"

    fixar_hoje(monkeypatch, date(2026, 1, 19))

    assert listar(cliente)[0]["situacao"] == "vencido"


# --- Filtrar por situação (US-04) ---


@pytest.fixture
def prazos_de_cada_situacao(cliente):
    """Dois processos com prazos de situações variadas. Devolve o id do primeiro."""
    a = criar_processo(cliente, "111")
    b = criar_processo(cliente, "222")
    criar_prazo(cliente, a, descricao="a-pendente", data_limite="2026-01-18")
    criar_prazo(cliente, a, descricao="a-vencido", data_limite="2026-01-09")
    criar_prazo(cliente, b, descricao="b-vencido", data_limite="2026-01-08")
    criar_prazo(cliente, b, descricao="b-perto", data_limite="2026-01-17")
    # Se não estivesse cumprido, este prazo estaria vencido.
    cumprido = criar_prazo(cliente, b, descricao="b-cumprido", data_limite="2026-01-07")
    assert marcar(cliente, cumprido["id"]).status_code == 200
    return a


@pytest.mark.parametrize(
    "situacao, esperados",
    [
        ("pendente", ["a-pendente"]),
        ("perto_de_vencer", ["b-perto"]),
        ("vencido", ["b-vencido", "a-vencido"]),
        ("cumprido", ["b-cumprido"]),
        # RN-10: o cumprido tem a data mais antiga, mas vem por último.
        pytest.param(
            "",
            ["b-vencido", "a-vencido", "b-perto", "a-pendente", "b-cumprido"],
            id="vazio_mostra_todos",
        ),
    ],
)
def test_filtro_mostra_so_os_prazos_da_situacao(
    cliente, prazos_de_cada_situacao, situacao, esperados
):
    assert descricoes(listar(cliente, situacao=situacao)) == esperados


# O processo pedido não tem prazo cumprido, mas o outro tem.
@pytest.mark.parametrize(
    "situacao, esperados",
    [
        ("vencido", ["a-vencido"]),
        pytest.param("cumprido", [], id="sem_resultado"),
    ],
)
def test_filtro_na_lista_do_processo_nao_traz_prazos_de_outro(
    cliente, prazos_de_cada_situacao, situacao, esperados
):
    rota = f"/processos/{prazos_de_cada_situacao}/prazos"

    assert descricoes(listar(cliente, rota, situacao=situacao)) == esperados


# Escolha "Filtro por situação". Cada lista tem o seu próprio filtro.
@pytest.mark.parametrize("rota", ["/prazos", "/processos/1/prazos"])
@pytest.mark.parametrize("situacao", ["atrasado", "Vencido"])
def test_filtro_com_valor_desconhecido_devolve_422(cliente, rota, situacao):
    assert criar_processo(cliente) == 1

    resposta = cliente.get(rota, params={"situacao": situacao})

    conferir_campos_invalidos(resposta, "situacao")


# --- Filtrar por procurador (US-08, RN-12) ---


# As outras variações do trecho (RN-11) são testadas na Lista, em test_processos.py.
@pytest.mark.parametrize(
    "trecho, esperados",
    [
        pytest.param("érica", ["da Érica"], id="minusculas_encontram_maiuscula"),
        pytest.param("erica", [], id="sem_acento_nao_encontra"),
        # O nome inteiro prova que os espaços saem das duas pontas.
        pytest.param("  Érica Lima  ", ["da Érica"], id="ignora_espacos_das_pontas"),
    ],
)
def test_filtro_mostra_so_os_prazos_do_procurador(cliente, trecho, esperados):
    criar_prazo(cliente, criar_processo(cliente, "1", "João Reis"), descricao="do João")
    criar_prazo(cliente, criar_processo(cliente, "2", "Érica Lima"), descricao="da Érica")

    assert descricoes(listar(cliente, procurador_parcial=trecho)) == esperados


def test_filtros_juntos_mostram_so_o_prazo_que_atende_aos_dois(cliente):
    joao = criar_processo(cliente, "1", "João Reis")
    erica = criar_processo(cliente, "2", "Érica Lima")
    vencido, pendente = "2026-01-09", "2026-01-18"
    criar_prazo(cliente, joao, descricao="só a situação", data_limite=vencido)
    criar_prazo(cliente, erica, descricao="só o procurador", data_limite=pendente)
    criar_prazo(cliente, erica, descricao="os dois", data_limite=vencido)
    criar_prazo(cliente, joao, descricao="nenhum", data_limite=pendente)

    prazos = listar(cliente, situacao="vencido", procurador_parcial="érica")

    assert descricoes(prazos) == ["os dois"]


# Os prazos são criados na ordem contrária à dos processos, para os ids não coincidirem.
def test_cada_prazo_traz_o_procurador_do_seu_processo(cliente):
    joao = criar_processo(cliente, "1", "João Reis")
    erica = criar_processo(cliente, "2", "Érica Lima")
    da_erica = criar_prazo(cliente, erica)
    do_joao = criar_prazo(cliente, joao)

    assert da_erica["procurador_responsavel"] == "Érica Lima"
    assert do_joao["procurador_responsavel"] == "João Reis"
    assert listar(cliente) == [da_erica, do_joao]
    assert listar(cliente, f"/processos/{joao}/prazos") == [do_joao]


# --- Criar ---


# US-02, os oito campos da arquitetura e os limites da RN-05.
# O caso de 09/01 também cobre a RN-03: a API aceita data passada.
@pytest.mark.parametrize(
    "data_limite, situacao",
    [
        ("2026-01-09", "vencido"),
        ("2026-01-10", "perto_de_vencer"),
        ("2026-01-17", "perto_de_vencer"),
        ("2026-01-18", "pendente"),
    ],
)
def test_criar_salva_o_prazo_nao_cumprido_com_a_situacao(cliente, data_limite, situacao):
    criar_processo(cliente, "111")
    processo_id = criar_processo(cliente, "222")

    resposta = cliente.post(
        f"/processos/{processo_id}/prazos",
        json={"descricao": "Contestação", "data_limite": data_limite},
    )

    assert resposta.status_code == 201
    prazo = resposta.json()
    assert prazo == {
        "id": prazo["id"],
        "processo_id": processo_id,
        "numero_processo": "222",
        "procurador_responsavel": "Ana Souza",
        "descricao": "Contestação",
        "data_limite": data_limite,
        "cumprido": False,
        "situacao": situacao,
    }
    assert listar(cliente) == [prazo]


# RN-04 e escolha dos campos extras: situação e cumprido não são recebidos ao criar.
def test_criar_ignora_campos_extras(cliente):
    prazo = criar_prazo(
        cliente, criar_processo(cliente), cumprido=True, situacao="vencido"
    )

    assert (prazo["cumprido"], prazo["situacao"]) == (False, "pendente")


# Escolha "Descrição".
@pytest.mark.parametrize(
    "enviada, salva",
    [
        pytest.param("  Juntar  provas ", "Juntar  provas", id="espacos_das_pontas"),
        pytest.param("a" * 10_000, "a" * 10_000, id="texto_muito_longo"),
    ],
)
def test_criar_guarda_a_descricao_inteira_sem_espacos_nas_pontas(cliente, enviada, salva):
    criar_prazo(cliente, criar_processo(cliente), descricao=enviada)

    assert descricoes(listar(cliente)) == [salva]


# RN-02, US-02 e arquitetura (data inválida).
@pytest.mark.parametrize(
    "campo, valor",
    [
        pytest.param("descricao", AUSENTE, id="descricao_ausente"),
        pytest.param("descricao", None, id="descricao_nula"),
        pytest.param("descricao", "", id="descricao_vazia"),
        pytest.param("descricao", "   ", id="descricao_so_com_espacos"),
        pytest.param("data_limite", AUSENTE, id="data_ausente"),
        pytest.param("data_limite", "", id="data_vazia"),
        pytest.param("data_limite", "2026-02-30", id="dia_que_nao_existe"),
        pytest.param("data_limite", "10/01/2026", id="data_no_formato_brasileiro"),
    ],
)
def test_criar_com_campo_invalido_indica_o_campo_e_nao_salva(cliente, campo, valor):
    processo_id = criar_processo(cliente)
    dados = PRAZO | {campo: valor}
    if valor is AUSENTE:
        del dados[campo]

    resposta = cliente.post(f"/processos/{processo_id}/prazos", json=dados)

    conferir_campos_invalidos(resposta, campo)
    assert listar(cliente) == []


# --- Editar ---


# US-02 e RN-03 (data passada). Os campos extras são ignorados.
def test_editar_muda_descricao_data_e_situacao_so_do_prazo_pedido(cliente):
    outro_processo = criar_processo(cliente, "111")
    processo_id = criar_processo(cliente, "222")
    antigo = criar_prazo(cliente, processo_id)
    outro = criar_prazo(cliente, processo_id)
    novos = {"descricao": "Recurso", "data_limite": "2026-01-09"}
    extras = {"processo_id": outro_processo, "cumprido": True, "situacao": "pendente"}

    resposta = cliente.put(f"/prazos/{antigo['id']}", json=novos | extras)

    assert resposta.status_code == 200
    editado = antigo | novos | {"situacao": "vencido"}
    assert resposta.json() == editado
    assert listar(cliente) == [editado, outro]


# Escolha "Cumprido".
def test_editar_prazo_cumprido_salva_e_continua_cumprido(cliente):
    prazo = criar_prazo(cliente, criar_processo(cliente))
    marcar(cliente, prazo["id"])
    novos = {"descricao": "Recurso", "data_limite": "2026-01-09"}

    resposta = cliente.put(f"/prazos/{prazo['id']}", json=novos)

    assert resposta.status_code == 200
    esperado = prazo | novos | {"cumprido": True, "situacao": "cumprido"}
    assert listar(cliente) == [esperado]


# RN-02: com vários campos vazios, todos são indicados.
def test_editar_com_todos_os_campos_vazios_indica_todos_e_nao_salva(cliente):
    prazo = criar_prazo(cliente, criar_processo(cliente))

    resposta = cliente.put(
        f"/prazos/{prazo['id']}", json={"descricao": "", "data_limite": ""}
    )

    conferir_campos_invalidos(resposta, "descricao", "data_limite")
    assert listar(cliente) == [prazo]


# --- Excluir ---


# US-02.
def test_excluir_remove_so_o_prazo_pedido(cliente):
    processo_id = criar_processo(cliente)
    primeiro = criar_prazo(cliente, processo_id)
    excluido = criar_prazo(cliente, processo_id)
    ultimo = criar_prazo(cliente, processo_id)

    resposta = cliente.delete(f"/prazos/{excluido['id']}")

    assert resposta.status_code == 204
    assert resposta.content == b""
    assert listar(cliente) == [primeiro, ultimo]


# --- Marcar e desmarcar (US-03) ---


def test_marcar_e_desmarcar_muda_a_situacao_so_do_prazo_pedido(cliente):
    processo_id = criar_processo(cliente)
    outro = criar_prazo(cliente, processo_id, data_limite="2026-01-08")
    prazo = criar_prazo(cliente, processo_id, data_limite="2026-01-09")
    marcado = prazo | {"cumprido": True, "situacao": "cumprido"}

    resposta = marcar(cliente, prazo["id"])
    assert (resposta.status_code, resposta.json()) == (200, marcado)
    assert listar(cliente) == [outro, marcado]

    # Ao desmarcar, volta a valer a RN-05: 09/01 está vencido.
    resposta = marcar(cliente, prazo["id"], False)
    assert (resposta.status_code, resposta.json()) == (200, prazo)
    assert listar(cliente) == [outro, prazo]


# Escolha "Cumprido": repetir não inverte a marcação nem dá erro.
@pytest.mark.parametrize("cumprido", [True, False])
def test_repetir_a_marcacao_atual_devolve_200_sem_mudanca(cliente, cumprido):
    prazo = criar_prazo(cliente, criar_processo(cliente))
    marcar(cliente, prazo["id"], cumprido)
    antes = listar(cliente)

    resposta = marcar(cliente, prazo["id"], cumprido)

    assert resposta.status_code == 200
    assert listar(cliente) == antes
    assert antes[0]["cumprido"] is cumprido


# RN-02 e escolha "Cumprido": só true ou false.
@pytest.mark.parametrize(
    "dados",
    [
        pytest.param({}, id="ausente"),
        pytest.param({"cumprido": None}, id="nulo"),
        pytest.param({"cumprido": 1}, id="numero_1"),
        pytest.param({"cumprido": "true"}, id="texto_true"),
    ],
)
def test_marcar_com_valor_que_nao_e_true_nem_false_devolve_422(cliente, dados):
    prazo = criar_prazo(cliente, criar_processo(cliente))

    resposta = cliente.post(f"/prazos/{prazo['id']}/cumprido", json=dados)

    conferir_campos_invalidos(resposta, "cumprido")
    assert listar(cliente) == [prazo]


# --- Processo encerrado (RN-06) ---


@pytest.fixture
def prazo_encerrado(cliente):
    """Prazo de um processo encerrado. O processo ativo tem o mesmo id do prazo.

    Assim, o teste falha se a API confundir o id do prazo com o do processo.
    """
    ativo = criar_processo(cliente, "111")
    encerrado = criar_processo(cliente, "222")
    prazo = criar_prazo(cliente, encerrado)
    assert prazo["id"] == ativo
    encerrar(encerrado)
    return prazo


@pytest.mark.parametrize(
    "metodo, rota, dados",
    [
        pytest.param("POST", "/processos/{processo_id}/prazos", PRAZO, id="criar"),
        pytest.param(
            "PUT", "/prazos/{id}", PRAZO | {"descricao": "Recurso"}, id="editar"
        ),
        pytest.param("DELETE", "/prazos/{id}", None, id="excluir"),
    ],
)
def test_processo_encerrado_devolve_409_e_nada_muda(
    cliente, prazo_encerrado, metodo, rota, dados
):
    resposta = cliente.request(metodo, rota.format(**prazo_encerrado), json=dados)

    conferir_erro(resposta, 409)
    assert listar(cliente) == [prazo_encerrado]


# Escolha "Processo encerrado": marcar pode. Desmarcar dá 409 mesmo sem estar marcado.
def test_processo_encerrado_permite_marcar_mas_nunca_desmarcar(cliente, prazo_encerrado):
    conferir_erro(marcar(cliente, prazo_encerrado["id"], False), 409)
    assert listar(cliente) == [prazo_encerrado]

    assert marcar(cliente, prazo_encerrado["id"]).status_code == 200
    marcado = prazo_encerrado | {"cumprido": True, "situacao": "cumprido"}
    assert listar(cliente) == [marcado]

    conferir_erro(marcar(cliente, prazo_encerrado["id"], False), 409)
    assert listar(cliente) == [marcado]


# --- Identificador e ordem dos erros ---

# Os dados são válidos. Por isso, o erro só pode vir do id.
ROTAS_COM_ID = pytest.mark.parametrize(
    "metodo, rota, dados",
    [
        pytest.param("GET", "/processos/{}/prazos", None, id="listar_do_processo"),
        pytest.param("POST", "/processos/{}/prazos", PRAZO, id="criar"),
        pytest.param("PUT", "/prazos/{}", PRAZO, id="editar"),
        pytest.param("DELETE", "/prazos/{}", None, id="excluir"),
        pytest.param("POST", "/prazos/{}/cumprido", {"cumprido": True}, id="marcar"),
    ],
)


@ROTAS_COM_ID
def test_id_que_nao_existe_devolve_404_e_nada_muda(cliente, metodo, rota, dados):
    prazo = criar_prazo(cliente, criar_processo(cliente))

    resposta = cliente.request(metodo, rota.format(999), json=dados)

    conferir_erro(resposta, 404)
    assert listar(cliente) == [prazo]


@ROTAS_COM_ID
def test_id_menor_que_1_devolve_422(cliente, metodo, rota, dados):
    conferir_erro(cliente.request(metodo, rota.format(0), json=dados), 422)


# Arquitetura: se houver mais de um erro, o 422 vem antes do 404 e do 409.
def test_dados_invalidos_devolvem_422_antes_de_404_e_de_409(cliente, prazo_encerrado):
    invalidos = PRAZO | {"descricao": ""}

    inexistente = cliente.put("/prazos/999", json=invalidos)
    encerrado = cliente.put(f"/prazos/{prazo_encerrado['id']}", json=invalidos)

    conferir_campos_invalidos(inexistente, "descricao")
    conferir_campos_invalidos(encerrado, "descricao")
