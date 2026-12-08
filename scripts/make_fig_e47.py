"""E47: variantes de LoRA (so atencao, DoRA) x padrao r=16. Tabela P2_E47 + figura F28. Numeros lidos dos relatorios (padrao r=16 = E40/E41)."""
import csv, json, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = pathlib.Path(__file__).resolve().parent.parent / "reports"; T = R / "tabelas"
def ev(tag):
    r = {}
    for suf, k in (("", "orig"), ("_validacao", "val"), ("_parafrase", "par")):
        d = json.load(open(R / f"E22_resultados_hf_qwen3_06b_lora_{tag}{suf}.json", encoding="utf8"))
        d = d.get("so_llm", d); r[k] = d
    return r
def acerto(d):
    v = d.get("veredictos", d.get("so_llm", {}).get("veredictos", {})); return v.get("correto", 0)
V = {"padrao (r=16, atenção+MLP)": ("", None, 1.67, "~2.000"), "só atenção (q,k,v,o)": ("rv_atencao", "E42_treino_rv_atencao", 0.764, 2090), "DoRA (atenção+MLP)": ("rv_dora", "E42_treino_rv_dora", 1.721, 4486)}
# valores do padrao vem do E40 (arquivo sem tag); demais dos arquivos rv_*
def pega(tag):
    out = {}
    for suf, k in (("", "orig"), ("_validacao", "val"), ("_parafrase", "par")):
        f = R / (f"E22_resultados_hf_qwen3_06b_lora{('_'+tag) if tag else ''}{suf}.json")
        d = json.load(open(f, encoding="utf8")); 
        m = d["modos"]["so_llm"]; out[k] = (m["veredictos"].get("correto", 0), d["n_respondiveis"])
    return out
E41 = {"": ("21/25", "0/80"), "rv_atencao": ("21/25", "2/80"), "rv_dora": ("21/25", "0/80")}
linhas = []; dados = {}
for nome, (tag, _, pct, seg) in V.items():
    try: p = pega(tag)
    except Exception as e: print("erro", nome, e); continue
    dados[nome] = p
    linhas.append([nome, f"{pct:.2f}%".replace(".", ","), str(seg), *[f"{p[k][0]}/{p[k][1]}" for k in ("val", "par", "orig")], *E41[tag]])
cab = ["Variante", "Parâmetros treináveis", "Treino (s)", "Validação (24)", "Paráfrase (20)", "Original (36)", "Impróprias recusadas (E41)", "Respondíveis recusadas (E41)"]
with open(T / "P2_E47_variantes_lora.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";"); w.writerow(cab); w.writerows(linhas)
md = ["**Tabela E47 – Variantes de LoRA no Qwen3-0.6B (1 época, semente 0, 1100 exemplos)**", "", "| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)] + ["| " + " | ".join(l) + " |" for l in linhas]
md += ["", "*Acertos em perguntas respondíveis (so_llm). Três conjuntos do mesmo autor, n pequeno; uma semente; diferenças de 1 pergunta não são distinguíveis de ruído (ver E43).*"]
(T / "P2_E47_variantes_lora.md").write_text("\n".join(md) + "\n", encoding="utf8")
fig, ax = plt.subplots(figsize=(8, 4)); nomes = list(dados); w = .26; cores = {"val": "#4c78a8", "par": "#f58518", "orig": "#54a24b"}; rot = {"val": "validação", "par": "paráfrase", "orig": "original"}
for j, k in enumerate(("val", "par", "orig")):
    xs = [i + (j - 1) * w for i in range(len(nomes))]; ys = [dados[n][k][0] / dados[n][k][1] * 100 for n in nomes]
    ax.bar(xs, ys, w, color=cores[k], label=rot[k])
    for x, y, n in zip(xs, ys, nomes): ax.text(x, y + .4, f"{dados[n][k][0]}/{dados[n][k][1]}", ha="center", fontsize=7)
ax.set_xticks(range(len(nomes))); ax.set_xticklabels([n.replace(" (", "\n(") for n in nomes], fontsize=8); ax.set_ylim(80, 103); ax.set_ylabel("acerto nas respondíveis (%)"); ax.legend(fontsize=8, loc="lower right")
ax.set_title("F28 – Variantes de LoRA: quase iguais (eixo começa em 80%; n por conjunto 20–36)", fontsize=9.5); fig.tight_layout(); fig.savefig(R / "figs" / "F28_variantes_lora.png", dpi=140)
print("\n".join(" | ".join(l) for l in linhas))
