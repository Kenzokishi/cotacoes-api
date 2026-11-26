"""Exporta o mapa de cotação para Excel, com um preço por fornecedor em cada coluna."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.schemas import Mapa

MOEDA = "R$ #,##0.00"
AMARELO = PatternFill("solid", fgColor="FFF2CC")
CINZA = PatternFill("solid", fgColor="EDEDED")


def gerar_planilha(mapa: Mapa) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Mapa de cotação"

    fornecedores = sorted({p.fornecedor for linha in mapa.linhas for p in linha.precos})
    ws["A1"] = f"Mapa de cotação: {mapa.processo}"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = f"Referência: {mapa.metodo.value} das propostas válidas em {mapa.data_base:%d/%m/%Y}"
    if mapa.propostas_vencidas:
        ws["A3"] = "Propostas vencidas, fora do cálculo: " + ", ".join(mapa.propostas_vencidas)

    cabecalho = ["Item", "Un.", "Qtd.", *fornecedores, "Mediana", "Média", "Menor", "Preço de referência", "Total"]
    linha_cab = 5
    for col, titulo in enumerate(cabecalho, start=1):
        celula = ws.cell(row=linha_cab, column=col, value=titulo)
        celula.font = Font(bold=True)
        celula.fill = CINZA
        celula.alignment = Alignment(horizontal="center", wrap_text=True)

    r = linha_cab
    for linha in mapa.linhas:
        r += 1
        ws.cell(row=r, column=1, value=linha.descricao)
        ws.cell(row=r, column=2, value=linha.unidade)
        ws.cell(row=r, column=3, value=float(linha.quantidade))
        por_fornecedor = {p.fornecedor: p for p in linha.precos}
        for i, nome in enumerate(fornecedores, start=4):
            p = por_fornecedor.get(nome)
            if p:
                c = ws.cell(row=r, column=i, value=float(p.preco_unitario))
                c.number_format = MOEDA
                if p.fora_da_curva:
                    c.fill = AMARELO
        base = 4 + len(fornecedores)
        for j, valor in enumerate([linha.mediana, linha.media, linha.menor, linha.preco_referencia, linha.total_referencia]):
            c = ws.cell(row=r, column=base + j, value=float(valor) if valor is not None else None)
            c.number_format = MOEDA

    r += 1
    ws.cell(row=r, column=1, value="Total").font = Font(bold=True)
    total = ws.cell(row=r, column=len(cabecalho), value=float(mapa.total))
    total.number_format = MOEDA
    total.font = Font(bold=True)

    ws.cell(row=r + 2, column=1, value="Em amarelo: preço que se afasta mais de 30% da mediana do item.")
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 6
    ws.column_dimensions["C"].width = 8
    for col in range(4, len(cabecalho) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 16
    ws.freeze_panes = ws.cell(row=linha_cab + 1, column=4)

    # Impressão: paisagem, cabendo na largura de uma folha
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    saida = BytesIO()
    wb.save(saida)
    return saida.getvalue()
