"""Monta o mapa de cotação: para cada item, compara os preços das propostas ainda válidas."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.models import Processo
from app.precos import CENTAVO, fora_da_curva, media, mediana
from app.schemas import LinhaDoMapa, Mapa, Metodo, PrecoNoMapa

MINIMO_DE_COTACOES = 3


def montar_mapa(processo: Processo, metodo: Metodo, hoje: date) -> Mapa:
    validas = [p for p in processo.propostas if p.validade >= hoje]
    vencidas = [p.fornecedor for p in processo.propostas if p.validade < hoje]

    linhas: list[LinhaDoMapa] = []
    total = Decimal("0")
    for item in processo.itens:
        cotados = [
            (proposta.fornecedor, preco.preco_unitario)
            for proposta in validas
            for preco in proposta.precos
            if preco.item_id == item.id
        ]
        valores = [v for _, v in cotados]

        if not valores:
            linhas.append(
                LinhaDoMapa(
                    item_id=item.id,
                    descricao=item.descricao,
                    unidade=item.unidade,
                    quantidade=item.quantidade,
                    precos=[],
                    cotacoes_validas=0,
                    mediana=None,
                    media=None,
                    menor=None,
                    fornecedor_menor=None,
                    preco_referencia=None,
                    total_referencia=None,
                    aviso="Nenhuma cotação válida",
                )
            )
            continue

        med = mediana(valores)
        fornecedor_menor, menor = min(cotados, key=lambda c: c[1])
        referencia = {Metodo.mediana: med, Metodo.media: media(valores), Metodo.menor: menor}[metodo]
        total_item = (referencia * item.quantidade).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        total += total_item

        aviso = None
        if len(valores) < MINIMO_DE_COTACOES:
            aviso = f"Só {len(valores)} cotação(ões) válida(s); o recomendado é pelo menos {MINIMO_DE_COTACOES}"

        linhas.append(
            LinhaDoMapa(
                item_id=item.id,
                descricao=item.descricao,
                unidade=item.unidade,
                quantidade=item.quantidade,
                precos=[PrecoNoMapa(fornecedor=f, preco_unitario=v, fora_da_curva=fora_da_curva(v, med)) for f, v in cotados],
                cotacoes_validas=len(valores),
                mediana=med,
                media=media(valores),
                menor=menor,
                fornecedor_menor=fornecedor_menor,
                preco_referencia=referencia,
                total_referencia=total_item,
                aviso=aviso,
            )
        )

    return Mapa(
        processo=processo.titulo,
        metodo=metodo,
        data_base=hoje,
        propostas_vencidas=vencidas,
        linhas=linhas,
        total=total.quantize(CENTAVO),
    )
