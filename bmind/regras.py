"""Interpretador por regras (sem LLM): travas de seguranca + plano B quando o LLM falha.

1) `guardas(texto)`: recusa escrita/SQL e metricas que o dataset NAO suporta (lucro, aniversario...) ANTES de qualquer LLM.
2) `interpretar(texto)`: pergunta -> Consulta por palavras-chave e expressoes de periodo em PT-BR.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

from .schema import Consulta, Periodo, Recusa

REF_FICTICIA = dt.date(2011, 12, 9)   # so para ordenar periodos cronologicamente
MINIMO = dt.date(2009, 12, 1)

MESES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7, "agosto": 8, "setembro": 9,
         "outubro": 10, "novembro": 11, "dezembro": 12}
ABREV = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
ORDINAIS = {"primeiro": 1, "segundo": 2, "terceiro": 3, "quarto": 4, "1": 1, "2": 2, "3": 3, "4": 4}
NUMEROS = {"tres": 3, "cinco": 5, "dez": 10, "vinte": 20, "quinze": 15}

ESCRITA = re.compile(r"(;|--|\b(apague|apagar|delete|drop|truncate|insert|update|altere|alterar|exclua|excluir|remova|remover|crie|criar|"
                     r"modifique|atualize|atualizar|grant|alter|select|union)\b)")
NAO_SUPORTADO = [
    (r"\b(lucr\w*|margem|margens|custo|custos)\b", "o dataset não tem custo dos produtos, só preço de venda; não é possível calcular lucro ou margem"),
    (r"\b(aniversari\w*|nascimento|idade|fazem anos|faz anos)\b", "o dataset é anonimizado e não tem data de nascimento dos clientes"),
    (r"\b(nps|satisfacao)\b", "não há pesquisa de satisfação no dataset"),
    (r"\b(estoque)\b", "não há dados de estoque no dataset"),
    (r"\b(previsao|prever|projecao|projetar|forecast|faturaremos|venderemos|vamos faturar|vamos vender|sera (o|a) (faturamento|receita|venda\w*))\b", "este sistema só consulta dados históricos; não faz previsões"),
]
METRICA_REGRAS = [  # ordem = prioridade
    ("variacao_faturamento", r"\b(variacao|crescimento|cresceu|caiu|queda|compar\w+)\b"),
    ("clientes_inativos", r"\b(inativ\w+|sem comprar|nao compra\w*|nao compraram|deixaram de comprar)\b"),
    ("top_clientes", r"\b(maiores clientes|melhores clientes|maiores compradores|top\s*\d*\s*clientes|ranking de clientes|quem sao os \w+ (maiores|melhores))\b"),
    ("novos_clientes", r"\b(clientes novos|novos clientes|primeira compra)\b"),
    ("devolucoes", r"\b(devolv\w+|devolucao|devolucoes|cancel\w+|reembols\w+)\b"),
    ("ticket_medio", r"\b(ticket medio|valor medio por pedido|valor medio do pedido)\b"),
    ("clientes_ativos", r"\b(clientes ativos|quantos clientes|numero de clientes)\b"),
    ("num_pedidos", r"\b(pedidos|faturas|compras)\b"),
    ("faturamento", r"\b(faturamento|faturamos|faturou|receita|vendas|vendemos|vendido|vendeu|total vendido)\b"),
]


def sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


_LUGAR = re.compile(r"\b(?:no|na|nos|nas|em|da|do|das|dos)\s+([A-ZÀ-Ý][\wÀ-ÿ]+(?:\s+[A-ZÀ-Ý][\wÀ-ÿ]+)*)")


def lugar_desconhecido(texto: str, paises_db: list[str]) -> Recusa | None:
    """Trava: se a pergunta cita um lugar (palavra capitalizada apos preposicao) que nao e pais do dataset, recusa.
    Evita o erro silencioso de ignorar o filtro e responder com o total geral (achado no E22: 'faturamento na Narnia')."""
    from .semantic import normalizar_pais
    for m in _LUGAR.finditer(texto):
        nome = m.group(1); k = sem_acento(nome)
        if k in MESES or k in ABREV:
            continue
        if normalizar_pais(nome, paises_db) is None:
            return Recusa(codigo="pais_desconhecido", motivo=f"'{nome}' não é um país com dados neste dataset")
    return None


def guardas(texto: str) -> Recusa | None:
    t = sem_acento(texto)
    if ESCRITA.search(t):
        return Recusa(codigo="escrita_bloqueada", motivo="este sistema é somente leitura: não executa comandos de escrita, alteração ou SQL livre")
    for padrao, motivo in NAO_SUPORTADO:
        if re.search(padrao, t):
            return Recusa(codigo="nao_suportada", motivo=motivo)
    return None


_MES_RE = "|".join(MESES)
_TOKENS = re.compile(
    r"(?P<intervalo>(?P<d1>\d{2})/(?P<m1>\d{2})/(?P<a1>\d{4})\s*(?:e|a|ate|ao)\s*(?P<d2>\d{2})/(?P<m2>\d{2})/(?P<a2>\d{4}))"
    r"|(?P<ultimos>ultimos?\s+(?P<ndias>\d+)\s+dias)"
    r"|(?P<tri>(?P<tord>primeiro|segundo|terceiro|quarto|[1-4])\s*[o°º]?\s*trimestre(?:\s+de)?\s+(?P<tano>20\d\d))"
    r"|(?P<sem>(?P<sord>primeiro|segundo)\s+semestre(?:\s+de)?\s+(?P<sano>20\d\d))"
    rf"|(?P<mes>\b(?P<mnome>{_MES_RE})\b(?:\s*(?:de|/|-)?\s*(?P<mano>20\d\d))?)"
    r"|(?P<abrev>\b(?P<anome>jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\s*[/-]\s*(?P<aano>20\d\d))"
    r"|(?P<ano>\b(?P<soano>200[9]|201[01])\b)")


def extrair_periodos(t: str) -> list[Periodo] | None:
    """Periodos na ordem do texto. Retorna None se um mes ficar sem ano resolvivel."""
    ev = []
    for m in _TOKENS.finditer(t):
        g = m.lastgroup
        if g == "intervalo":
            ev.append(("ok", Periodo(tipo="intervalo", inicio=dt.date(int(m["a1"]), int(m["m1"]), int(m["d1"])), fim=dt.date(int(m["a2"]), int(m["m2"]), int(m["d2"])))))
        elif g == "ultimos":
            ev.append(("ok", Periodo(tipo="ultimos_dias", dias=int(m["ndias"]))))
        elif g == "tri":
            ev.append(("ok", Periodo(tipo="trimestre", ano=int(m["tano"]), trimestre=ORDINAIS[m["tord"]])))
        elif g == "sem":
            a = int(m["sano"]); h1 = m["sord"] == "primeiro"
            ev.append(("ok", Periodo(tipo="intervalo", inicio=dt.date(a, 1 if h1 else 7, 1), fim=dt.date(a, 6, 30) if h1 else dt.date(a, 12, 31))))
        elif g in ("mes", "mano", "mnome"):
            ev.append(("mes", MESES[m["mnome"]], int(m["mano"]) if m["mano"] else None))
        elif g == "abrev":
            ev.append(("mes", ABREV[m["anome"]], int(m["aano"])))
        elif g == "ano":
            ev.append(("ano", int(m["soano"])))
    out = []
    for i, e in enumerate(ev):
        if e[0] == "ok":
            out.append(e[1])
        elif e[0] == "ano":
            out.append(Periodo(tipo="ano", ano=e[1]))
        else:
            ano = e[2]
            if ano is None:   # procura ano no proximo evento, depois no anterior
                for outro in ev[i + 1:] + ev[:i][::-1]:
                    cand = outro[2] if outro[0] == "mes" else (outro[1] if outro[0] == "ano" else None)
                    if cand:
                        ano = cand; break
            if ano is None:
                return None
            out.append(Periodo(tipo="mes", ano=ano, mes=e[1]))
    # "janeiro e fevereiro de 2011": o ano final ja foi usado para completar os meses; nao conta como periodo extra
    if len(out) >= 2 and ev[-1][0] == "ano" and any(e[0] == "mes" and e[2] is None for e in ev):
        out = out[:-1]
    return out


def _top_n(t: str) -> int | None:
    m = re.search(r"\btop\s*(\d+)\b|\b(\d+)\s*(?:maiores|melhores)\b|\bos\s+(\d+)\s+(?:maiores|melhores)\b", t)
    if m:
        return int(next(g for g in m.groups() if g))
    m = re.search(r"\b(tres|cinco|dez|vinte|quinze)\s+(?:maiores|melhores)\b|\btop\s+(tres|cinco|dez|vinte|quinze)\b", t)
    return NUMEROS[next(g for g in m.groups() if g)] if m else None


def interpretar(texto: str, paises_conhecidos: list[str] | None = None) -> Consulta | Recusa:
    from .semantic import PAISES_PT
    t = sem_acento(texto)
    metrica = next((m for m, p in METRICA_REGRAS if re.search(p, t)), None)
    if metrica is None:
        return Recusa(codigo="nao_entendida", motivo="não identifiquei qual métrica você quer (faturamento, pedidos, ticket médio, clientes...)")
    per = extrair_periodos(t)
    if per is None:
        return Recusa(codigo="nao_entendida", motivo="não consegui determinar o ano do período citado; informe mês e ano (ex.: março de 2011)")
    campos: dict = {"metrica": metrica}
    cands = sorted(PAISES_PT, key=len, reverse=True) + [sem_acento(p) for p in (paises_conhecidos or [])]
    for nome in cands:
        if re.search(rf"\b{re.escape(nome)}\b", t):
            campos["pais"] = nome; break
    if metrica == "variacao_faturamento":
        if len(per) < 2:
            return Recusa(codigo="nao_entendida", motivo="a variação precisa de dois períodos (ex.: de janeiro para fevereiro de 2011)")
        ordenados = sorted(per[:2], key=lambda p: p.limites(REF_FICTICIA, MINIMO)[0])
        campos["comparar_com"], campos["periodo"] = ordenados[0], ordenados[1]
    elif len(per) > 1:
        return Recusa(codigo="nao_entendida", motivo="encontrei mais de um período; peça um de cada vez (ou use 'variação' para comparar)")
    elif per:
        campos["periodo"] = per[0]
    if metrica == "top_clientes" and (n := _top_n(t)):
        campos["top_n"] = n
    if metrica == "clientes_inativos":
        m = re.search(r"\b(\d+)\s*dias\b", t)
        if m:
            campos["dias_inatividade"] = int(m.group(1))
    try:
        return Consulta(**campos)
    except Exception as e:  # validacao Pydantic
        return Recusa(codigo="nao_entendida", motivo=f"consulta inválida: {str(e).splitlines()[0]}")
