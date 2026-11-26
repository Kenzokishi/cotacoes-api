"""Leitura de preços no formato brasileiro e as contas do mapa de cotação."""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from statistics import median

CENTAVO = Decimal("0.01")

# 1234,56 · 1.234,56 · 1234 · 1234.56 (ponto decimal só quando não há vírgula e tem 1 ou 2 casas)
_BR = re.compile(r"^\d{1,3}(\.\d{3})*(,\d{1,2})?$|^\d+(,\d{1,2})?$")
_PONTO_DECIMAL = re.compile(r"^\d+\.\d{1,2}$")


class PrecoInvalido(ValueError):
    pass


def ler_preco(valor: str | int | float | Decimal) -> Decimal:
    """Converte um preço para Decimal.

    Aceita número ou texto como "R$ 1.234,56". Recusa textos ambíguos, como "185,450,0",
    que uma planilha guardaria como texto e que sumiriam de uma fórmula de mediana sem aviso.
    """
    if isinstance(valor, bool):
        raise PrecoInvalido("Preço inválido")
    if isinstance(valor, (int, float, Decimal)):
        numero = Decimal(str(valor))
    else:
        texto = valor.strip().replace("R$", "").replace(" ", "")
        if _BR.match(texto):
            numero = Decimal(texto.replace(".", "").replace(",", "."))
        elif _PONTO_DECIMAL.match(texto):
            numero = Decimal(texto)
        else:
            raise PrecoInvalido(f"Não consegui ler o preço {valor!r}. Use o formato 1.234,56")
    try:
        numero = numero.quantize(CENTAVO, rounding=ROUND_HALF_UP)
    except InvalidOperation as erro:
        raise PrecoInvalido(f"Preço inválido: {valor!r}") from erro
    if numero <= 0:
        raise PrecoInvalido("O preço precisa ser maior que zero")
    return numero


def mediana(precos: list[Decimal]) -> Decimal:
    return Decimal(median(precos)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def media(precos: list[Decimal]) -> Decimal:
    return (sum(precos) / len(precos)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def fora_da_curva(preco: Decimal, referencia: Decimal, tolerancia: Decimal = Decimal("0.30")) -> bool:
    """Preço que se afasta mais de 30% da mediana: vale conferir se não é erro de digitação ou outra especificação."""
    return abs(preco - referencia) > referencia * tolerancia
