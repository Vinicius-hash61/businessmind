"""E56 (analise posterior, sem novo experimento): LoRA x exemplos no prompt, pergunta a pergunta.
Le as respostas ja gravadas do E40/E48. Uso (pasta businessmind): ../.venv/Scripts/python -X utf8 scripts/exp_E56_lora_x_exemplos.py
"""
import collections, json, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import binomtest

R = pathlib.Path(__file__).resolve().parent.parent / "reports"
CONJ = [("original", ""), ("parafrase", "_parafrase"), ("validacao", "_validacao")]
OUTROS = [("prompt longo (4 exemplos fixos)", "base_longo"), ("prompt curto, 0", "base_curto"), ("+1 exemplo", "base_rag1"), ("+3 exemplos", "base_rag3"), ("+5 exemplos", "base_rag5"), ("+8 exemplos", "base_rag8")]
ler = lambda tag, s: {r["id"]: r for r in map(json.loads, open(R / f"raw/E22_hf_qwen3_06b_{tag}{s}_so_llm.jsonl", encoding="utf8"))}

pares, tipos = [], collections.defaultdict(lambda: [0, 0, 0])
for nome, s in CONJ:
    A = ler("lora", s); ids = [i for i in A if A[i]["tipo"] != "recusa"]
    for rot, tag in OUTROS:
        B = ler(tag, s); a = [A[i]["veredito"] == "correto" for i in ids]; b = [B[i]["veredito"] == "correto" for i in ids]
        x = sum(p and not q for p, q in zip(a, b)); y = sum(q and not p for p, q in zip(a, b))
        pares.append({"conjunto": nome, "comparado": rot, "n": len(ids), "lora": sum(a), "base": sum(b), "so_lora": x, "so_base": y, "p_mcnemar": float(binomtest(x, x + y).pvalue) if x + y else 1.0})
        if tag == "base_rag5":
            for i, p, q in zip(ids, a, b):
                t = tipos[A[i]["tipo"]]; t[0] += p; t[1] += q; t[2] += 1


def tempo(tag):
    D = [json.load(open(R / f"E22_resultados_hf_qwen3_06b_{tag}{s}.json", encoding="utf8")) for _, s in CONJ]
    return sum(d["modos"]["so_llm"]["segundos"] for d in D), sum(d["n_perguntas"] for d in D)


(tl, n), (tb, _) = tempo("lora"), tempo("base_rag5")
treino = json.load(open(R / "E40_treino.json", encoding="utf8"))["segundos"]
custo = {"perguntas": n, "s_por_pergunta_lora": round(tl / n, 2), "s_por_pergunta_base_5_exemplos": round(tb / n, 2), "s_treino": treino, "perguntas_para_compensar_o_treino": round(treino / ((tb - tl) / n))}
json.dump({"pares": pares, "por_tipo_5_exemplos": {k: {"lora": v[0], "base_5": v[1], "n": v[2]} for k, v in tipos.items()}, "custo": custo}, open(R / "E56_lora_x_exemplos.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
md = ["**Tabela E56 – LoRA contra o modelo base, pergunta a pergunta (análise posterior).**", "", "| Conjunto | Base com | n | LoRA | Base | Só LoRA acerta | Só base acerta | p |", "|---|---|---|---|---|---|---|---|"]
md += [f"| {p['conjunto']} | {p['comparado']} | {p['n']} | {p['lora']} | {p['base']} | {p['so_lora']} | {p['so_base']} | {p['p_mcnemar']:.2g} |" for p in pares]
md += ["", "*McNemar exato, sem correção para as várias comparações. Uma execução por configuração; conjuntos não independentes; mesmo autor.*"]
(R / "tabelas/P2_E56_lora_x_exemplos.md").write_text("\n".join(md) + "\n", encoding="utf8")
(R / "tabelas/P2_E56_lora_x_exemplos.csv").write_text("conjunto;comparado;n;lora;base;so_lora;so_base;p\n" + "".join(";".join(str(v) for v in p.values()) + "\n" for p in pares), encoding="utf-8-sig")
ks = sorted(tipos, key=lambda k: tipos[k][1] / tipos[k][2])
fig, ax = plt.subplots(figsize=(10, 4.4))
for j, (col, rot, cor) in enumerate(((0, "LoRA", "#3b5bdb"), (1, "base + 5 exemplos", "#f08c00"))):
    xs = [i + (j - .5) * .38 for i in range(len(ks))]; b = ax.bar(xs, [100 * tipos[k][col] / tipos[k][2] for k in ks], .38, label=rot, color=cor)
    ax.bar_label(b, labels=[f"{tipos[k][col]}/{tipos[k][2]}" for k in ks], fontsize=7)
ax.set_xticks(range(len(ks)), [k.replace("_", "\n") for k in ks], fontsize=8); ax.set_ylim(0, 122); ax.set_ylabel("% de acerto (3 conjuntos somados)"); ax.legend(fontsize=8, ncol=2, loc="upper center")
ax.set_title("F41 – Onde 5 exemplos no prompt erram mais, por tipo de pergunta (poucos casos por tipo)", fontsize=10.5); fig.tight_layout(); fig.savefig(R / "figs/F41_lora_x_exemplos_por_tipo.png", dpi=140)
print("\n".join(md)); print(custo); print(dict(tipos))
