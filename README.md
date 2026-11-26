# cotacoes-api

[![CI](https://github.com/Kenzokishi/cotacoes-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Kenzokishi/cotacoes-api/actions/workflows/ci.yml)

API em Python para montar **mapa de cotação**: você cadastra os itens de uma compra, lança a proposta de cada fornecedor e a API compara os preços item a item.

Nasceu de um problema real: no trabalho, preciso comparar orçamentos de fornecedores para pedidos de aditivo de obra, usando a **mediana** dos preços. Numa dessas planilhas, um preço digitado como texto (`185,450,0`) foi ignorado em silêncio pela fórmula da mediana e mudou o resultado. Aqui, isso não passa: preço ambíguo é recusado na entrada.

<img src="docs/mapa-excel.png" alt="Mapa de cotação exportado para Excel, com o preço fora da curva em amarelo" width="100%">

## O que ela faz

- **Processos de compra:** um título e os itens, com unidade e quantidade.
- **Propostas:** preço de cada fornecedor por item, data e validade (em data ou em dias). Aceita preço como número ou no formato brasileiro (`R$ 1.234,56`) e recusa formatos ambíguos.
- **Mapa de cotação:** para cada item, mostra mediana, média, menor preço e quem deu o menor preço. O preço de referência pode ser a mediana (padrão), a média ou o menor.
- **Propostas vencidas** ficam fora do cálculo e aparecem listadas à parte.
- **Fora da curva:** preço que se afasta mais de 30% da mediana do item é marcado, porque costuma ser erro de digitação ou outra especificação.
- **Aviso** quando um item tem menos de 3 cotações válidas.
- **Exportação para Excel**, pronta para imprimir, com uma coluna por fornecedor e os preços fora da curva em amarelo.

## Endpoints

| Método | Rota | O que faz |
| --- | --- | --- |
| POST | `/processos` | Cria um processo com os itens |
| GET | `/processos/{id}` | Itens e propostas, indicando as vencidas |
| POST | `/processos/{id}/propostas` | Lança a proposta de um fornecedor |
| DELETE | `/processos/{id}/propostas/{proposta_id}` | Remove uma proposta |
| GET | `/processos/{id}/mapa?metodo=mediana` | Mapa de cotação em JSON (`mediana`, `media` ou `menor`) |
| GET | `/processos/{id}/mapa.xlsx` | O mesmo mapa em Excel |

A documentação interativa fica em `/docs`.

## Stack

Python 3.13, FastAPI, Pydantic, SQLAlchemy 2 (SQLite por padrão, PostgreSQL pela variável `DATABASE_URL`), openpyxl, pytest e Ruff, Docker e GitHub Actions.

## Rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Documentação em http://localhost:8000/docs. Com Docker: `docker compose up -d --build`.

## Exemplo

```bash
# Processo com dois itens
curl -X POST localhost:8000/processos -H "Content-Type: application/json" -d '{
  "titulo": "Portas de alumínio da obra",
  "itens": [
    {"descricao": "Porta de alumínio 0,80 x 2,10", "quantidade": 10},
    {"descricao": "Porta de alumínio 0,90 x 2,10", "quantidade": 4}
  ]}'

# Proposta de um fornecedor, válida por 30 dias
curl -X POST localhost:8000/processos/1/propostas -H "Content-Type: application/json" -d '{
  "fornecedor": "Alfa Esquadrias", "data": "2026-11-20", "validade_dias": 30,
  "precos": [{"item_id": 1, "preco_unitario": "1.200,00"}, {"item_id": 2, "preco_unitario": "1.400,00"}]}'

# Mapa pela mediana, em Excel
curl -o mapa.xlsx "localhost:8000/processos/1/mapa.xlsx?metodo=mediana"
```

## Testes

```bash
pytest
```

São 23 testes: leitura de preços (formatos aceitos e recusados), mediana, média e fora da curva, além do fluxo pela API com proposta vencida, método de menor preço, aviso de poucas cotações, item de outro processo, fornecedor repetido e o conteúdo da planilha exportada. A data de hoje é uma dependência do FastAPI, então os testes usam uma data fixa e um banco SQLite em memória.

## Estrutura

```
app/
  main.py         rotas
  precos.py       leitura de preço no formato brasileiro, mediana, média e fora da curva
  comparativo.py  monta o mapa de cotação
  excel.py        exporta o mapa para Excel
  models.py       tabelas (SQLAlchemy)
  schemas.py      entrada e saída (Pydantic)
tests/
```

## Licença

MIT
