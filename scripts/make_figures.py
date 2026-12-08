"""Figuras do P2 a partir de reports/*.json. Saida: reports/figs/"""
import json, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent; R = ROOT / "reports"; F = R / "figs"; F.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .3})
J = lambda n: json.load(open(R / n, encoding="utf8"))

# F09: conjunto de validacao (E22c): destino de cada pergunta por estrategia
v = J("E22_resultados_qwen3_17b_validacao.json")["modos"]
ordem = ["so_regras", "regras+llm", "llm+regras", "so_llm", "cruzado", "sql_livre"]
nomes = {"so_regras": "só regras", "regras+llm": "regras → LLM", "llm+regras": "LLM → regras", "so_llm": "só LLM", "cruzado": "cruzado (LLM × regras)", "sql_livre": "SQL livre (LLM)"}
cats = [("correto", "resposta correta", "#2ca02c"), ("recusa_correta", "recusa correta", "#98df8a"), ("recusa_outro_codigo", "recusa segura (outro motivo)", "#c7e9c0"),
        ("recusou_indevidamente", "abstenção em pergunta boa", "#ffd92f"), ("errado", "resposta ERRADA", "#d62728"), ("respondeu_indevidamente", "respondeu o que devia recusar", "#ff7f0e"),
        ("erro_execucao", "erro de execução do SQL", "#8c564b")]
fig, ax = plt.subplots(figsize=(11, 4.6))
for i, m in enumerate(ordem):
    esq = 0
    for chave, rot, cor in cats:
        n = v[m]["veredictos"].get(chave, 0)
        if n:
            ax.barh(i, n, left=esq, color=cor, label=rot if i == 0 or chave not in [c for c, *_ in cats[:0]] else None, edgecolor="white")
            ax.text(esq + n / 2, i, str(n), ha="center", va="center", fontsize=9)
        esq += n
ax.set_yticks(range(len(ordem)), [nomes[m] for m in ordem]); ax.invert_yaxis(); ax.set_xlabel("perguntas (24 respondíveis + 8 impróprias)"); ax.grid(axis="y", alpha=0)
h, l = ax.get_legend_handles_labels(); vistos = dict(zip(l, h))
ax.legend(vistos.values(), vistos.keys(), loc="upper center", bbox_to_anchor=(.5, -.18), ncol=3, frameon=False, fontsize=8.5)
ax.set_title("F09 – P2, conjunto de validação (E22c): o que cada estratégia fez com cada pergunta | Qwen3 1,7B, UCI Online Retail II", fontsize=10)
fig.tight_layout(); fig.savefig(F / "F09_p2_validacao_estrategias.png", dpi=140, bbox_inches="tight"); plt.close(fig)

# F10: acerto nas respondiveis nos tres conjuntos
sets = [("original (36)", "E22_resultados_qwen3_17b.json"), ("reformulado (20)", "E22_resultados_qwen3_17b_parafrase.json"), ("validação (24)", "E22_resultados_qwen3_17b_validacao.json")]
dados = {n: J(f)["modos"] for n, f in sets}
fig, ax = plt.subplots(figsize=(9.5, 4.2)); w = .26
for k, (n, _) in enumerate(sets):
    xs = [i + (k - 1) * w for i, m in enumerate(ordem) if m in dados[n]]
    ys = [dados[n][m]["acerto_respondiveis"] for m in ordem if m in dados[n]]
    ax.bar(xs, ys, w, label=n, color=["#9ecae1", "#4292c6", "#08519c"][k])
ax.set_xticks(range(len(ordem)), [nomes[m].replace(" (", "\n(") for m in ordem], fontsize=8); ax.set_ylabel("acerto nas perguntas respondíveis"); ax.set_ylim(0, 1.08); ax.legend(title="conjunto (n respondíveis)", fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1)); ax.grid(axis="x", alpha=0)
ax.set_title("F10 – Acerto por estratégia em três conjuntos (o 'original' é otimista para as regras: foram escritas olhando-o)", fontsize=9.5)
fig.tight_layout(); fig.savefig(F / "F10_p2_acerto_tres_conjuntos.png", dpi=140); plt.close(fig)
print("figuras P2:", sorted(p.name for p in F.glob("*.png")))
