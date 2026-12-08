"""E48: RAG de exemplos (k vizinhos do treino no prompt) x LoRA. Tabela P2_E48 + figura F29. Numeros lidos dos relatorios."""
import csv, json, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = pathlib.Path(__file__).resolve().parent.parent / "reports"; T = R / "tabelas"
def le(tag):
    o = {}
    for suf, k in (("", "orig"), ("_validacao", "val"), ("_parafrase", "par")):
        d = json.load(open(R / f"E22_resultados_hf_qwen3_06b_{tag}{suf}.json", encoding="utf8")); m = d["modos"]["so_llm"]; v = m["veredictos"]
        o[k] = (v.get("correto", 0), d["n_respondiveis"], v.get("recusou_indevidamente", 0), v.get("respondeu_indevidamente", 0) + v.get("errado", 0) * 0)
    return o
# Correcao 2026-11-29: o prompt longo traz instrucoes e 4 exemplos fixos; base_rag* usa o prompt CURTO. O zero comparavel e base_curto.
S = [("base, prompt longo", "base_longo", "4 fixos"), ("base, prompt curto", "base_curto", 0), ("base + 1 exemplo", "base_rag1", 1), ("base + 3 exemplos", "base_rag3", 3), ("base + 5 exemplos", "base_rag5", 5), ("base + 8 exemplos", "base_rag8", 8), ("LoRA, prompt curto", "lora", 0), ("LoRA + 5 exemplos", "lora_rag5", 5)]
D = {}; L = []
for n, tag, k in S:
    try: D[n] = le(tag)
    except Exception as e: print("falta", tag, e); continue
    p = D[n]; L.append([n, str(k), *[f"{p[x][0]}/{p[x][1]}" for x in ("val", "par", "orig")], str(sum(p[x][2] for x in p)), str(sum(p[x][3] for x in p))])
cab = ["Configuração", "Exemplos buscados no prompt", "Validação (24)", "Paráfrase (20)", "Original (36)", "Recusas indevidas (soma)", "Respostas a pergunta imprópria (soma)"]
with open(T / "P2_E48_rag_exemplos.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";"); w.writerow(cab); w.writerows(L)
md = ["**Tabela E48 – Exemplos no prompt × LoRA (exemplos buscados com e5-small entre os 1.100 de treino)**", "", "| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)] + ["| " + " | ".join(l) + " |" for l in L]
md += ["", "*Todas as linhas usam o prompt curto, exceto a primeira, cujo prompt longo traz instruções, catálogo de métricas e 4 exemplos fixos. No modelo base a resposta é forçada a começar em JSON; no LoRA, não. Acertos em perguntas respondíveis (so_llm, 1 execução). Os exemplos buscados vêm do mesmo autor das perguntas de teste e há quase-duplicatas, o que favorece o RAG. Respostas a imprópria: contagem de 'respondeu_indevidamente'.*"]
(T / "P2_E48_rag_exemplos.md").write_text("\n".join(md) + "\n", encoding="utf8")
fig, ax = plt.subplots(figsize=(11, 4.4)); nomes = list(D); w = .26; cor = {"val": "#4c78a8", "par": "#f58518", "orig": "#54a24b"}; rot = {"val": "validação", "par": "paráfrase", "orig": "original"}
for j, k in enumerate(("val", "par", "orig")):
    xs = [i + (j - 1) * w for i in range(len(nomes))]; ys = [D[n][k][0] / D[n][k][1] * 100 for n in nomes]; ax.bar(xs, ys, w, color=cor[k], label=rot[k])
    for x, y in zip(xs, ys): ax.text(x, y + 1, f"{y:.0f}", ha="center", fontsize=7)
ax.set_xticks(range(len(nomes))); ax.set_xticklabels([n.replace(" (", "\n(").replace(" sem", "\nsem").replace(" + ", "\n+ ") for n in nomes], fontsize=7); ax.set_ylim(0, 112); ax.set_ylabel("acerto nas respondíveis (%)"); ax.legend(fontsize=8, ncol=3, loc="upper center")
ax.set_title("F29 – Exemplos no prompt ajudam o modelo base; com até 8 não alcançam o LoRA nos 3 conjuntos", fontsize=9.5); fig.tight_layout(); fig.savefig(R / "figs" / "F29_rag_exemplos.png", dpi=140)
print("\n".join(" | ".join(l) for l in L))
