"""Contrato validado (Pydantic) entre o interpretador (LLM/regras) e o compilador SQL."""
from __future__ import annotations

import calendar
import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field, model_validator

METRICAS = (
    "faturamento", "num_pedidos", "ticket_medio", "clientes_ativos", "novos_clientes",
    "top_clientes", "variacao_faturamento", "clientes_inativos", "devolucoes",
)


class Periodo(BaseModel):
    tipo: Literal["ano", "trimestre", "mes", "intervalo", "ultimos_dias", "tudo"]
    ano: int | None = Field(None, ge=2009, le=2011)
    trimestre: int | None = Field(None, ge=1, le=4)
    mes: int | None = Field(None, ge=1, le=12)
    inicio: dt.date | None = None
    fim: dt.date | None = None
    dias: int | None = Field(None, ge=1, le=2000)

    @model_validator(mode="after")
    def _campos_obrigatorios(self):
        exige = {"ano": ["ano"], "trimestre": ["ano", "trimestre"], "mes": ["ano", "mes"],
                 "intervalo": ["inicio", "fim"], "ultimos_dias": ["dias"], "tudo": []}[self.tipo]
        faltam = [c for c in exige if getattr(self, c) is None]
        if faltam:
            raise ValueError(f"periodo '{self.tipo}' exige {faltam}")
        if self.tipo == "intervalo" and self.inicio > self.fim:
            raise ValueError("inicio depois do fim")
        return self

    def limites(self, referencia: dt.date, minimo: dt.date) -> tuple[dt.date, dt.date]:
        """Intervalo fechado [inicio, fim]. `referencia` = ultima data do dataset (nao 'hoje')."""
        if self.tipo == "ano":
            return dt.date(self.ano, 1, 1), dt.date(self.ano, 12, 31)
        if self.tipo == "trimestre":
            m = 3 * (self.trimestre - 1) + 1
            return dt.date(self.ano, m, 1), dt.date(self.ano, m + 2, calendar.monthrange(self.ano, m + 2)[1])
        if self.tipo == "mes":
            return dt.date(self.ano, self.mes, 1), dt.date(self.ano, self.mes, calendar.monthrange(self.ano, self.mes)[1])
        if self.tipo == "intervalo":
            return self.inicio, self.fim
        if self.tipo == "ultimos_dias":
            return referencia - dt.timedelta(days=self.dias - 1), referencia
        return minimo, referencia

    def descricao(self) -> str:
        if self.tipo == "ano":
            return f"ano {self.ano}"
        if self.tipo == "trimestre":
            return f"{self.trimestre}º trimestre de {self.ano}"
        if self.tipo == "mes":
            return f"{self.mes:02d}/{self.ano}"
        if self.tipo == "intervalo":
            return f"{self.inicio} a {self.fim}"
        if self.tipo == "ultimos_dias":
            return f"últimos {self.dias} dias até a data de referência"
        return "todo o período do dataset"


class Consulta(BaseModel):
    metrica: Literal[METRICAS]  # type: ignore[valid-type]
    periodo: Periodo | None = None
    comparar_com: Periodo | None = None      # base da variacao: variacao = (periodo - comparar_com) / comparar_com
    pais: str | None = None
    top_n: int = Field(10, ge=1, le=50)
    dias_inatividade: int = Field(90, ge=1, le=1000)

    @model_validator(mode="after")
    def _regras(self):
        if self.metrica == "variacao_faturamento" and (self.periodo is None or self.comparar_com is None):
            raise ValueError("variacao_faturamento exige periodo e comparar_com")
        return self


class Recusa(BaseModel):
    motivo: str
    codigo: Literal["nao_suportada", "escrita_bloqueada", "nao_entendida", "pais_desconhecido"]
