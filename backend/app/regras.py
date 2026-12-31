def calcular_situacao(data_limite, cumprido, hoje):
    """Devolve a situação do prazo (RN-05). As datas são do tipo date."""
    if cumprido:
        return "cumprido"

    dias_restantes = (data_limite - hoje).days

    if dias_restantes < 0:
        return "vencido"
    if dias_restantes <= 7:
        return "perto_de_vencer"
    return "pendente"


def abertura_no_futuro(data_abertura, hoje):
    """Diz se a data de abertura é depois de hoje (RN-09). Hoje é aceito."""
    return data_abertura > hoje


def procurador_contem(procurador, trecho):
    """Diz se o nome do procurador contém o trecho (RN-11). Trecho vazio aceita todos.

    Maiúsculas não importam, mas a acentuação deve ser igual.
    """
    return trecho.lower() in procurador.lower()
