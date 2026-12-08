"""E60: analise exploratoria do Online Retail II (qualidade dos dados). Saida: reports/E60_eda.json"""
import json, pathlib, sqlite3

ROOT = pathlib.Path(__file__).resolve().parent.parent
con = sqlite3.connect(f"file:{ROOT/'data/retail.db'}?mode=ro", uri=True)
q = lambda s: con.execute(s).fetchall()
one = lambda s: con.execute(s).fetchone()[0]
r = {}
r["linhas"] = one("SELECT COUNT(*) FROM linhas"); r["por_aba"] = dict(q("SELECT aba, COUNT(*) FROM linhas GROUP BY aba"))
r["periodo"] = q("SELECT MIN(data_hora), MAX(data_hora) FROM linhas")[0]
r["sem_cliente_id"] = {"linhas": one("SELECT COUNT(*) FROM linhas WHERE cliente_id IS NULL")}
r["sem_cliente_id"]["pct"] = round(100 * r["sem_cliente_id"]["linhas"] / r["linhas"], 1)
r["cancelamentos_fatura_C"] = one("SELECT COUNT(*) FROM linhas WHERE invoice LIKE 'C%'")
r["quantidade_negativa_sem_C"] = one("SELECT COUNT(*) FROM linhas WHERE quantidade < 0 AND invoice NOT LIKE 'C%'")
r["preco_zero_ou_negativo"] = one("SELECT COUNT(*) FROM linhas WHERE preco <= 0")
r["codigos_nao_produto"] = {"linhas": one("SELECT COUNT(*) FROM linhas WHERE stockcode NOT GLOB '[0-9]*'"),
    "exemplos": [x[0] for x in q("SELECT stockcode FROM linhas WHERE stockcode NOT GLOB '[0-9]*' GROUP BY stockcode ORDER BY COUNT(*) DESC LIMIT 12")]}
r["duplicatas_exatas_linhas_extras"] = one("SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT invoice, stockcode, descricao, quantidade, data_hora, preco, cliente_id, pais FROM linhas)) FROM linhas")
r["vendas_validas"] = {"linhas": one("SELECT COUNT(*) FROM vendas"), "faturas": one("SELECT COUNT(DISTINCT invoice) FROM vendas"),
    "clientes": one("SELECT COUNT(*) FROM clientes"), "faturamento_total": round(one("SELECT SUM(valor) FROM vendas"), 2),
    "faturamento_sem_cliente_id": round(one("SELECT SUM(valor) FROM vendas WHERE cliente_id IS NULL"), 2)}
r["devolucoes_valor"] = round(one("SELECT SUM(valor) FROM devolucoes"), 2)
r["faturamento_por_ano"] = {a: round(v, 2) for a, v in q("SELECT substr(data,1,4), SUM(valor) FROM vendas GROUP BY 1")}
r["faturamento_por_mes"] = {a: round(v, 2) for a, v in q("SELECT substr(data,1,7), SUM(valor) FROM vendas GROUP BY 1")}
r["paises_top5_faturamento"] = [(p, round(v)) for p, v in q("SELECT pais, SUM(valor) v FROM vendas GROUP BY pais ORDER BY v DESC LIMIT 5")]
r["clientes_com_mais_de_um_pais"] = one("SELECT COUNT(*) FROM (SELECT cliente_id FROM linhas WHERE cliente_id IS NOT NULL GROUP BY cliente_id HAVING COUNT(DISTINCT pais) > 1)")
r["data_referencia"] = one("SELECT MAX(data) FROM vendas")
r["sobreposicao_abas_linhas_com_mesma_data"] = one("SELECT COUNT(*) FROM (SELECT 1 FROM linhas GROUP BY invoice, stockcode, quantidade, data_hora, preco, cliente_id HAVING COUNT(DISTINCT aba) > 1)")
json.dump(r, open(ROOT/"reports/E60_eda.json", "w"), indent=2, ensure_ascii=False); print(json.dumps(r, indent=1, ensure_ascii=False))
