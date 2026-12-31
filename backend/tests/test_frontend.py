"""Testes da entrega da tela pelo FastAPI, junto com a API.

Os resultados esperados vêm de docs/arquitetura.md ("Tecnologias", "API", "Telas" e
"Escolhas da implementação") e de docs/requisitos.md. Os documentos não falam de
endereço desconhecido, método não permitido, barra no final nem pedidos que tentam
sair da pasta. Nesses casos, o esperado vem do pedido do usuário: a tela não pode
atrapalhar a API nem /docs.

As regras de cada rota são testadas em test_processos.py e test_prazos.py. Aqui, a
pergunta é outra: com a tela em "/", quem responde ainda é a API?

Em todos os testes, hoje é 10/01/2026, como no exemplo da RN-05.
"""

import http.client
import json
import re
import socket
import subprocess
import sys
import threading
import time
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import pytest
import uvicorn
from fastapi.testclient import TestClient

from backend.app import database, main

RAIZ = Path(__file__).resolve().parents[2]
PASTA_FRONTEND = RAIZ / "frontend"

PROCESSO = {
    "numero": "100",
    "tipo": "cível",
    "data_abertura": "2026-01-02",
    "procurador_responsavel": "Ana Fictícia",
}
PRAZO = {"descricao": "Contestação", "data_limite": "2026-01-18"}

# Preparados por "cliente_com_dados". O banco é novo, então os ids começam em 1.
ABERTO = 1  # processo ativo, com o prazo 1, não cumprido
ENCERRADO = 2  # processo encerrado, com o prazo 2, cumprido
SEM_PRAZOS = 3  # processo ativo, sem prazos
INEXISTENTE = 999

CAMPOS_DO_PROCESSO = {
    "id",
    "numero",
    "tipo",
    "data_abertura",
    "procurador_responsavel",
    "status",
}
CAMPOS_DO_PRAZO = {
    "id",
    "processo_id",
    "numero_processo",
    "procurador_responsavel",
    "descricao",
    "data_limite",
    "cumprido",
    "situacao",
}


@pytest.fixture
def banco(tmp_path, monkeypatch):
    """Banco temporário, novo em cada teste, com o dia fixo."""
    monkeypatch.setattr(database, "CAMINHO_BANCO", tmp_path / "teste.db")
    monkeypatch.setattr(main, "data_de_hoje", lambda: date(2026, 1, 10))


@pytest.fixture
def cliente(banco):
    with TestClient(main.app) as cliente:
        yield cliente


@pytest.fixture
def cliente_com_dados(cliente):
    def enviar(rota, dados=None):
        resposta = cliente.post(rota, json=dados)
        assert resposta.status_code in (200, 201), resposta.text

    for numero in ("100", "200", "300"):
        enviar("/processos", PROCESSO | {"numero": numero})
    enviar(f"/processos/{ABERTO}/prazos", PRAZO)
    enviar(f"/processos/{ENCERRADO}/prazos", PRAZO)
    enviar("/prazos/2/cumprido", {"cumprido": True})
    enviar(f"/processos/{ENCERRADO}/encerrar")
    return cliente


# --- Página inicial ---


class LeitorDeHtml(HTMLParser):
    """Guarda as tags da página e os textos das tags de COM_TEXTO."""

    TITULOS = ("title", "h1", "h2", "h3", "h4", "h5", "h6")
    COM_TEXTO = (*TITULOS, "a", "button", "label", "option", "th")

    def __init__(self, html):
        super().__init__()
        self.html = html
        self.tags = []
        self.textos = []  # pares de tag e texto
        self._aberta = None
        self.feed(html)

    def handle_starttag(self, tag, atributos):
        self.tags.append((tag, dict(atributos)))
        if tag in self.COM_TEXTO:
            self._aberta = tag
            self.textos.append((tag, ""))

    def handle_endtag(self, tag):
        if tag == self._aberta:
            self._aberta = None

    def handle_data(self, dados):
        if self._aberta:
            tag, texto = self.textos[-1]
            self.textos[-1] = (tag, texto + dados)

    def atributos_e_textos(self, tag_procurada):
        """Pares de atributos e texto. Só vale para as tags de COM_TEXTO."""
        atributos = [a for tag, a in self.tags if tag == tag_procurada]
        textos = [texto.strip() for tag, texto in self.textos if tag == tag_procurada]
        return list(zip(atributos, textos, strict=True))

    def campos(self):
        return [a for tag, a in self.tags if tag in ("input", "select", "textarea")]

    def partes(self, tag):
        """Uma leitura separada para cada trecho da página com esta tag."""
        trechos = re.findall(rf"<{tag}\b.*?</{tag}>", self.html, re.DOTALL)
        return [LeitorDeHtml(trecho) for trecho in trechos]

    def telas(self):
        """O título e a leitura de cada tela. Cada uma é uma section com um h2."""
        return {
            texto: secao
            for secao in self.partes("section")
            for _, texto in secao.atributos_e_textos("h2")
        }

    def links(self):
        return [(a.get("href"), texto) for a, texto in self.atributos_e_textos("a")]

    def estilos(self):
        return [
            atributos["href"]
            for tag, atributos in self.tags
            if tag == "link" and atributos.get("rel") == "stylesheet"
        ]

    def scripts(self):
        return [
            atributos["src"]
            for tag, atributos in self.tags
            if tag == "script" and "src" in atributos
        ]

    def enderecos(self):
        return [
            atributos[nome]
            for _, atributos in self.tags
            for nome in ("href", "src", "action")
            if atributos.get(nome)
        ]


def abrir_pagina(cliente):
    resposta = cliente.get("/")
    assert resposta.status_code == 200, resposta.text
    return LeitorDeHtml(resposta.text)


def test_pagina_inicial_abre_o_index_da_pasta_frontend(cliente):
    resposta = cliente.get("/")

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert resposta.content == (PASTA_FRONTEND / "index.html").read_bytes()


def test_pagina_tem_as_tres_telas_e_abre_no_painel(cliente):
    """Abrir no Painel vem do pedido do usuário. Aqui, vale a página antes do script."""
    telas = abrir_pagina(cliente).telas()
    escondidas = {titulo: "hidden" in tela.tags[0][1] for titulo, tela in telas.items()}

    assert escondidas == {
        "Painel de prazos": False,
        "Lista de processos": True,
        "Detalhe do processo": True,
    }


@pytest.mark.parametrize(
    "listar, tipos",
    [
        (LeitorDeHtml.estilos, {"text/css"}),
        # Os dois nomes são válidos para JavaScript. Qual deles vem depende do Windows.
        (LeitorDeHtml.scripts, {"text/javascript", "application/javascript"}),
    ],
    ids=["estilos", "scripts"],
)
def test_arquivos_citados_na_pagina_abrem_com_o_tipo_certo(cliente, listar, tipos):
    enderecos = listar(abrir_pagina(cliente))
    assert enderecos, "a página não cita nenhum arquivo deste tipo"

    for endereco in enderecos:
        caminho = urljoin("/", endereco)  # como o navegador resolve a partir de "/"
        resposta = cliente.get(caminho)
        assert resposta.status_code == 200, endereco
        assert resposta.headers["content-type"].split(";")[0] in tipos, endereco
        assert resposta.content == (PASTA_FRONTEND / caminho.lstrip("/")).read_bytes()


def test_navegador_confere_se_ha_versao_nova_da_pagina_e_dos_arquivos(cliente):
    """Sem o cabeçalho, o navegador pode usar o script.js antigo com a página nova."""
    enderecos = ("/", "/script.js", "/styles.css")
    respostas = {endereco: cliente.get(endereco) for endereco in enderecos}

    # Compara tudo de uma vez: se falhar, a mensagem mostra cada endereço com problema.
    assert {
        endereco: (resposta.status_code, resposta.headers.get("cache-control"))
        for endereco, resposta in respostas.items()
    } == dict.fromkeys(enderecos, (200, "no-cache"))


def test_menu_leva_ao_painel_e_a_lista_e_vale_para_todas_as_telas(cliente):
    """O menu e os endereços vêm do pedido do usuário, não dos documentos."""
    pagina = abrir_pagina(cliente)

    menus = [menu.links() for menu in pagina.partes("nav")]
    assert menus == [[("#/", "Painel"), ("#/processos", "Processos")]]
    # Dentro de uma tela, o menu sumiria junto com ela.
    assert [titulo for titulo, tela in pagina.telas().items() if tela.partes("nav")] == []


def test_script_usa_as_rotas_do_painel_e_do_detalhe(cliente):
    """Só o Painel usa GET /prazos, que lista os prazos de todos os processos. O Detalhe
    usa /prazos/{id} e /processos/{id}/prazos.
    """
    scripts = [cliente.get(urljoin("/", s)).text for s in abrir_pagina(cliente).scripts()]
    codigo = "\n".join(scripts)
    # Um endereço que começa em /prazos e não continua com o id.
    lista_geral = re.compile(r"""["'`]/prazos(?!/)""")

    assert "/processos" in codigo
    assert "/prazos/" in codigo
    assert lista_geral.search(codigo), "o script não busca os prazos de todos os processos"


def test_pagina_tem_a_tela_detalhe_com_link_para_a_lista(cliente):
    """O endereço "#/processos" da Lista vem do pedido do usuário, não dos documentos."""
    telas = abrir_pagina(cliente).telas()

    assert "Detalhe do processo" in telas
    # Só os links de dentro da tela: o menu também leva à Lista.
    enderecos = [href for href, texto in telas["Detalhe do processo"].links() if texto]
    assert "#/processos" in enderecos


def test_painel_tem_as_colunas_e_o_filtro_por_situacao(cliente):
    """US-04 e "Painel de prazos". O teste seguinte confere as opções de cada filtro."""
    telas = abrir_pagina(cliente).telas()
    assert "Painel de prazos" in telas
    painel = telas["Painel de prazos"]

    colunas = " | ".join(texto for _, texto in painel.atributos_e_textos("th")).lower()
    for coluna in ("processo", "descrição", "data limite", "situação"):
        assert coluna in colunas
    valores = [a.get("value") for a, _ in painel.atributos_e_textos("option")]
    assert "vencido" in valores, "o Painel não tem filtro por situação"


def test_filtro_tem_todas_as_situacoes_com_o_texto_da_arquitetura(cliente):
    """US-04 e a tabela de "Cálculo da situação"."""
    opcoes_por_select = [
        [(a.get("value"), texto) for a, texto in select.atributos_e_textos("option")]
        for select in abrir_pagina(cliente).partes("select")
    ]
    filtros = [o for o in opcoes_por_select if "vencido" in dict(o)]
    assert filtros, "a página não tem filtro por situação"

    for opcoes in filtros:
        # Vazio mostra todos os prazos. Os documentos não definem o texto dessa opção.
        assert dict(opcoes).get(""), "falta a opção que mostra todas as situações"
        assert sorted(opcao for opcao in opcoes if opcao[0] != "") == [
            ("cumprido", "Cumprido"),
            ("pendente", "Pendente"),
            ("perto_de_vencer", "Perto de vencer"),
            ("vencido", "Vencido"),
        ]


def test_formulario_de_prazo_pede_so_os_campos_da_api(cliente):
    """US-02 e RN-04: a situação e o cumprido não são digitados pelo usuário."""
    formularios = [
        sorted(campo["name"] for campo in formulario.campos() if "name" in campo)
        for formulario in abrir_pagina(cliente).partes("form")
    ]

    assert ["data_limite", "descricao"] in formularios


def test_todo_campo_tem_rotulo_e_os_ids_nao_se_repetem(cliente):
    """RN-02: o aviso aparece no campo certo só se cada id existir uma única vez."""
    pagina = abrir_pagina(cliente)
    ids = [atributos["id"] for _, atributos in pagina.tags if "id" in atributos]
    rotulados = {a.get("for") for a, texto in pagina.atributos_e_textos("label") if texto}
    citados = {
        id_citado
        for _, atributos in pagina.tags
        for nome in ("for", "aria-describedby", "aria-labelledby")
        for id_citado in atributos.get(nome, "").split()
    }

    assert sorted(ids) == sorted(set(ids))
    assert [campo for campo in pagina.campos() if campo.get("id") not in rotulados] == []
    assert citados - set(ids) == set()


def test_tela_nao_carrega_arquivos_de_outros_sites(cliente):
    pagina = abrir_pagina(cliente)
    outro_site = re.compile(r"\s*(https?:)?//", re.IGNORECASE)
    # No CSS e no JavaScript, o endereço vem depois de aspas ou de parêntese.
    outro_site_no_codigo = re.compile(r"""["'`(]\s*(https?:)?//\w""", re.IGNORECASE)

    assert [e for e in pagina.enderecos() if outro_site.match(e)] == []
    for endereco in pagina.estilos() + pagina.scripts():
        texto = cliente.get(urljoin("/", endereco)).text
        achado = outro_site_no_codigo.search(texto)
        assert achado is None, f"{endereco}: {achado}"


# --- Documentação da API ---


def test_docs_abre_a_documentacao_e_nao_a_tela(cliente):
    resposta = cliente.get("/docs")

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert "/openapi.json" in resposta.text  # de onde a documentação lê as rotas


def test_openapi_tem_exatamente_as_rotas_da_arquitetura(cliente):
    resposta = cliente.get("/openapi.json")
    assert resposta.status_code == 200

    rotas = {
        (metodo.upper(), re.sub(r"\{\w+\}", "{id}", caminho))
        for caminho, metodos in resposta.json()["paths"].items()
        for metodo in metodos
    }
    assert rotas == {
        ("GET", "/processos"),
        ("GET", "/processos/{id}"),
        ("POST", "/processos"),
        ("PUT", "/processos/{id}"),
        ("DELETE", "/processos/{id}"),
        ("POST", "/processos/{id}/encerrar"),
        ("POST", "/processos/{id}/reabrir"),
        ("GET", "/prazos"),
        ("GET", "/processos/{id}/prazos"),
        ("POST", "/processos/{id}/prazos"),
        ("PUT", "/prazos/{id}"),
        ("DELETE", "/prazos/{id}"),
        ("POST", "/prazos/{id}/cumprido"),
    }


# --- Rotas da API ---


def ler_json(resposta):
    assert resposta.headers["content-type"].split(";")[0] == "application/json"
    return resposta.json()


@pytest.mark.parametrize(
    "metodo, rota, dados, codigo, campos, mudanca",
    [
        ("GET", f"/processos/{ABERTO}", None, 200, CAMPOS_DO_PROCESSO, {"numero": "100"}),
        (
            "POST",
            "/processos",
            PROCESSO | {"numero": "400"},
            201,
            CAMPOS_DO_PROCESSO,
            {"numero": "400", "status": "ativo"},
        ),
        (
            "PUT",
            f"/processos/{SEM_PRAZOS}",
            PROCESSO | {"numero": "301"},
            200,
            CAMPOS_DO_PROCESSO,
            {"id": SEM_PRAZOS, "numero": "301"},
        ),
        (
            "POST",
            f"/processos/{SEM_PRAZOS}/encerrar",
            None,
            200,
            CAMPOS_DO_PROCESSO,
            {"status": "encerrado"},
        ),
        (
            "POST",
            f"/processos/{ENCERRADO}/reabrir",
            None,
            200,
            CAMPOS_DO_PROCESSO,
            {"status": "ativo"},
        ),
        (
            "POST",
            f"/processos/{ABERTO}/prazos",
            PRAZO | {"data_limite": "2026-01-09"},
            201,
            CAMPOS_DO_PRAZO,
            {"cumprido": False, "situacao": "vencido"},
        ),
        (
            "PUT",
            "/prazos/1",
            PRAZO | {"data_limite": "2026-01-17"},
            200,
            CAMPOS_DO_PRAZO,
            {"id": 1, "situacao": "perto_de_vencer"},
        ),
        (
            "POST",
            "/prazos/1/cumprido",
            {"cumprido": True},
            200,
            CAMPOS_DO_PRAZO,
            {"cumprido": True, "situacao": "cumprido"},
        ),
    ],
)
def test_sucesso_devolve_o_processo_ou_o_prazo_em_json(
    cliente_com_dados, metodo, rota, dados, codigo, campos, mudanca
):
    resposta = cliente_com_dados.request(metodo, rota, json=dados)

    assert resposta.status_code == codigo, resposta.text
    corpo = ler_json(resposta)
    assert set(corpo) == campos
    assert corpo | mudanca == corpo


@pytest.mark.parametrize(
    "rota, ids",
    [
        ("/processos", [1, 2, 3]),
        ("/processos?numero_parcial=20", [2]),
        ("/processos?numero_parcial=nada", []),
        ("/prazos", [1, 2]),
        ("/prazos?situacao=cumprido", [2]),
        ("/prazos?situacao=vencido", []),
        (f"/processos/{ABERTO}/prazos", [1]),
        (f"/processos/{ABERTO}/prazos?situacao=pendente", [1]),
    ],
)
def test_listas_respondem_em_json(cliente_com_dados, rota, ids):
    resposta = cliente_com_dados.get(rota)

    assert resposta.status_code == 200
    # A ordem das listas é testada nos outros arquivos.
    assert sorted(item["id"] for item in ler_json(resposta)) == ids


@pytest.mark.parametrize(
    "rota, lista", [(f"/processos/{SEM_PRAZOS}", "/processos"), ("/prazos/1", "/prazos")]
)
def test_excluir_da_204_sem_corpo_e_tira_da_lista(cliente_com_dados, rota, lista):
    resposta = cliente_com_dados.delete(rota)

    assert resposta.status_code == 204
    assert resposta.content == b""
    id_excluido = int(rota.split("/")[-1])
    assert id_excluido not in [i["id"] for i in cliente_com_dados.get(lista).json()]


@pytest.mark.parametrize(
    "metodo, rota, dados, palavra",
    [
        ("GET", f"/processos/{INEXISTENTE}", None, "processo"),
        ("PUT", f"/processos/{INEXISTENTE}", PROCESSO | {"numero": "9"}, "processo"),
        ("DELETE", f"/processos/{INEXISTENTE}", None, "processo"),
        ("POST", f"/processos/{INEXISTENTE}/encerrar", None, "processo"),
        ("POST", f"/processos/{INEXISTENTE}/reabrir", None, "processo"),
        ("GET", f"/processos/{INEXISTENTE}/prazos", None, "processo"),
        ("POST", f"/processos/{INEXISTENTE}/prazos", PRAZO, "processo"),
        ("PUT", f"/prazos/{INEXISTENTE}", PRAZO, "prazo"),
        ("DELETE", f"/prazos/{INEXISTENTE}", None, "prazo"),
        ("POST", f"/prazos/{INEXISTENTE}/cumprido", {"cumprido": True}, "prazo"),
    ],
)
def test_404_da_api_traz_mensagem_em_portugues(
    cliente_com_dados, metodo, rota, dados, palavra
):
    """A palavra separa o 404 da API do "Not Found" de endereço desconhecido."""
    resposta = cliente_com_dados.request(metodo, rota, json=dados)

    assert resposta.status_code == 404
    assert palavra in ler_json(resposta)["detail"].lower()


@pytest.mark.parametrize(
    "metodo, rota, dados, palavra",
    [
        ("POST", "/processos", PROCESSO, "número"),  # RN-01
        ("PUT", f"/processos/{SEM_PRAZOS}", PROCESSO, "número"),  # RN-01
        ("DELETE", f"/processos/{ABERTO}", None, "prazo"),  # RN-08
        ("POST", f"/processos/{ABERTO}/encerrar", None, "prazo"),  # RN-07
        ("POST", f"/processos/{ENCERRADO}/encerrar", None, "encerrado"),
        ("POST", f"/processos/{ABERTO}/reabrir", None, "ativo"),
        # RN-06
        ("POST", f"/processos/{ENCERRADO}/prazos", PRAZO, "encerrado"),
        ("PUT", "/prazos/2", PRAZO, "encerrado"),
        ("DELETE", "/prazos/2", None, "encerrado"),
        ("POST", "/prazos/2/cumprido", {"cumprido": False}, "encerrado"),
    ],
)
def test_409_traz_o_motivo_em_portugues(cliente_com_dados, metodo, rota, dados, palavra):
    resposta = cliente_com_dados.request(metodo, rota, json=dados)

    assert resposta.status_code == 409
    assert palavra in ler_json(resposta)["detail"].lower()


@pytest.mark.parametrize(
    "metodo, rota, dados, campo, nome",
    [
        ("GET", "/processos/0", None, "processo_id", "processo"),
        ("POST", "/processos", PROCESSO | {"numero": " "}, "numero", "número"),
        ("PUT", "/processos/1", PROCESSO | {"tipo": "penal"}, "tipo", "tipo"),
        ("GET", "/prazos?situacao=outra", None, "situacao", "situação"),
        ("GET", "/processos/1/prazos?situacao=outra", None, "situacao", "situação"),
        (
            "POST",
            "/processos/1/prazos",
            PRAZO | {"data_limite": "2026-02-30"},
            "data_limite",
            "data limite",
        ),
        ("PUT", "/prazos/1", PRAZO | {"descricao": ""}, "descricao", "descrição"),
        ("POST", "/prazos/1/cumprido", {"cumprido": "x"}, "cumprido", "cumprido"),
    ],
)
def test_422_indica_o_campo_em_portugues(
    cliente_com_dados, metodo, rota, dados, campo, nome
):
    resposta = cliente_com_dados.request(metodo, rota, json=dados)

    assert resposta.status_code == 422
    corpo = ler_json(resposta)
    assert nome in corpo["detail"].lower()
    assert set(corpo["campos"]) == {campo}
    assert nome in corpo["campos"][campo].lower()


@pytest.mark.parametrize(
    "metodo, rota",
    [
        ("DELETE", "/processos"),
        ("POST", "/processos/1"),
        ("GET", "/processos/1/encerrar"),
        ("GET", "/processos/1/reabrir"),
        ("DELETE", "/processos/1/prazos"),
        ("POST", "/prazos"),
        ("GET", "/prazos/1"),
        ("GET", "/prazos/1/cumprido"),
    ],
)
def test_metodo_nao_permitido_da_405(cliente_com_dados, metodo, rota):
    resposta = cliente_com_dados.request(metodo, rota)

    assert resposta.status_code == 405
    assert "detail" in ler_json(resposta)
    assert resposta.headers["allow"]  # diz qual método a rota aceita


@pytest.mark.parametrize(
    "rota, destino",
    [
        ("/processos/", "/processos"),
        ("/processos/?numero_parcial=20", "/processos?numero_parcial=20"),
        ("/processos/1/", "/processos/1"),
        ("/processos/1/prazos/", "/processos/1/prazos"),
        ("/prazos/", "/prazos"),
    ],
)
def test_barra_no_final_leva_a_rota_da_api(cliente_com_dados, rota, destino):
    resposta = cliente_com_dados.get(rota, follow_redirects=False)
    assert resposta.status_code == 307
    assert resposta.headers["location"].removeprefix("http://testserver") == destino

    seguida = cliente_com_dados.get(rota, follow_redirects=True)
    assert seguida.status_code == 200
    assert ler_json(seguida) == cliente_com_dados.get(destino).json()


def test_cadastro_com_barra_no_final_chega_a_api_uma_vez(cliente):
    resposta = cliente.post("/processos/", json=PROCESSO, follow_redirects=True)

    assert resposta.status_code == 201
    assert ler_json(resposta)["numero"] == PROCESSO["numero"]
    assert len(cliente.get("/processos").json()) == 1


# --- Endereços que não existem ou que tentam sair da pasta ---


@pytest.mark.parametrize(
    "aceita",
    ["*/*", "text/html,application/xhtml+xml,*/*;q=0.8"],
    ids=["script", "navegador"],
)
@pytest.mark.parametrize(
    "rota",
    [
        "/nao-existe",
        "/nao-existe.html",
        "/pasta/nao-existe.js",
        "/processo",
        "/processos/1/nao-existe",
        "/frontend/index.html",
        "/backend/app/main.py",
    ],
)
def test_endereco_desconhecido_da_404_e_nao_a_pagina(cliente_com_dados, rota, aceita):
    """O navegador pede "text/html" ao abrir um endereço, e o FastAPI olha isso."""
    assert cliente_com_dados.get("/").status_code == 200  # a entrega está ligada

    resposta = cliente_com_dados.get(rota, headers={"Accept": aceita})

    assert resposta.status_code == 404
    assert "<html" not in resposta.text.lower()


@pytest.fixture
def servidor(banco):
    """Servidor de verdade, em uma porta livre do próprio computador.

    O TestClient resolve os ".." antes de enviar, e o pedido perigoso nunca chegaria
    ao sistema. O http.client envia o endereço como foi escrito.

    Devolve a função que faz o pedido e a lista de caminhos que o app recebeu.
    """
    recebidos = []

    async def app(scope, receive, send):
        if scope["type"] == "http":
            recebidos.append(scope["path"])
        await main.app(scope, receive, send)

    soquete = socket.socket()
    soquete.bind(("127.0.0.1", 0))
    porta = soquete.getsockname()[1]
    uvicorn_ = uvicorn.Server(uvicorn.Config(app, log_level="critical"))
    linha = threading.Thread(
        target=uvicorn_.run, kwargs={"sockets": [soquete]}, daemon=True
    )
    linha.start()
    limite = time.monotonic() + 10
    while not uvicorn_.started:
        assert linha.is_alive() and time.monotonic() < limite, "o servidor não subiu"
        time.sleep(0.01)

    def pedir(caminho):
        conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
        try:
            conexao.request("GET", caminho)
            resposta = conexao.getresponse()
            return resposta.status, resposta.read()
        finally:
            conexao.close()

    yield pedir, recebidos

    uvicorn_.should_exit = True
    linha.join(timeout=10)
    soquete.close()
    assert not linha.is_alive(), "o servidor não desligou"


@pytest.mark.parametrize("arquivo", ["backend/app/main.py", "backend/prazos.db"])
@pytest.mark.parametrize(
    "enviado, recebido",
    [
        ("/../{normal}", "/../{normal}"),
        ("/x/../../{normal}", "/x/../../{normal}"),
        ("/%2e%2e/{normal}", "/../{normal}"),
        ("/..%2f{normal}", "/../{normal}"),
        ("/..\\{invertida}", "/..\\{invertida}"),
        ("/..%5c{invertida_codificada}", "/..\\{invertida}"),
        ("/%252e%252e/{normal}", "/%2e%2e/{normal}"),
        ("/{raiz}/{normal}", "/{raiz}/{normal}"),
        ("//{raiz}/{normal}", "//{raiz}/{normal}"),
    ],
    ids=[
        "ponto_ponto",
        "ponto_ponto_no_meio",
        "pontos_codificados",
        "barra_codificada",
        "barra_invertida",
        "barra_invertida_codificada",
        "codificado_duas_vezes",
        "caminho_completo",
        "caminho_completo_com_duas_barras",
    ],
)
def test_nao_entrega_arquivos_de_fora_da_pasta(servidor, enviado, recebido, arquivo):
    pedir, recebidos = servidor
    partes = {
        "normal": arquivo,
        "invertida": arquivo.replace("/", "\\"),
        "invertida_codificada": arquivo.replace("/", "%5c"),
        "raiz": RAIZ.as_posix().lstrip("/"),
    }
    # Sem isso, o teste passaria mesmo com a entrega desligada.
    codigo, corpo = pedir("/index.html")
    assert (codigo, corpo) == (200, (PASTA_FRONTEND / "index.html").read_bytes())

    codigo, corpo = pedir(enviado.format(**partes))

    # Prova que o endereço perigoso chegou inteiro ao app.
    assert recebidos[-1] == recebido.format(**partes)
    assert codigo == 404
    assert json.loads(corpo).keys() == {"detail"}  # só o aviso, nada do arquivo


# --- Pasta em que o sistema é iniciado ---

PEDIDOS_EM_OUTRO_PROCESSO = """
import json, sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from fastapi.testclient import TestClient
from backend.app import database, main

database.CAMINHO_BANCO = Path(sys.argv[2])
with TestClient(main.app) as cliente:
    respostas = [cliente.get(rota) for rota in ("/", "/processos")]
print(json.dumps([[r.status_code, r.text] for r in respostas]))
"""


def test_entrega_nao_depende_da_pasta_em_que_o_sistema_foi_iniciado(tmp_path):
    """Usa outro processo, porque a pasta inicial só conta quando o app é carregado."""
    # Uma pasta "frontend" falsa: é ela que abriria se o caminho fosse relativo.
    isca = tmp_path / "frontend"
    isca.mkdir()
    (isca / "index.html").write_text("isca", encoding="utf-8")

    resultado = subprocess.run(
        [sys.executable, "-c", PEDIDOS_EM_OUTRO_PROCESSO, RAIZ, tmp_path / "teste.db"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert resultado.returncode == 0, resultado.stderr
    pagina, processos = json.loads(resultado.stdout)
    assert pagina[0] == 200
    assert "lista de processos" in pagina[1].lower()
    assert processos == [200, "[]"]
