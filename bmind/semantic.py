"""Camada semantica: catalogo de metricas + compilador Consulta -> SQL parametrizado.

O LLM nunca escreve SQL. Cada metrica tem um modelo fixo; so valores entram como parametros (?).
Definicoes de negocio estao nas views `vendas`, `devolucoes` e `clientes` (ver scripts/build_db.py).
"""
from __future__ import annotations

import datetime as dt
import sqlite3
import unicodedata
from dataclasses import dataclass, field

from .schema import Consulta, Periodo

CATALOGO = {
    "faturamento": "Soma de quantidade x preco das vendas validas no periodo (exclui cancelamentos, devolucoes e codigos que nao sao produto).",
    "num_pedidos": "Numero de faturas (invoices) distintas de vendas validas no periodo.",
    "ticket_medio": "Faturamento dividido pelo numero de pedidos distintos no periodo.",
    "clientes_ativos": "Clientes identificados (Customer ID) distintos com ao menos uma venda valida no periodo.",
    "novos_clientes": "Clientes cuja PRIMEIRA compra no dataset ocorreu no periodo (dataset comeca em 2009-12-01: dez/2009 superestima).",
    "top_clientes": "Clientes identificados com maior faturamento no periodo (ranking de top_n).",
    "variacao_faturamento": "Variacao percentual do faturamento: (periodo - comparar_com) / comparar_com.",
    "clientes_inativos": "Clientes identificados cuja ultima compra e anterior a (data de referencia - dias_inatividade).",
    "devolucoes": "Valor devolvido/cancelado (faturas 'C') no periodo, em valor positivo.",
}

PAISES_PT = {"reino unido": "United Kingdom", "inglaterra": "United Kingdom", "uk": "United Kingdom", "alemanha": "Germany", "franca": "France",
             "irlanda": "EIRE", "espanha": "Spain", "holanda": "Netherlands", "paises baixos": "Netherlands", "belgica": "Belgium", "suica": "Switzerland",
             "portugal": "Portugal", "australia": "Australia", "noruega": "Norway", "italia": "Italy", "suecia": "Sweden", "dinamarca": "Denmark",
             "finlandia": "Finland", "austria": "Austria", "japao": "Japan", "polonia": "Poland", "grecia": "Greece", "chipre": "Cyprus",
             "brasil": "Brazil", "canada": "Canada", "estados unidos": "USA", "eua": "USA", "africa do sul": "RSA", "arabia saudita": "Saudi Arabia",
             "cingapura": "Singapore", "islandia": "Iceland", "libano": "Lebanon", "lituania": "Lithuania", "malta": "Malta", "israel": "Israel",
             "emirados arabes": "United Arab Emirates", "republica tcheca": "Czech Republic", "bahrein": "Bahrain", "tailandia": "Thailand"}


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower().strip()).encode("ascii", "ignore").decode()


def normalizar_pais(nome: str, paises_db: list[str]) -> str | None:
    k = _sem_acento(nome)
    if k in PAISES_PT:
        return PAISES_PT[k]
    for p in paises_db:
        if _sem_acento(p) == k:
            return p
    return None


@dataclass
class Compilado:
    sql: str
    params: tuple
    forma: str                      # 'escalar' | 'tabela' | 'variacao'
    criterios: list[str] = field(default_factory=list)


def compilar(c: Consulta, referencia: dt.date, minimo: dt.date, pais_db: str | None = None) -> Compilado:
    per = c.periodo or Periodo(tipo="tudo")
    ini, fim = (d.isoformat() for d in per.limites(referencia, minimo))
    filtro_pais, p_pais = (" AND pais = ?", (pais_db,)) if pais_db else ("", ())
    crit = [f"período: {per.descricao()} ({ini} a {fim})"] + ([f"país: {pais_db}"] if pais_db else [])
    m = c.metrica
    if m == "faturamento":
        return Compilado(f"SELECT SUM(valor) AS valor FROM vendas WHERE data BETWEEN ? AND ?{filtro_pais}", (ini, fim) + p_pais, "escalar", crit)
    if m == "num_pedidos":
        return Compilado(f"SELECT COUNT(DISTINCT invoice) AS valor FROM vendas WHERE data BETWEEN ? AND ?{filtro_pais}", (ini, fim) + p_pais, "escalar", crit)
    if m == "ticket_medio":
        return Compilado(f"SELECT SUM(valor) * 1.0 / COUNT(DISTINCT invoice) AS valor FROM vendas WHERE data BETWEEN ? AND ?{filtro_pais}", (ini, fim) + p_pais, "escalar", crit)
    if m == "clientes_ativos":
        return Compilado(f"SELECT COUNT(DISTINCT cliente_id) AS valor FROM vendas WHERE cliente_id IS NOT NULL AND data BETWEEN ? AND ?{filtro_pais}", (ini, fim) + p_pais, "escalar", crit)
    if m == "novos_clientes":
        return Compilado(f"SELECT COUNT(*) AS valor FROM clientes WHERE primeira_compra BETWEEN ? AND ?{filtro_pais}", (ini, fim) + p_pais, "escalar", crit)
    if m == "top_clientes":
        return Compilado(f"SELECT cliente_id, MIN(pais) AS pais, ROUND(SUM(valor), 2) AS faturamento FROM vendas WHERE cliente_id IS NOT NULL AND data BETWEEN ? AND ?{filtro_pais} "
                         "GROUP BY cliente_id ORDER BY SUM(valor) DESC, cliente_id LIMIT ?", (ini, fim) + p_pais + (c.top_n,), "tabela", crit + [f"top {c.top_n}; só clientes identificados"])
    if m == "devolucoes":
        return Compilado(f"SELECT SUM(valor) AS valor FROM devolucoes WHERE data BETWEEN ? AND ?{filtro_pais}", (ini, fim) + p_pais, "escalar", crit)
    if m == "clientes_inativos":
        corte = (referencia - dt.timedelta(days=c.dias_inatividade)).isoformat()
        return Compilado(f"SELECT COUNT(*) AS valor FROM clientes WHERE ultima_compra < ?{filtro_pais}", (corte,) + p_pais, "escalar",
                         [f"inativo = última compra antes de {corte} (data de referência {referencia} − {c.dias_inatividade} dias)"] + ([f"país: {pais_db}"] if pais_db else []))
    if m == "variacao_faturamento":
        bi, bf = (d.isoformat() for d in c.comparar_com.limites(referencia, minimo))
        crit = [f"período atual: {per.descricao()} ({ini} a {fim})", f"período base: {c.comparar_com.descricao()} ({bi} a {bf})"] + ([f"país: {pais_db}"] if pais_db else [])
        return Compilado("SELECT SUM(CASE WHEN data BETWEEN ? AND ? THEN valor END) AS atual, SUM(CASE WHEN data BETWEEN ? AND ? THEN valor END) AS base "
                         f"FROM vendas WHERE (data BETWEEN ? AND ? OR data BETWEEN ? AND ?){filtro_pais}", (ini, fim, bi, bf, ini, fim, bi, bf) + p_pais, "variacao", crit)
    raise ValueError(f"metrica sem compilador: {m}")


# ---- execucao somente leitura ----
_PERMITIDOS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def conectar_somente_leitura(caminho) -> sqlite3.Connection:
    """Duas travas: mode=ro (arquivo) e authorizer (nega qualquer acao que nao seja SELECT/READ/FUNCTION)."""
    con = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)
    con.execute("PRAGMA query_only = ON")
    con.set_authorizer(lambda acao, *_: sqlite3.SQLITE_OK if acao in _PERMITIDOS else sqlite3.SQLITE_DENY)
    con.row_factory = sqlite3.Row
    return con


def executar(con: sqlite3.Connection, comp: Compilado) -> dict:
    linhas = [dict(r) for r in con.execute(comp.sql, comp.params).fetchall()]
    if comp.forma == "tabela":
        return {"linhas": linhas}
    if comp.forma == "variacao":
        a, b = linhas[0]["atual"], linhas[0]["base"]
        return {"atual": a, "base": b, "valor": None if not b or a is None else (a - b) / b * 100.0}
    return {"valor": linhas[0]["valor"]}
