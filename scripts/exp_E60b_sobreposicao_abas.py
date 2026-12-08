"""E60b: as duas abas do xlsx se sobrepoem? Mede a sobreposicao e o efeito no faturamento. Saida: reports/E60b_sobreposicao_abas.json"""
import json, pathlib, sqlite3
ROOT = pathlib.Path(__file__).resolve().parent.parent
con = sqlite3.connect(f"file:{ROOT/'data/retail.db'}?mode=ro", uri=True)
one = lambda s, *p: con.execute(s, p).fetchone()[0]
a1, a2 = "Year 2009-2010", "Year 2010-2011"
r = {"aba1_intervalo": con.execute("SELECT MIN(data_hora), MAX(data_hora) FROM linhas WHERE aba=?", (a1,)).fetchone(),
     "aba2_intervalo": con.execute("SELECT MIN(data_hora), MAX(data_hora) FROM linhas WHERE aba=?", (a2,)).fetchone()}
fim1 = r["aba1_intervalo"][1]
r["aba2_linhas_ate_fim_da_aba1"] = one("SELECT COUNT(*) FROM linhas WHERE aba=? AND data_hora <= ?", a2, fim1)
r["aba1_linhas_desde_inicio_da_aba2"] = one("SELECT COUNT(*) FROM linhas WHERE aba=? AND data_hora >= ?", a1, r["aba2_intervalo"][0])
# linhas da aba 2 na janela que tem correspondente EXATO (mesmos 8 campos) na aba 1
r["aba2_na_janela_com_igual_na_aba1"] = one("""SELECT COUNT(*) FROM linhas b WHERE b.aba=? AND b.data_hora <= ? AND EXISTS (
    SELECT 1 FROM linhas a WHERE a.aba=? AND a.invoice=b.invoice AND a.stockcode=b.stockcode AND a.quantidade=b.quantidade AND a.data_hora=b.data_hora
      AND a.preco=b.preco AND IFNULL(a.cliente_id,-1)=IFNULL(b.cliente_id,-1))""", a2, fim1, a1)
VALIDA = "invoice NOT LIKE 'C%' AND quantidade > 0 AND preco > 0 AND stockcode GLOB '[0-9]*'"
r["faturamento_dobrado_na_janela"] = round(one(f"SELECT SUM(quantidade*preco) FROM linhas WHERE aba=? AND data_hora <= ? AND {VALIDA}", a2, fim1), 2)
r["faturamento_dez_2010_sem_correcao"] = round(one(f"SELECT SUM(quantidade*preco) FROM linhas WHERE date(data_hora) BETWEEN '2010-12-01' AND '2010-12-31' AND {VALIDA}"), 2)
r["faturamento_dez_2010_corrigido"] = round(one("SELECT SUM(valor) FROM vendas WHERE data BETWEEN '2010-12-01' AND '2010-12-31'"), 2)
r["faturamento_total_sem_correcao"] = round(one(f"SELECT SUM(quantidade*preco) FROM linhas WHERE {VALIDA}"), 2)
r["faturamento_total_corrigido"] = round(one("SELECT SUM(valor) FROM vendas"), 2)
r["pct_do_total_dobrado"] = round(100 * r["faturamento_dobrado_na_janela"] / r["faturamento_total_sem_correcao"], 2)
json.dump(r, open(ROOT/"reports/E60b_sobreposicao_abas.json", "w"), indent=2); print(json.dumps(r, indent=1))
