"""Material do artigo para os dados do P2: tabelas (CSV + markdown) e figuras F20-F23, so com dados reais.
Fontes: data/retail.db (UCI Online Retail II, CC BY 4.0), data/lora/treino.jsonl e val_interna.jsonl (sinteticos), reports/raw/E22_*.jsonl (conjuntos de avaliacao).
Saidas: reports/tabelas/P2_*.csv e P2_*.md, reports/figs/F20..F23, reports/P2_tabelas_dados.json"""
import collections, csv, glob, json, pathlib, re, sqlite3
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent
T = ROOT / "reports" / "tabelas"; T.mkdir(exist_ok=True); FG = ROOT / "reports" / "figs"; FG.mkdir(exist_ok=True)
con = sqlite3.connect(f"file:{ROOT/'data'/'retail.db'}?mode=ro", uri=True)
q = lambda s, *a: con.execute(s, a).fetchall()
n_ = lambda x: f"{x:,.0f}".replace(",", ".")
nf = lambda x, d=2: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tabela(nome, titulo, cab, linhas, nota=""):
    linhas = [[re.sub(r'(\d)\.(\d+)%', lambda m: m.group(1) + ',' + m.group(2) + '%', str(c)) for c in l] for l in linhas]  # decimal com virgula
    with open(T / f"{nome}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(cab); w.writerows(linhas)
    md = [f"**{titulo}**", "", "| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)] + ["| " + " | ".join(str(c) for c in l) + " |" for l in linhas]
    if nota: md += ["", f"*{nota}*"]
    (T / f"{nome}.md").write_text("\n".join(md) + "\n", encoding="utf8")


# ---------- 1. resumo ----------
tot = q("SELECT COUNT(*), COUNT(DISTINCT invoice), COUNT(DISTINCT stockcode), COUNT(DISTINCT cliente_id), COUNT(DISTINCT pais), MIN(data_hora), MAX(data_hora) FROM linhas_unicas")[0]
bruto = q("SELECT COUNT(*) FROM linhas")[0][0]
sem_cli = q("SELECT COUNT(*) FROM linhas_unicas WHERE cliente_id IS NULL")[0][0]
canc = q("SELECT COUNT(*) FROM linhas_unicas WHERE invoice LIKE 'C%'")[0][0]
v = q("SELECT COUNT(*), COUNT(DISTINCT invoice), SUM(valor), COUNT(DISTINCT cliente_id) FROM vendas")[0]
dv = q("SELECT COUNT(*), COUNT(DISTINCT invoice), SUM(valor) FROM devolucoes")[0]
outras = tot[0] - v[0] - dv[0]
resumo = [["Linhas no arquivo original (duas abas)", n_(bruto)], ["Linhas após remover a sobreposição entre abas", n_(tot[0])], ["Faturas distintas", n_(tot[1])], ["Produtos (StockCode) distintos", n_(tot[2])],
          ["Clientes distintos (com identificação)", n_(tot[3])], ["Países", n_(tot[4])], ["Período", f"{tot[5][:10]} a {tot[6][:10]}"], ["Linhas sem identificação de cliente", f"{n_(sem_cli)} ({sem_cli/tot[0]*100:.1f}%)"],
          ["Linhas de cancelamento (fatura iniciada por C)", f"{n_(canc)} ({canc/tot[0]*100:.1f}%)"], ["Linhas de venda (view `vendas`)", f"{n_(v[0])} ({v[0]/tot[0]*100:.1f}%)"],
          ["Faturamento de vendas (£)", nf(v[2], 0)], ["Pedidos de venda", n_(v[1])], ["Linhas de devolução (view `devolucoes`)", n_(dv[0])], ["Valor devolvido (£)", nf(dv[2], 0)],
          ["Linhas fora de venda e devolução (taxas, ajustes, preço zero etc.)", f"{n_(outras)} ({outras/tot[0]*100:.1f}%)"]]
tabela("P2_01_resumo", "Tabela P2-1 – UCI Online Retail II: resumo do conjunto usado no P2", ["Medida", "Valor"], resumo, "Fonte: data/retail.db. Licença CC BY 4.0 (Chen, 2012).")
# ---------- 2. paises ----------
fat_tot = v[2]
pa = q("SELECT pais, SUM(valor), COUNT(DISTINCT invoice), COUNT(DISTINCT cliente_id) FROM vendas GROUP BY pais ORDER BY 2 DESC")
linhas = [[p, nf(f, 0), n_(o), n_(c), f"{f/fat_tot*100:.1f}%"] for p, f, o, c in pa[:10]]
resto = sum(x[1] for x in pa[10:]); linhas.append([f"Outros {len(pa)-10} países", nf(resto, 0), n_(sum(x[2] for x in pa[10:])), "–", f"{resto/fat_tot*100:.1f}%"])
tabela("P2_02_paises", "Tabela P2-2 – Faturamento por país (10 maiores)", ["País", "Faturamento (£)", "Pedidos", "Clientes", "% do total"], linhas, "Pedidos e clientes de países diferentes podem se repetir fora dos 10 primeiros; a linha 'Outros' soma só pedidos.")
# ---------- 3. mensal ----------
me = q("SELECT substr(data,1,7) m, SUM(valor), COUNT(DISTINCT invoice), COUNT(DISTINCT cliente_id) FROM vendas GROUP BY m ORDER BY m")
tabela("P2_03_mensal", "Tabela P2-3 – Série mensal de vendas", ["Mês", "Faturamento (£)", "Pedidos", "Clientes ativos", "Ticket médio (£)"], [[m, nf(f, 0), n_(o), n_(c), nf(f / o)] for m, f, o, c in me],
       "Dezembro de 2011 tem só 9 dias de dados (até 2011-12-09).")
fig, ax = plt.subplots(figsize=(9, 4.2)); xs = range(len(me))
ax.bar(xs, [r[1] / 1e3 for r in me], color="#4c78a8", label="faturamento (£ mil)"); ax.set_xticks(list(xs)[::2]); ax.set_xticklabels([r[0] for r in me][::2], rotation=60, fontsize=7)
ax.set_ylabel("faturamento (£ mil)"); ax2 = ax.twinx(); ax2.plot(xs, [r[2] for r in me], color="#e45756", marker="o", ms=3, label="pedidos"); ax2.set_ylabel("pedidos")
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels(); ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
ax.annotate("dez/2011: só 9 dias", xy=(len(me) - 1, me[-1][1] / 1e3), xytext=(len(me) - 9, max(r[1] for r in me) / 1e3 * .6), fontsize=7, arrowprops=dict(arrowstyle="->"))
ax.set_title("F20 – Faturamento e pedidos por mês | UCI Online Retail II (CC BY 4.0)", fontsize=10); fig.tight_layout(); fig.savefig(FG / "F20_serie_mensal.png", dpi=140); plt.close(fig)
# ---------- 4. distribuicoes ----------
ped = np.array([r[0] for r in q("SELECT SUM(valor) FROM vendas GROUP BY invoice")]); itens = np.array([r[0] for r in q("SELECT COUNT(*) FROM vendas GROUP BY invoice")])
qlin = np.array([r[0] for r in q("SELECT quantidade FROM vendas")]); plin = np.array([r[0] for r in q("SELECT preco FROM vendas")])
def quant(a): return [nf(float(np.percentile(a, p)), 2) for p in (0, 25, 50, 75, 95, 99, 100)] + [nf(float(a.mean()), 2)]
tabela("P2_04_distribuicoes", "Tabela P2-4 – Distribuição de valores (somente vendas)", ["Variável", "mín", "p25", "mediana", "p75", "p95", "p99", "máx", "média"],
       [["Valor do pedido (£)"] + quant(ped), ["Itens por pedido"] + quant(itens), ["Quantidade por linha"] + quant(qlin), ["Preço unitário (£)"] + quant(plin)], "A média do valor do pedido fica bem acima da mediana: poucos pedidos muito grandes.")
fig, ax = plt.subplots(figsize=(7.5, 4)); ax.hist(np.log10(ped), bins=60, color="#4c78a8"); ax.axvline(np.log10(np.median(ped)), color="#e45756", ls="--", label=f"mediana £ {nf(float(np.median(ped)),0)}")
ax.axvline(np.log10(ped.mean()), color="#54a24b", ls="--", label=f"média £ {nf(float(ped.mean()),0)}")
ax.set_xticks([0, 1, 2, 3, 4, 5]); ax.set_xticklabels(["1", "10", "100", "1 mil", "10 mil", "100 mil"]); ax.set_xlabel("valor do pedido em £ (escala log)"); ax.set_ylabel("pedidos"); ax.legend(fontsize=8)
ax.set_title("F21 – Distribuição do valor dos pedidos (n=%s)" % n_(len(ped)), fontsize=10); fig.tight_layout(); fig.savefig(FG / "F21_valor_pedido.png", dpi=140); plt.close(fig)
# ---------- 5. produtos e clientes ----------
pr = q("SELECT l.stockcode, MIN(l.descricao), SUM(v.valor), SUM(v.quantidade) FROM vendas v JOIN linhas_unicas l ON l.id=v.id GROUP BY l.stockcode ORDER BY 3 DESC LIMIT 10")
tabela("P2_05_produtos", "Tabela P2-5 – 10 produtos de maior faturamento", ["StockCode", "Descrição", "Faturamento (£)", "Unidades"], [[a, b, nf(c, 0), n_(d)] for a, b, c, d in pr])
cl = np.array(sorted([r[0] for r in q("SELECT SUM(valor) FROM vendas WHERE cliente_id IS NOT NULL GROUP BY cliente_id")], reverse=True)); cs = np.cumsum(cl) / cl.sum()
sem = q("SELECT SUM(valor) FROM vendas WHERE cliente_id IS NULL")[0][0]
conc = [[f"Top {p}% dos clientes", f"{cs[int(len(cl)*p/100)-1]*100:.1f}%"] for p in (1, 5, 10, 20)]
tabela("P2_06_concentracao_clientes", "Tabela P2-6 – Concentração do faturamento entre clientes identificados", ["Grupo", "% do faturamento dos identificados"], conc + [["Faturamento sem identificação de cliente (£)", f"{nf(sem,0)} ({sem/fat_tot*100:.1f}% do total)"]])
fig, ax = plt.subplots(figsize=(6, 4.2)); ax.plot(np.arange(1, len(cl) + 1) / len(cl) * 100, cs * 100, color="#4c78a8"); ax.plot([0, 100], [0, 100], "--", color="#999")
ax.set_xlabel("% dos clientes (do maior para o menor)"); ax.set_ylabel("% acumulado do faturamento"); ax.set_title("F22 – Concentração do faturamento (clientes identificados, n=%s)" % n_(len(cl)), fontsize=9.5)
ax.annotate(f"10% dos clientes → {cs[int(len(cl)*.1)-1]*100:.0f}%", xy=(10, cs[int(len(cl) * .1) - 1] * 100), xytext=(30, 55), arrowprops=dict(arrowstyle="->"), fontsize=8); fig.tight_layout(); fig.savefig(FG / "F22_concentracao_clientes.png", dpi=140); plt.close(fig)
# ---------- 6. amostra ----------
am = q("SELECT invoice, stockcode, descricao, quantidade, data_hora, preco, pais FROM linhas_unicas WHERE id IN (SELECT id FROM linhas_unicas ORDER BY (id * 2654435761) % 1000003 LIMIT 8) ORDER BY id")
tabela("P2_07_amostra", "Tabela P2-7 – Amostra de 8 linhas reais (selecionadas por função determinística do rowid, não à mão)", ["Fatura", "StockCode", "Descrição", "Qtde", "Data/hora", "Preço (£)", "País"], [list(map(str, r)) for r in am], "Cliente omitido por brevidade.")
# ---------- 7. dados sinteticos do LoRA ----------
tr = [json.loads(l) for l in open(ROOT / "data/lora/treino.jsonl", encoding="utf8")]; vi = [json.loads(l) for l in open(ROOT / "data/lora/val_interna.jsonl", encoding="utf8")]
def metr(d):
    try: return json.loads(d["resposta"]).get("metrica")
    except Exception: return "(json inválido)"
cg = collections.Counter(d["gerador"] for d in tr); cm = collections.Counter(metr(d) for d in tr)
nomes = {"gen_fat": "faturamento", "gen_ped": "pedidos", "gen_tkt": "ticket médio", "gen_ativ": "clientes ativos", "gen_novos": "novos clientes", "gen_top": "top clientes", "gen_var": "variação", "gen_inat": "inativos", "gen_dev": "devoluções", "gen_rec": "recusas (não suportada)"}
tabela("P2_08_treino_familias", "Tabela P2-8 – Dados SINTÉTICOS de treino do LoRA por família de template", ["Família", "Tipo de consulta", "Exemplos", "%", "Palavras por pergunta (mediana)"],
       [[g, nomes.get(g, g), c, f"{c/len(tr)*100:.1f}%", int(np.median([len(d["pergunta"].split()) for d in tr if d["gerador"] == g]))] for g, c in cg.most_common()], f"Total: {len(tr)} exemplos de treino + {len(vi)} de validação interna. Gerados por templates (lora_dados.py); 30 perguntas idênticas às de avaliação foram descartadas.")
ex = []
for g in cg: d = next(d for d in tr if d["gerador"] == g); ex.append([nomes.get(g, g), d["pergunta"], d["resposta"]])
tabela("P2_09_treino_exemplos", "Tabela P2-9 – Um exemplo de treino por família (sintético)", ["Família", "Pergunta", "Resposta esperada (JSON)"], ex)
# ---------- 8. conjuntos de avaliacao ----------
comp = []
for rot, pad in (("original", "E22_hf_qwen3_06b_lora_so_llm.jsonl"), ("validação", "E22_hf_qwen3_06b_lora_validacao_so_llm.jsonl"), ("paráfrase", "E22_hf_qwen3_06b_lora_parafrase_so_llm.jsonl")):
    f = ROOT / "reports" / "raw" / pad
    if not f.exists(): continue
    L = [json.loads(l) for l in open(f, encoding="utf8")]; c = collections.Counter(l["tipo"] for l in L)
    comp.append([rot, len(L), len(L) - c.get("recusa", 0), c.get("recusa", 0)])
tabela("P2_10_avaliacao_composicao", "Tabela P2-10 – Composição dos três conjuntos de avaliação (escritos à mão)", ["Conjunto", "Perguntas", "Respondíveis", "Impróprias (devem ser recusadas)"], comp,
       "Os três conjuntos vêm do mesmo autor; validação e paráfrase derivam das mesmas respostas esperadas do original (não são independentes).")
fig, ax = plt.subplots(figsize=(8, 4)); ordem = [g for g, _ in cg.most_common()]
ax.barh([nomes.get(g, g) for g in ordem][::-1], [cg[g] for g in ordem][::-1], color=["#e45756" if g in ("gen_var", "gen_dev", "gen_inat") else "#4c78a8" for g in ordem][::-1])
for i, g in enumerate(ordem[::-1]): ax.text(cg[g] + 3, i, str(cg[g]), va="center", fontsize=8)
ax.set_xlabel("exemplos de treino (sintéticos)"); ax.set_title("F23 – Composição do treino do LoRA (vermelho: famílias retiradas no E43/E44)", fontsize=9.5); fig.tight_layout(); fig.savefig(FG / "F23_composicao_treino.png", dpi=140); plt.close(fig)
json.dump({"resumo": resumo, "n_treino": len(tr), "familias": dict(cg), "metricas": dict(cm), "avaliacao": comp}, open(ROOT / "reports" / "P2_tabelas_dados.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
print("ok", len(glob.glob(str(T / "P2_*.csv"))), "tabelas")
