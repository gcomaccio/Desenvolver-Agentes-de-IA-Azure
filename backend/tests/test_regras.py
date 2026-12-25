"""Testes de calcular_situacao.

Os resultados esperados vêm de docs/requisitos.md (RN-04, RN-05, US-03) e de
docs/arquitetura.md ("Cálculo da situação"), não do código.
"""

from datetime import date, timedelta

import pytest

from backend.app.regras import calcular_situacao

# Mesmo "hoje" do exemplo da RN-05. O ano não importa para a regra.
HOJE = date(2026, 1, 10)


# RN-05: tabela do exemplo, com o dia antes, o dia exato e o dia depois
# de cada mudança de situação.
@pytest.mark.parametrize(
    "data_limite, esperado",
    [
        pytest.param(date(2020, 1, 10), "vencido", id="vencido_ha_anos"),
        pytest.param(date(2026, 1, 8), "vencido", id="venceu_ha_2_dias"),
        pytest.param(date(2026, 1, 9), "vencido", id="venceu_ontem"),
        pytest.param(date(2026, 1, 10), "perto_de_vencer", id="vence_hoje"),
        pytest.param(date(2026, 1, 11), "perto_de_vencer", id="vence_amanha"),
        pytest.param(date(2026, 1, 16), "perto_de_vencer", id="faltam_6_dias"),
        pytest.param(date(2026, 1, 17), "perto_de_vencer", id="faltam_7_dias"),
        pytest.param(date(2026, 1, 18), "pendente", id="faltam_8_dias"),
        pytest.param(date(2026, 1, 19), "pendente", id="faltam_9_dias"),
        pytest.param(date(2030, 1, 10), "pendente", id="faltam_anos"),
    ],
)
def test_prazo_nao_cumprido_segue_a_data_limite(data_limite, esperado):
    assert calcular_situacao(data_limite, False, HOJE) == esperado


# US-03 e arquitetura: "cumprido" é a primeira condição e vale para qualquer data.
@pytest.mark.parametrize("dias", [-365, -1, 0, 7, 8, 365])
def test_prazo_cumprido_e_sempre_cumprido(dias):
    data_limite = HOJE + timedelta(days=dias)

    assert calcular_situacao(data_limite, True, HOJE) == "cumprido"


# US-03: ao desmarcar, a situação volta a ser a da RN-05.
@pytest.mark.parametrize(
    "data_limite, esperado",
    [
        pytest.param(date(2026, 1, 9), "vencido", id="vencido"),
        pytest.param(date(2026, 1, 10), "perto_de_vencer", id="perto_de_vencer"),
        pytest.param(date(2026, 1, 18), "pendente", id="pendente"),
    ],
)
def test_desmarcar_cumprido_volta_para_a_situacao_da_data(data_limite, esperado):
    assert calcular_situacao(data_limite, True, HOJE) == "cumprido"
    assert calcular_situacao(data_limite, False, HOJE) == esperado


# Arquitetura: a coluna "cumprido" é guardada no banco como 0 ou 1.
@pytest.mark.parametrize(
    "cumprido, esperado",
    [
        pytest.param(0, "vencido", id="0_nao_cumprido"),
        pytest.param(1, "cumprido", id="1_cumprido"),
    ],
)
def test_aceita_cumprido_no_formato_do_banco(cumprido, esperado):
    assert calcular_situacao(date(2026, 1, 9), cumprido, HOJE) == esperado


# RN-05: a contagem é em dias, mesmo quando muda o mês ou o ano.
@pytest.mark.parametrize(
    "hoje, data_limite, esperado",
    [
        pytest.param(date(2026, 5, 1), date(2026, 4, 30), "vencido", id="mes_venceu_ontem"),
        pytest.param(date(2026, 4, 28), date(2026, 5, 5), "perto_de_vencer", id="mes_faltam_7"),
        pytest.param(date(2026, 4, 28), date(2026, 5, 6), "pendente", id="mes_faltam_8"),
        pytest.param(date(2027, 1, 1), date(2026, 12, 31), "vencido", id="ano_venceu_ontem"),
        pytest.param(date(2026, 12, 28), date(2027, 1, 4), "perto_de_vencer", id="ano_faltam_7"),
        pytest.param(date(2026, 12, 28), date(2027, 1, 5), "pendente", id="ano_faltam_8"),
        # 2028 é bissexto (tem 29/02); 2026 não é.
        pytest.param(date(2028, 2, 25), date(2028, 3, 3), "perto_de_vencer", id="bissexto_faltam_7"),
        pytest.param(date(2028, 2, 25), date(2028, 3, 4), "pendente", id="bissexto_faltam_8"),
        pytest.param(date(2026, 2, 25), date(2026, 3, 4), "perto_de_vencer", id="nao_bissexto_faltam_7"),
        pytest.param(date(2026, 2, 25), date(2026, 3, 5), "pendente", id="nao_bissexto_faltam_8"),
        pytest.param(date(2028, 3, 1), date(2028, 2, 29), "vencido", id="venceu_em_29_de_fevereiro"),
    ],
)
def test_contagem_de_dias_na_virada_de_mes_e_de_ano(hoje, data_limite, esperado):
    assert calcular_situacao(data_limite, False, hoje) == esperado


# Arquitetura: a situação depende do "hoje" informado, não do relógio do computador.
@pytest.mark.parametrize(
    "hoje, esperado",
    [
        pytest.param(date(2026, 1, 9), "pendente", id="8_dias_antes"),
        pytest.param(date(2026, 1, 10), "perto_de_vencer", id="7_dias_antes"),
        pytest.param(date(2026, 1, 17), "perto_de_vencer", id="no_dia"),
        pytest.param(date(2026, 1, 18), "vencido", id="1_dia_depois"),
    ],
)
def test_situacao_do_mesmo_prazo_muda_com_o_passar_dos_dias(hoje, esperado):
    assert calcular_situacao(date(2026, 1, 17), False, hoje) == esperado
