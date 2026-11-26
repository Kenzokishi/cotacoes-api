from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Processo(Base):
    """Uma compra que precisa de cotação, por exemplo "Portas de alumínio da obra X"."""

    __tablename__ = "processo"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(150))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())

    itens: Mapped[list["Item"]] = relationship(back_populates="processo", cascade="all, delete-orphan", order_by="Item.id")
    propostas: Mapped[list["Proposta"]] = relationship(
        back_populates="processo", cascade="all, delete-orphan", order_by="Proposta.id"
    )


class Item(Base):
    __tablename__ = "item"

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("processo.id"))
    descricao: Mapped[str] = mapped_column(String(200))
    unidade: Mapped[str] = mapped_column(String(10))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    processo: Mapped[Processo] = relationship(back_populates="itens")


class Proposta(Base):
    """O orçamento de um fornecedor para o processo."""

    __tablename__ = "proposta"
    __table_args__ = (UniqueConstraint("processo_id", "fornecedor"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    processo_id: Mapped[int] = mapped_column(ForeignKey("processo.id"))
    fornecedor: Mapped[str] = mapped_column(String(150))
    cnpj: Mapped[str | None] = mapped_column(String(14))
    data: Mapped[date]
    validade: Mapped[date]

    processo: Mapped[Processo] = relationship(back_populates="propostas")
    precos: Mapped[list["Preco"]] = relationship(back_populates="proposta", cascade="all, delete-orphan")


class Preco(Base):
    __tablename__ = "preco"
    __table_args__ = (UniqueConstraint("proposta_id", "item_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    proposta_id: Mapped[int] = mapped_column(ForeignKey("proposta.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("item.id"))
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    proposta: Mapped[Proposta] = relationship(back_populates="precos")
