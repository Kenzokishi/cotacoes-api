from io import BytesIO

from openpyxl import load_workbook

PROCESSO = {
    "titulo": "Portas de alumínio da obra",
    "itens": [
        {"descricao": "Porta de alumínio 0,80 x 2,10", "unidade": "un", "quantidade": 10},
        {"descricao": "Porta de alumínio 0,90 x 2,10", "unidade": "un", "quantidade": 4},
    ],
}


def criar(cliente):
    r = cliente.post("/processos", json=PROCESSO)
    assert r.status_code == 201
    return r.json()


def proposta(cliente, pid, itens, fornecedor, precos, data="2026-11-10", validade_dias=30):
    return cliente.post(
        f"/processos/{pid}/propostas",
        json={
            "fornecedor": fornecedor,
            "data": data,
            "validade_dias": validade_dias,
            "precos": [{"item_id": i["id"], "preco_unitario": p} for i, p in zip(itens, precos, strict=True)],
        },
    )


def test_mapa_pela_mediana_ignora_proposta_vencida(cliente):
    proc = criar(cliente)
    pid, itens = proc["id"], proc["itens"]
    assert proposta(cliente, pid, itens, "Alfa Esquadrias", ["1.200,00", "1.400,00"]).status_code == 201
    assert proposta(cliente, pid, itens, "Beta Alumínio", ["1.000,00", "1.300,00"]).status_code == 201
    assert proposta(cliente, pid, itens, "Gama Vidros", ["1.100,00", "1.900,00"]).status_code == 201
    # Vencida: validade em 15/10, antes da data base (20/11)
    assert proposta(cliente, pid, itens, "Delta", ["500,00", "600,00"], data="2026-10-01", validade_dias=14).status_code == 201

    mapa = cliente.get(f"/processos/{pid}/mapa").json()
    assert mapa["propostas_vencidas"] == ["Delta"]

    porta80, porta90 = mapa["linhas"]
    assert porta80["mediana"] == "1100.00"
    assert porta80["menor"] == "1000.00"
    assert porta80["fornecedor_menor"] == "Beta Alumínio"
    assert porta80["total_referencia"] == "11000.00"
    # 1.900 está mais de 30% acima da mediana de 1.400
    assert [p["fora_da_curva"] for p in porta90["precos"]] == [False, False, True]
    assert mapa["total"] == "16600.00"  # 11.000 + 4 x 1.400


def test_metodo_menor_preco_e_aviso_de_poucas_cotacoes(cliente):
    proc = criar(cliente)
    pid, itens = proc["id"], proc["itens"]
    proposta(cliente, pid, itens, "Alfa", ["1200", "1400"])
    proposta(cliente, pid, itens, "Beta", ["1000", "1300"])

    mapa = cliente.get(f"/processos/{pid}/mapa?metodo=menor").json()
    assert mapa["linhas"][0]["preco_referencia"] == "1000.00"
    assert "2 cotação(ões)" in mapa["linhas"][0]["aviso"]


def test_preco_ambiguo_e_recusado(cliente):
    proc = criar(cliente)
    r = proposta(cliente, proc["id"], proc["itens"], "Alfa", ["185,450,0", "100"])
    assert r.status_code == 422
    assert "1.234,56" in r.text


def test_item_de_outro_processo_e_fornecedor_repetido(cliente):
    proc = criar(cliente)
    outro = criar(cliente)
    r = proposta(cliente, proc["id"], outro["itens"], "Alfa", ["100", "200"])
    assert r.status_code == 422

    assert proposta(cliente, proc["id"], proc["itens"], "Alfa", ["100", "200"]).status_code == 201
    assert proposta(cliente, proc["id"], proc["itens"], "Alfa", ["110", "210"]).status_code == 409


def test_processo_mostra_quais_propostas_venceram(cliente):
    proc = criar(cliente)
    proposta(cliente, proc["id"], proc["itens"], "Velha", ["100", "200"], data="2026-01-01", validade_dias=10)
    detalhe = cliente.get(f"/processos/{proc['id']}").json()
    assert detalhe["propostas"][0]["vencida"] is True
    assert cliente.get("/processos/999").status_code == 404


def test_exporta_excel(cliente):
    proc = criar(cliente)
    pid, itens = proc["id"], proc["itens"]
    proposta(cliente, pid, itens, "Alfa", ["1.200,00", "1.400,00"])
    proposta(cliente, pid, itens, "Beta", ["1.000,00", "1.300,00"])
    proposta(cliente, pid, itens, "Gama", ["1.100,00", "1.900,00"])

    r = cliente.get(f"/processos/{pid}/mapa.xlsx")
    assert r.status_code == 200
    ws = load_workbook(BytesIO(r.content)).active
    assert ws["A1"].value == "Mapa de cotação: Portas de alumínio da obra"
    assert [c.value for c in ws[5]][:6] == ["Item", "Un.", "Qtd.", "Alfa", "Beta", "Gama"]
    assert ws.cell(row=6, column=7).value == 1100.0  # mediana da porta 0,80
    assert ws.cell(row=8, column=11).value == 16600.0  # total
