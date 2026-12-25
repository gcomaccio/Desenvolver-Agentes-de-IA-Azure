"""Formato e validação dos dados de entrada."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, StringConstraints


def validar_data(valor):
    """Aceita só texto no formato AAAA-MM-DD.

    Sem isso, o Pydantic aceitaria números e os transformaria em datas.
    """
    if not isinstance(valor, str):
        raise ValueError("a data deve ser um texto")
    data = date.fromisoformat(valor)
    if data.isoformat() != valor:
        raise ValueError("a data deve estar no formato AAAA-MM-DD")
    return data


# Tira os espaços das pontas e recusa o texto que ficar vazio.
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Data = Annotated[date, BeforeValidator(validar_data)]


class ProcessoEntrada(BaseModel):
    """Dados para criar ou editar um processo. O status não entra aqui."""

    numero: Texto
    tipo: Literal["cível", "trabalhista", "tributário"]
    data_abertura: Data
    procurador_responsavel: Texto
