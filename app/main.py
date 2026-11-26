from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.comparativo import montar_mapa
from app.db import Base, engine, get_db
from app.excel import gerar_planilha
from app.models import Item, Preco, Processo, Proposta
from app.schemas import Mapa, Metodo, NovaProposta, NovoProcesso, ProcessoOut, PropostaOut

FUSO = ZoneInfo("America/Porto_Velho")


def hoje() -> date:
    return datetime.now(FUSO).date()


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(
    title="Mapa de cotação",
    version="1.0.0",
    description=(
        "Compara propostas de fornecedores item a item, descarta as vencidas, marca preços fora da curva "
        "e calcula o preço de referência pela mediana, pela média ou pelo menor preço. Exporta o mapa para Excel."
    ),
    lifespan=ciclo_de_vida,
)

Db = Annotated[Session, Depends(get_db)]
Hoje = Annotated[date, Depends(hoje)]


def _carregar(db: Session, processo_id: int) -> Processo:
    processo = db.scalar(
        select(Processo)
        .where(Processo.id == processo_id)
        .options(selectinload(Processo.itens), selectinload(Processo.propostas).selectinload(Proposta.precos))
    )
    if not processo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Processo não encontrado")
    return processo


def _saida(processo: Processo, dia: date) -> ProcessoOut:
    return ProcessoOut(
        id=processo.id,
        titulo=processo.titulo,
        itens=processo.itens,
        propostas=[
            PropostaOut(id=p.id, fornecedor=p.fornecedor, data=p.data, validade=p.validade, vencida=p.validade < dia)
            for p in processo.propostas
        ],
    )


@app.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok"}


@app.post("/processos", status_code=201, response_model=ProcessoOut, tags=["Processos"])
def criar_processo(dados: NovoProcesso, db: Db, dia: Hoje):
    processo = Processo(titulo=dados.titulo.strip(), itens=[Item(**i.model_dump()) for i in dados.itens])
    db.add(processo)
    db.commit()
    return _saida(_carregar(db, processo.id), dia)


@app.get("/processos", tags=["Processos"])
def listar_processos(db: Db):
    processos = db.scalars(select(Processo).order_by(Processo.id.desc()))
    return [{"id": p.id, "titulo": p.titulo, "criado_em": p.criado_em} for p in processos]


@app.get("/processos/{processo_id}", response_model=ProcessoOut, tags=["Processos"])
def ver_processo(processo_id: int, db: Db, dia: Hoje):
    return _saida(_carregar(db, processo_id), dia)


@app.post("/processos/{processo_id}/propostas", status_code=201, response_model=PropostaOut, tags=["Propostas"])
def adicionar_proposta(processo_id: int, dados: NovaProposta, db: Db, dia: Hoje):
    processo = _carregar(db, processo_id)
    ids_validos = {i.id for i in processo.itens}
    desconhecidos = sorted({p.item_id for p in dados.precos} - ids_validos)
    if desconhecidos:
        raise HTTPException(422, f"Itens que não são deste processo: {desconhecidos}")
    if len({p.item_id for p in dados.precos}) != len(dados.precos):
        raise HTTPException(422, "Item repetido na proposta")

    proposta = Proposta(
        processo_id=processo.id,
        fornecedor=dados.fornecedor.strip(),
        cnpj=dados.cnpj,
        data=dados.data,
        validade=dados.validade,
        precos=[Preco(item_id=p.item_id, preco_unitario=p.preco_unitario) for p in dados.precos],
    )
    db.add(proposta)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Este fornecedor já mandou proposta neste processo") from None
    return PropostaOut(
        id=proposta.id,
        fornecedor=proposta.fornecedor,
        data=proposta.data,
        validade=proposta.validade,
        vencida=proposta.validade < dia,
    )


@app.delete("/processos/{processo_id}/propostas/{proposta_id}", status_code=204, tags=["Propostas"])
def remover_proposta(processo_id: int, proposta_id: int, db: Db):
    proposta = db.get(Proposta, proposta_id)
    if not proposta or proposta.processo_id != processo_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proposta não encontrada")
    db.delete(proposta)
    db.commit()
    return Response(status_code=204)


@app.get("/processos/{processo_id}/mapa", response_model=Mapa, tags=["Mapa de cotação"])
def mapa(processo_id: int, db: Db, dia: Hoje, metodo: Metodo = Metodo.mediana):
    return montar_mapa(_carregar(db, processo_id), metodo, dia)


@app.get(
    "/processos/{processo_id}/mapa.xlsx",
    tags=["Mapa de cotação"],
    response_class=Response,
    responses={200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}},
)
def mapa_excel(processo_id: int, db: Db, dia: Hoje, metodo: Metodo = Metodo.mediana):
    planilha = gerar_planilha(montar_mapa(_carregar(db, processo_id), metodo, dia))
    return Response(
        planilha,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="mapa-de-cotacao-{processo_id}.xlsx"'},
    )
