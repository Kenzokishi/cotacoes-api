from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.precos import PrecoInvalido, ler_preco


class Metodo(StrEnum):
    mediana = "mediana"
    media = "media"
    menor = "menor"


class NovoItem(BaseModel):
    descricao: str = Field(min_length=2, max_length=200)
    unidade: str = Field(default="un", min_length=1, max_length=10)
    quantidade: Decimal = Field(gt=0)


class NovoProcesso(BaseModel):
    titulo: str = Field(min_length=3, max_length=150)
    itens: list[NovoItem] = Field(min_length=1)


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    descricao: str
    unidade: str
    quantidade: Decimal


class PrecoIn(BaseModel):
    item_id: int
    preco_unitario: Decimal | str = Field(description='Número ou texto no formato brasileiro, como "1.234,56"')

    @field_validator("preco_unitario")
    @classmethod
    def converter(cls, valor):
        try:
            return ler_preco(valor)
        except PrecoInvalido as erro:
            raise ValueError(str(erro)) from erro


class NovaProposta(BaseModel):
    fornecedor: str = Field(min_length=2, max_length=150)
    cnpj: str | None = Field(default=None, pattern=r"^\d{14}$")
    data: date
    validade: date | None = None
    validade_dias: int | None = Field(default=None, gt=0, le=365)
    precos: list[PrecoIn] = Field(min_length=1)

    @model_validator(mode="after")
    def calcular_validade(self):
        if self.validade is None:
            if self.validade_dias is None:
                raise ValueError("Informe validade (data) ou validade_dias")
            self.validade = self.data + timedelta(days=self.validade_dias)
        if self.validade < self.data:
            raise ValueError("A validade não pode ser antes da data da proposta")
        return self


class PropostaOut(BaseModel):
    id: int
    fornecedor: str
    data: date
    validade: date
    vencida: bool


class ProcessoOut(BaseModel):
    id: int
    titulo: str
    itens: list[ItemOut]
    propostas: list[PropostaOut]


class PrecoNoMapa(BaseModel):
    fornecedor: str
    preco_unitario: Decimal
    fora_da_curva: bool


class LinhaDoMapa(BaseModel):
    item_id: int
    descricao: str
    unidade: str
    quantidade: Decimal
    precos: list[PrecoNoMapa]
    cotacoes_validas: int
    mediana: Decimal | None
    media: Decimal | None
    menor: Decimal | None
    fornecedor_menor: str | None
    preco_referencia: Decimal | None
    total_referencia: Decimal | None
    aviso: str | None


class Mapa(BaseModel):
    processo: str
    metodo: Metodo
    data_base: date
    propostas_vencidas: list[str]
    linhas: list[LinhaDoMapa]
    total: Decimal
