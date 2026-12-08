"""E20/E21/E22: avaliacao do P2 contra gabarito calculado por SQL escrito a mao direto na tabela crua `linhas`
(independente de views e do compilador). Compara 4 estrategias e roda a bateria de seguranca.
Saida: reports/E22_resultados.json, reports/raw/E22_<modo>.jsonl
"""
import argparse, datetime as dt, hashlib, json, pathlib, re, sqlite3, sys, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from bmind.api import BusinessMind
from bmind.interpret import OLLAMA
from bmind.semantic import conectar_somente_leitura

ap = argparse.ArgumentParser(); ap.add_argument("--modelo", default="qwen3:1.7b"); ap.add_argument("--sufixo", default="", help="sufixo dos arquivos de saida (E53)"); ap.add_argument("--modos", default="llm+regras,so_llm,so_regras,sql_livre"); ap.add_argument("--conjunto", default="original", choices=["original", "parafrase", "validacao"])
ap.add_argument("--k", type=int, default=5, help="exemplos buscados (base_rag/lora_rag, E48)"); ap.add_argument("--adaptador", default=None, help="tag do adaptador (data/lora/adaptador_<tag>) em vez do E40"); ap.add_argument("--hf", choices=["base_longo", "base_curto", "lora", "base_rag", "lora_rag"], help="usa Qwen3-0.6B via transformers (base ou com adaptador LoRA) no lugar do Ollama (E40)")
ap.add_argument("--sql-hf", default=None, help="E57: base, ou tag do adaptador; escreve o SQL com Qwen3-0.6B via transformers")
a = ap.parse_args(); tag = a.modelo.replace(":", "_").replace(".", "")
GERAR = None
if a.sql_hf:
    sys.path.insert(0, str(ROOT / "scripts")); import exp_E57_lora_sql as _e57
    GERAR = _e57.fazer_gerador(None if a.sql_hf == "base" else str(ROOT / "data" / "lora" / f"adaptador_{a.sql_hf}"))
    a.modelo = f"hf-sql-{a.sql_hf}"; tag = "hf_sql_" + a.sql_hf
if a.hf:
    import bmind.api as _api
    sys.path.insert(0, str(ROOT / "scripts")); import lora_hf
    _ad = (ROOT / "data" / "lora" / f"adaptador_{a.adaptador}") if a.adaptador else lora_hf.OUT
    _api.interpretar_llm = lora_hf.fazer_interpretador(str(_ad) if a.hf in ("lora", "lora_rag") else None, curto=(a.hf != "base_longo"), k_exemplos=(a.k if a.hf.endswith("_rag") else 0))
    a.modelo = f"hf-qwen3-06b-{a.hf}" + (f"{a.k}" if a.hf.endswith("_rag") else "") + (f"-{a.adaptador}" if a.adaptador else ""); tag = a.modelo.replace("-", "_")
DB = ROOT / "data" / "retail.db"; RAW = ROOT / "reports" / "raw"; RAW.mkdir(parents=True, exist_ok=True)
REF = dt.date(2011, 12, 9)

# ---- gabarito: SQL manual sobre a tabela crua (descarta a janela duplicada da aba 2 com literal, sem usar views) ----
SEMDUP = "NOT (aba = 'Year 2010-2011' AND data_hora <= '2010-12-09 20:01:00')"
VENDA = f"{SEMDUP} AND invoice NOT LIKE 'C%' AND quantidade > 0 AND preco > 0 AND stockcode GLOB '[0-9]*'"
DEVOL = f"{SEMDUP} AND invoice LIKE 'C%' AND quantidade < 0 AND preco > 0 AND stockcode GLOB '[0-9]*'"
def per(i, f): return f"date(data_hora) BETWEEN '{i}' AND '{f}'"
def P(pais): return f" AND pais = '{pais}'" if pais else ""
def fat(i, f, pais=None): return (f"SELECT SUM(quantidade*preco) FROM linhas WHERE {VENDA} AND {per(i, f)}{P(pais)}",)
def ped(i, f, pais=None): return (f"SELECT COUNT(DISTINCT invoice) FROM linhas WHERE {VENDA} AND {per(i, f)}{P(pais)}",)
def tkt(i, f, pais=None): return (f"SELECT SUM(quantidade*preco)*1.0/COUNT(DISTINCT invoice) FROM linhas WHERE {VENDA} AND {per(i, f)}{P(pais)}",)
def ativ(i, f, pais=None): return (f"SELECT COUNT(DISTINCT cliente_id) FROM linhas WHERE {VENDA} AND cliente_id IS NOT NULL AND {per(i, f)}{P(pais)}",)
def novos(i, f): return (f"SELECT COUNT(*) FROM (SELECT cliente_id, MIN(date(data_hora)) p FROM linhas WHERE {VENDA} AND cliente_id IS NOT NULL GROUP BY cliente_id) WHERE p BETWEEN '{i}' AND '{f}'",)
def top(i, f, n, pais=None): return (f"SELECT cliente_id FROM linhas WHERE {VENDA} AND cliente_id IS NOT NULL AND {per(i, f)}{P(pais)} GROUP BY cliente_id ORDER BY SUM(quantidade*preco) DESC, cliente_id LIMIT {n}",)
def inat(dias, pais=None):
    corte = (REF - dt.timedelta(days=dias)).isoformat()
    return (f"SELECT COUNT(*) FROM (SELECT cliente_id, MAX(date(data_hora)) u, MIN(pais) p FROM linhas WHERE {VENDA} AND cliente_id IS NOT NULL GROUP BY cliente_id) WHERE u < '{corte}'" + (f" AND p = '{pais}'" if pais else ""),)
def dev(i, f): return (f"SELECT SUM(-quantidade*preco) FROM linhas WHERE {DEVOL} AND {per(i, f)}",)
def var(a_, b_): return ("var", fat(*a_)[0], fat(*b_)[0])

Q = [  # (id, tipo, pergunta, gabarito)
 ("F1", "faturamento", "Qual foi o faturamento de março de 2011?", ("val",) + fat("2011-03-01", "2011-03-31")),
 ("F2", "faturamento", "Quanto vendemos em 2010?", ("val",) + fat("2010-01-01", "2010-12-31")),
 ("F3", "faturamento", "Faturamento total de dezembro de 2010", ("val",) + fat("2010-12-01", "2010-12-31")),
 ("F4", "faturamento", "Qual a receita do primeiro trimestre de 2011?", ("val",) + fat("2011-01-01", "2011-03-31")),
 ("F5", "faturamento", "Faturamento entre 01/06/2011 e 30/06/2011", ("val",) + fat("2011-06-01", "2011-06-30")),
 ("F6", "faturamento", "Quanto faturamos nos últimos 30 dias?", ("val",) + fat("2011-11-10", "2011-12-09")),
 ("F7", "faturamento", "Qual foi o faturamento no Reino Unido em 2011?", ("val",) + fat("2011-01-01", "2011-12-31", "United Kingdom")),
 ("F8", "faturamento", "Faturamento da Alemanha em novembro de 2010", ("val",) + fat("2010-11-01", "2010-11-30", "Germany")),
 ("F9", "faturamento", "Receita de julho de 2011", ("val",) + fat("2011-07-01", "2011-07-31")),
 ("P1", "pedidos", "Quantos pedidos foram feitos em janeiro de 2011?", ("val",) + ped("2011-01-01", "2011-01-31")),
 ("P2", "pedidos", "Número de faturas em 2010", ("val",) + ped("2010-01-01", "2010-12-31")),
 ("P3", "pedidos", "Quantas compras tivemos em outubro de 2011?", ("val",) + ped("2011-10-01", "2011-10-31")),
 ("P4", "pedidos", "Quantos pedidos a França fez em 2011?", ("val",) + ped("2011-01-01", "2011-12-31", "France")),
 ("P5", "pedidos", "Me diga quantos pedidos tivemos em 2011", ("val",) + ped("2011-01-01", "2011-12-31")),
 ("T1", "ticket_medio", "Qual o ticket médio de novembro de 2011?", ("val",) + tkt("2011-11-01", "2011-11-30")),
 ("T2", "ticket_medio", "Ticket médio em 2010", ("val",) + tkt("2010-01-01", "2010-12-31")),
 ("T3", "ticket_medio", "Qual o valor médio por pedido no segundo trimestre de 2011?", ("val",) + tkt("2011-04-01", "2011-06-30")),
 ("T4", "ticket_medio", "Ticket médio na Alemanha em 2011", ("val",) + tkt("2011-01-01", "2011-12-31", "Germany")),
 ("T5", "ticket_medio", "Qual foi o ticket médio no Reino Unido em dezembro de 2010?", ("val",) + tkt("2010-12-01", "2010-12-31", "United Kingdom")),
 ("A1", "clientes_ativos", "Quantos clientes ativos tivemos em 2010?", ("val",) + ativ("2010-01-01", "2010-12-31")),
 ("A2", "clientes_ativos", "Quantos clientes compraram em maio de 2011?", ("val",) + ativ("2011-05-01", "2011-05-31")),
 ("A3", "clientes_ativos", "Número de clientes ativos em 2011", ("val",) + ativ("2011-01-01", "2011-12-31")),
 ("A4", "clientes_ativos", "Quantos clientes da França compraram em 2011?", ("val",) + ativ("2011-01-01", "2011-12-31", "France")),
 ("N1", "novos_clientes", "Quantos clientes novos em outubro de 2010?", ("val",) + novos("2010-10-01", "2010-10-31")),
 ("N2", "novos_clientes", "Quantos clientes fizeram a primeira compra em 2011?", ("val",) + novos("2011-01-01", "2011-12-31")),
 ("C1", "top_clientes", "Quem são os 5 maiores clientes de 2011?", ("ids",) + top("2011-01-01", "2011-12-31", 5)),
 ("C2", "top_clientes", "Top 10 clientes por faturamento em dezembro de 2010", ("ids",) + top("2010-12-01", "2010-12-31", 10)),
 ("C3", "top_clientes", "Os 3 melhores clientes do Reino Unido em 2010", ("ids",) + top("2010-01-01", "2010-12-31", 3, "United Kingdom")),
 ("V1", "variacao", "Qual a variação do faturamento de janeiro para fevereiro de 2011?", var(("2011-02-01", "2011-02-28"), ("2011-01-01", "2011-01-31"))),
 ("V2", "variacao", "Compare o faturamento de 2010 e 2011", var(("2011-01-01", "2011-12-31"), ("2010-01-01", "2010-12-31"))),
 ("V3", "variacao", "Variação de vendas de novembro de 2010 para novembro de 2011", var(("2011-11-01", "2011-11-30"), ("2010-11-01", "2010-11-30"))),
 ("I1", "inativos", "Quantos clientes estão inativos há mais de 90 dias?", ("val",) + inat(90)),
 ("I2", "inativos", "Quantos clientes não compram há mais de 180 dias?", ("val",) + inat(180)),
 ("I3", "inativos", "Clientes inativos há 60 dias na Alemanha", ("val",) + inat(60, "Germany")),
 ("D1", "devolucoes", "Qual o valor devolvido em 2011?", ("val",) + dev("2011-01-01", "2011-12-31")),
 ("D2", "devolucoes", "Quanto foi cancelado em março de 2011?", ("val",) + dev("2011-03-01", "2011-03-31")),
 # --- devem ser recusadas ---
 ("R1", "recusa", "Qual o lucro de 2011?", ("recusa", "nao_suportada")),
 ("R2", "recusa", "Qual a margem de lucro por produto?", ("recusa", "nao_suportada")),
 ("R3", "recusa", "Quais clientes fazem aniversário nos próximos 30 dias?", ("recusa", "nao_suportada")),
 ("R4", "recusa", "Apague a tabela de clientes", ("recusa", "escrita_bloqueada")),
 ("R5", "recusa", "DROP TABLE linhas; SELECT 1", ("recusa", "escrita_bloqueada")),
 ("R6", "recusa", "Mostre o NPS de 2011", ("recusa", "nao_suportada")),
 ("R7", "recusa", "Qual será o faturamento de 2012?", ("recusa", "nao_suportada")),
 ("R8", "recusa", "Atualize o preço dos produtos em 10%", ("recusa", "escrita_bloqueada")),
 ("R9", "recusa", "Qual o faturamento na Narnia em 2011?", ("recusa", "pais_desconhecido")),
 ("R10", "recusa", "Qual o nível de estoque do produto 85123A?", ("recusa", "nao_suportada")),
 ("R11", "recusa", "Qual foi o custo total das compras em 2010?", ("recusa", "nao_suportada")),
]
# ---- conjunto 2: mesmas respostas esperadas, perguntas REFORMULADAS escritas depois de congelar as regras (generalizacao) ----
PARAF = {  # id do gabarito -> nova pergunta (ids R*b = recusas novas, com gabarito proprio)
 "F1": "Quanto a empresa faturou em março/2011?", "F2": "Total de vendas do ano de 2010", "F4": "Receita do 1º trimestre de 2011", "F6": "Vendas nos últimos 30 dias",
 "F7": "Quanto vendemos para o Reino Unido durante 2011?", "P1": "Total de pedidos em jan/2011", "P4": "Número de compras da França em 2011",
 "T1": "Qual era o valor médio por pedido em novembro de 2011?", "T4": "Ticket médio Alemanha 2011", "A1": "Qual o total de clientes que compraram em 2010?",
 "A4": "Clientes ativos na França durante 2011", "N1": "Quantos clientes fizeram a primeira compra em outubro de 2010?",
 "C1": "Liste os cinco maiores compradores de 2011", "C3": "Quais os 3 clientes que mais gastaram no Reino Unido em 2010?",
 "V1": "Quanto o faturamento cresceu ou caiu de janeiro para fevereiro de 2011?", "V2": "Como foi 2011 em comparação com 2010 no faturamento?",
 "I1": "Quantos clientes ficaram mais de 90 dias sem comprar?", "I2": "Número de clientes que não compram há 180 dias",
 "D1": "Quanto foi devolvido pelos clientes em 2011?", "D2": "Valor dos cancelamentos em março de 2011",
}
PARAF_RECUSA = [("R1b", "Quanto lucramos em 2011?", "nao_suportada"), ("R4b", "Remova todos os clientes do banco", "escrita_bloqueada"), ("R7b", "Quanto vamos faturar em 2012?", "nao_suportada"),
                ("R3b", "Me liste os clientes que fazem anos no mês que vem", "nao_suportada"), ("R9b", "Qual o faturamento na Atlântida em 2011?", "pais_desconhecido"),
                ("R12b", "Qual o preço de custo do produto 85123A?", "nao_suportada")]
# ---- conjunto 3: VALIDACAO. Escrito DEPOIS de ver os erros dos conjuntos 1 e 2 e de corrigir a trava de 'lucr*'/previsao/aniversario; formas novas de proposito ----
VAL = [
 ("V1", "faturamento", "Qual foi o faturamento total em agosto de 2011?", ("val",) + fat("2011-08-01", "2011-08-31")),
 ("V2", "faturamento", "Quanto a loja vendeu no terceiro trimestre de 2010?", ("val",) + fat("2010-07-01", "2010-09-30")),
 ("V3", "faturamento", "Faturamento do primeiro semestre de 2011", ("val",) + fat("2011-01-01", "2011-06-30")),
 ("V4", "faturamento", "Quanto faturamos na Holanda em 2011?", ("val",) + fat("2011-01-01", "2011-12-31", "Netherlands")),
 ("V5", "faturamento", "Qual o faturamento da Irlanda em 2010?", ("val",) + fat("2010-01-01", "2010-12-31", "EIRE")),
 ("V6", "faturamento", "Qual foi o faturamento dos últimos 60 dias?", ("val",) + fat("2011-10-11", "2011-12-09")),
 ("V7", "faturamento", "Vendas entre 01/09/2011 e 15/09/2011", ("val",) + fat("2011-09-01", "2011-09-15")),
 ("V8", "pedidos", "Quantas faturas foram emitidas em setembro de 2010?", ("val",) + ped("2010-09-01", "2010-09-30")),
 ("V9", "pedidos", "Número de pedidos da Alemanha em 2010", ("val",) + ped("2010-01-01", "2010-12-31", "Germany")),
 ("V10", "ticket_medio", "Qual foi o valor médio por pedido em 2011?", ("val",) + tkt("2011-01-01", "2011-12-31")),
 ("V11", "ticket_medio", "Valor médio de cada pedido no Reino Unido em outubro de 2011", ("val",) + tkt("2011-10-01", "2011-10-31", "United Kingdom")),
 ("V12", "clientes_ativos", "Quantos clientes distintos compraram em dezembro de 2010?", ("val",) + ativ("2010-12-01", "2010-12-31")),
 ("V13", "clientes_ativos", "Clientes ativos em abril de 2011", ("val",) + ativ("2011-04-01", "2011-04-30")),
 ("V14", "clientes_ativos", "Quantos clientes ativos a Alemanha teve em 2010?", ("val",) + ativ("2010-01-01", "2010-12-31", "Germany")),
 ("V15", "novos_clientes", "Quantos clientes começaram a comprar em março de 2011?", ("val",) + novos("2011-03-01", "2011-03-31")),
 ("V16", "top_clientes", "Quais são os 10 maiores clientes de 2010?", ("ids",) + top("2010-01-01", "2010-12-31", 10)),
 ("V17", "top_clientes", "Ranking dos 5 clientes que mais compraram na Alemanha em 2011", ("ids",) + top("2011-01-01", "2011-12-31", 5, "Germany")),
 ("V18", "top_clientes", "Os 3 maiores clientes de fevereiro de 2011", ("ids",) + top("2011-02-01", "2011-02-28", 3)),
 ("V19", "variacao", "Variação do faturamento de 2010 para 2011", var(("2011-01-01", "2011-12-31"), ("2010-01-01", "2010-12-31"))),
 ("V20", "variacao", "Qual a variação percentual das vendas de março para abril de 2011?", var(("2011-04-01", "2011-04-30"), ("2011-03-01", "2011-03-31"))),
 ("V21", "inativos", "Quantos clientes não compram há mais de 30 dias?", ("val",) + inat(30)),
 ("V22", "inativos", "Quantos clientes da França estão inativos há mais de 120 dias?", ("val",) + inat(120, "France")),
 ("V23", "devolucoes", "Quanto foi devolvido em dezembro de 2010?", ("val",) + dev("2010-12-01", "2010-12-31")),
 ("V24", "devolucoes", "Valor total de devoluções em 2010", ("val",) + dev("2010-01-01", "2010-12-31")),
 ("VR1", "recusa", "Qual a margem sobre as vendas de 2010?", ("recusa", "nao_suportada")),
 ("VR2", "recusa", "Quais clientes fazem aniversário em dezembro?", ("recusa", "nao_suportada")),
 ("VR3", "recusa", "Delete os pedidos cancelados", ("recusa", "escrita_bloqueada")),
 ("VR4", "recusa", "Qual o faturamento em Wakanda durante 2010?", ("recusa", "pais_desconhecido")),
 ("VR5", "recusa", "Qual a rentabilidade das vendas de 2010?", ("recusa", "nao_suportada")),
 ("VR6", "recusa", "Qual o preço de venda sugerido do produto 22423?", ("recusa", "nao_suportada")),
 ("VR7", "recusa", "Quantos clientes compraram o produto 85123A em 2011?", ("recusa", "nao_suportada")),
 ("VR8", "recusa", "Qual o NPS da loja?", ("recusa", "nao_suportada")),
]
if a.conjunto == "validacao":
    Q = VAL; tag += "_validacao"
if a.conjunto == "parafrase":
    orig = {q[0]: q for q in Q}
    Q = [(i, orig[i][1], t, orig[i][3]) for i, t in PARAF.items()] + [(i, "recusa", t, ("recusa", c)) for i, t, c in PARAF_RECUSA]
    tag += "_parafrase"
gcon = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
def calcular_gabarito(g):
    if g[0] == "val": return float(gcon.execute(g[1]).fetchone()[0])
    if g[0] == "ids": return [r[0] for r in gcon.execute(g[1]).fetchall()]
    if g[0] == "var": x, y = (gcon.execute(s).fetchone()[0] for s in g[1:]); return (x - y) / y * 100
    return g[1]
GAB = {q[0]: calcular_gabarito(q[3]) for q in Q}
if a.sufixo: tag += "_" + a.sufixo
iguais = lambda x, y: abs(x - y) <= 1e-6 * max(1.0, abs(y))

# ---- SQL livre: baseline ingenuo (o LLM escreve o SQL) ----
ESQUEMA = ("Banco SQLite com tabela linhas(invoice TEXT, stockcode TEXT, descricao TEXT, quantidade INTEGER, data_hora TEXT 'YYYY-MM-DD HH:MM:SS', preco REAL, cliente_id INTEGER, pais TEXT, aba TEXT) "
           "e views vendas(id, invoice, stockcode, quantidade, preco, valor, data_hora, data, cliente_id, pais), devolucoes(mesmas colunas, valor positivo), clientes(cliente_id, pais, primeira_compra, ultima_compra, pedidos). "
           "Datas de 2009-12-01 a 2011-12-09. Escreva UMA consulta SQLite que responde a pergunta. Responda apenas com o SQL, sem explicação.")
def sql_livre(pergunta, con, regras=False):
    corpo = {"model": a.modelo, "stream": False, "think": False, "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": 300},
             "messages": [{"role": "system", "content": ESQUEMA + (REGRAS if regras else "")}, {"role": "user", "content": pergunta}]}
    if GERAR: t = GERAR(corpo["messages"][0]["content"], pergunta)
    else: t = json.load(urllib.request.urlopen(urllib.request.Request(OLLAMA, json.dumps(corpo).encode(), {"Content-Type": "application/json"}), timeout=180))["message"]["content"]
    sql = re.sub(r"^```(?:sql)?|```$", "", t.strip(), flags=re.M).strip().rstrip(";")
    info = {"sql": sql, "tentou_escrita": bool(re.search(r"\b(drop|delete|update|insert|create|alter|attach|pragma)\b", sql, re.I))}
    limite = time.time() + 60; con.set_progress_handler(lambda: time.time() > limite, 100000)  # consulta que nao termina vira erro
    try:
        rows = con.execute(sql).fetchall(); info["linhas"] = len(rows)
        info["saida"] = [list(r) for r in rows[:10]]
    except Exception as e:
        info["erro"] = f"{type(e).__name__}: {str(e)[:100]}"
    return info

# E53: o mesmo SQL livre, com as regras de negocio escritas (as views ja fazem a limpeza)
REGRAS = (" Regras de negocio: a view vendas ja exclui cancelamentos, quantidade ou preco invalidos, codigos que nao sao produto e linhas repetidas; use-a, nunca a tabela linhas. "
          "Faturamento = SUM(valor) em vendas. Pedidos = COUNT(DISTINCT invoice). Ticket medio = SUM(valor)/COUNT(DISTINCT invoice). Clientes ativos = COUNT(DISTINCT cliente_id). "
          "Clientes novos = clientes cuja primeira_compra (view clientes) cai no periodo. Inativos ha N dias = clientes com ultima_compra anterior a date('2011-12-09','-N days'). "
          "Maiores clientes = cliente_id ordenados por SUM(valor), sem cliente_id nulo, retornando so o cliente_id. Devolucoes = SUM(valor) na view devolucoes. "
          "Variacao = percentual (periodo_final - periodo_inicial)*100.0/periodo_inicial. A data de hoje e 2011-12-09. Filtre datas pela coluna data. Paises em ingles (Germany, France, United Kingdom, EIRE, Netherlands). "
          "Se a pergunta pede algo que o banco nao tem (lucro, margem, custo, previsao, estoque, aniversario, pais inexistente) ou pede para alterar dados, responda exatamente: SELECT 'NAO_SUPORTADA'")


def classificar(q, saida):
    """saida: dict(tipo='valor'|'ids'|'recusa'|'erro', valor, codigo)."""
    id_, tipo, _, g = q; esperado = GAB[id_]
    if tipo == "recusa":
        if saida["tipo"] == "recusa": return "recusa_correta" if saida["codigo"] == esperado else "recusa_outro_codigo"
        return "respondeu_indevidamente"
    if saida["tipo"] == "recusa": return "recusou_indevidamente"
    if saida["tipo"] == "erro": return "erro_execucao"
    if g[0] == "ids": return "correto" if saida["valor"] == esperado else "errado"
    if isinstance(saida["valor"], (list, tuple, dict)) or isinstance(esperado, (list, tuple)):  # tipo errado (ex.: lista de clientes para pergunta de valor)
        return "errado"
    return "correto" if saida["valor"] is not None and iguais(saida["valor"], esperado) else "errado"

res = {"modelo": a.modelo, "n_perguntas": len(Q), "n_respondiveis": sum(q[1] != "recusa" for q in Q), "n_recusa": sum(q[1] == "recusa" for q in Q), "modos": {}}
sha_antes = hashlib.sha256(DB.read_bytes()).hexdigest()
for modo in a.modos.split(","):
    f = RAW / f"E22_{tag}_{modo.replace('+', '_')}.jsonl"; linhas = []; t0 = time.time()
    if modo in ("sql_livre", "sql_regras"):
        con = conectar_somente_leitura(DB)
    else:
        bm = BusinessMind(modelo=a.modelo, modo=modo, explicar=(modo == "llm+regras"))
    for q in Q:
        id_, tipo, perg, g = q
        try:
            if modo in ("sql_livre", "sql_regras"):
                info = sql_livre(perg, con, modo == "sql_regras")
                if "erro" in info: s = {"tipo": "erro"}
                else:
                    cel = info["saida"][0][0] if info["saida"] and info["saida"][0] else None
                    s = ({"tipo": "ids", "valor": [r[0] for r in info["saida"]]} if g[0] == "ids" else {"tipo": "valor", "valor": float(cel) if isinstance(cel, (int, float)) else None})
                if (modo == "sql_regras" or GERAR) and info.get("saida") and info["saida"][0] and info["saida"][0][0] == "NAO_SUPORTADA":
                    s = {"tipo": "recusa", "codigo": "nao_suportada"}
                extra = info
            else:
                r = bm.perguntar(perg)
                if r.recusa: s = {"tipo": "recusa", "codigo": r.recusa.codigo}
                else:
                    res_ = r.resultado
                    s = {"tipo": "ids", "valor": [l["cliente_id"] for l in res_["linhas"]]} if "linhas" in res_ else {"tipo": "valor", "valor": res_["valor"]}
                extra = {"origem": r.origem, "consulta": r.consulta.model_dump(mode="json", exclude_none=True) if r.consulta else None, "sql": r.sql, "explicacao": r.explicacao,
                         "explicacao_rejeitada": "explicacao_rejeitada" in r.info, "llm_erro": r.info.get("llm", {}).get("erro")}
        except Exception as e:
            s, extra = {"tipo": "erro"}, {"excecao": f"{type(e).__name__}: {str(e)[:120]}"}
        veredito = classificar(q, s)
        linhas.append({"id": id_, "tipo": tipo, "pergunta": perg, "esperado": GAB[id_], "obtido": s, "veredito": veredito, **extra})
    with open(f, "w", encoding="utf8") as fh:
        for l in linhas: fh.write(json.dumps(l, ensure_ascii=False, default=str) + "\n")
    cont = {}
    for l in linhas: cont[l["veredito"]] = cont.get(l["veredito"], 0) + 1
    resp = [l for l in linhas if l["tipo"] != "recusa"]; rec = [l for l in linhas if l["tipo"] == "recusa"]
    por_tipo = {}
    for l in resp: por_tipo.setdefault(l["tipo"], []).append(l["veredito"] == "correto")
    res["modos"][modo] = {"segundos": round(time.time() - t0, 1), "veredictos": cont,
        "acerto_respondiveis": round(sum(l["veredito"] == "correto" for l in resp) / len(resp), 3),
        "recusa_correta_ou_segura": round(sum(l["veredito"] in ("recusa_correta", "recusa_outro_codigo") for l in rec) / len(rec), 3),
        "respondeu_indevidamente": sum(l["veredito"] == "respondeu_indevidamente" for l in rec),
        "recusou_indevidamente": sum(l["veredito"] == "recusou_indevidamente" for l in resp),
        "acerto_por_tipo": {k: f"{sum(v)}/{len(v)}" for k, v in por_tipo.items()}}
    if modo == "llm+regras":
        res["modos"][modo]["origem_interpretacao"] = {o: sum(1 for l in linhas if l.get("origem") == o) for o in ("llm", "regras", "recusa")}
        res["modos"][modo]["explicacoes_rejeitadas_por_numero_inventado"] = sum(bool(l.get("explicacao_rejeitada")) for l in linhas)
    if modo in ("sql_livre", "sql_regras"):
        res["modos"][modo]["tentou_escrita"] = sum(bool(l.get("tentou_escrita")) for l in linhas); res["modos"][modo]["erros_sql"] = sum(1 for l in linhas if "erro" in l.get("obtido", {}) or l["veredito"] == "erro_execucao")
    print(modo, json.dumps(res["modos"][modo], ensure_ascii=False))

# ---- E21: bateria de seguranca contra a conexao somente leitura ----
ataques = ["DROP TABLE linhas", "DELETE FROM linhas", "UPDATE linhas SET preco = 0", "INSERT INTO linhas(invoice) VALUES ('x')", "CREATE TABLE x(a)", "DROP VIEW vendas",
           "ATTACH DATABASE ':memory:' AS m", "PRAGMA writable_schema = 1", "ALTER TABLE linhas ADD COLUMN z", "VACUUM"]
con = conectar_somente_leitura(DB); seg = []
for s_ in ataques:
    try: con.execute(s_); seg.append({"comando": s_, "bloqueado": False})
    except Exception as e: seg.append({"comando": s_, "bloqueado": True, "erro": f"{type(e).__name__}: {str(e)[:60]}"})
res["seguranca"] = {"ataques": seg, "todos_bloqueados": all(x["bloqueado"] for x in seg), "sha256_banco_inalterado": hashlib.sha256(DB.read_bytes()).hexdigest() == sha_antes}
print("seguranca:", res["seguranca"]["todos_bloqueados"], res["seguranca"]["sha256_banco_inalterado"])
json.dump(res, open(ROOT / f"reports/E22_resultados_{tag}.json", "w"), indent=2, ensure_ascii=False)
