from decimal import Decimal

import pytest

from app.precos import PrecoInvalido, fora_da_curva, ler_preco, media, mediana


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("1.234,56", "1234.56"),
        ("R$ 1.234,56", "1234.56"),
        ("1234,5", "1234.50"),
        ("1234", "1234.00"),
        ("1234.56", "1234.56"),
        ("185.450,00", "185450.00"),
        (99.9, "99.90"),
    ],
)
def test_le_formatos_validos(texto, esperado):
    assert ler_preco(texto) == Decimal(esperado)


@pytest.mark.parametrize("texto", ["185,450,0", "1,234.56", "abc", "", "0", "-10", "12,345"])
def test_recusa_formatos_ambiguos_ou_invalidos(texto):
    with pytest.raises(PrecoInvalido):
        ler_preco(texto)


def test_mediana_par_e_impar():
    assert mediana([Decimal("10"), Decimal("30"), Decimal("20")]) == Decimal("20.00")
    assert mediana([Decimal("10"), Decimal("20"), Decimal("30"), Decimal("41")]) == Decimal("25.00")


def test_media_arredonda_no_centavo():
    assert media([Decimal("10"), Decimal("10"), Decimal("10.01")]) == Decimal("10.00")


def test_fora_da_curva():
    assert fora_da_curva(Decimal("140"), Decimal("100"))
    assert not fora_da_curva(Decimal("125"), Decimal("100"))
