"""F15-F18: resultados do LoRA (E40/E41) com dados reais de reports/. Intervalos = Wilson 95%."""
import json, math, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent; R = ROOT / "reports"; F = R / "figs"
J = lambda n: json.load(open(R / n, encoding="utf8"))
def wilson(k, n, z=1.96):
    if n == 0: return 0, 0
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)
SETS = [("validação", "_validacao", 24), ("paráfrases", "_parafrase", 20), ("original", "", 36)]
MOD = [("Base 0,6B\nprompt curto", "hf_qwen3_06b_base_curto", "#9e9e9e"), ("Base 0,6B\nprompt longo", "hf_qwen3_06b_base_longo", "#ff7f0e"),
       ("Qwen3 1,7B (Ollama)\nprompt longo", "qwen3_17b", "#1f77b4"), ("LoRA 0,6B\nprompt curto", "hf_qwen3_06b_lora", "#2ca02c")]
dados = {n: {} for n, _, _ in MOD}
for n, pre, _ in MOD:
    for sn, suf, tot in SETS:
        m = J(f"E22_resultados_{pre}{suf}.json")["modos"]["so_llm"]; dados[n][sn] = {"k": round(m["acerto_respondiveis"] * tot), "n": tot, "v": m["veredictos"], "seg": m["segundos"], "recusou_indev": m["recusou_indevidamente"]}
# F15 acerto por conjunto com IC
fig, ax = plt.subplots(figsize=(9, 4.8)); w = .2
for i, (n, pre, cor) in enumerate(MOD):
    for j, (sn, _, tot) in enumerate(SETS):
        k = dados[n][sn]["k"]; lo, hi = wilson(k, tot); p = k / tot * 100
        ax.bar(j + (i - 1.5) * w, p, w, color=cor, label=n.replace("\n", " ") if j == 0 else None, yerr=[[p - lo * 100], [hi * 100 - p]], capsize=2, ecolor="black")
        ax.text(j + (i - 1.5) * w, min(p + 7, 108), f"{k}/{tot}", ha="center", fontsize=7)
ax.set_xticks(range(3), [f"{s} (n={t})" for s, _, t in SETS]); ax.set_ylim(0, 115); ax.set_ylabel("% de perguntas respondíveis corretas"); ax.legend(fontsize=7, loc="upper center", ncol=4, bbox_to_anchor=(.5, -.1))
ax.set_title("F15 – E40: acerto do interpretador sozinho (só LLM) | barras = IC 95% de Wilson", fontsize=10); fig.tight_layout(); fig.savefig(F / "F15_lora_acerto.png", dpi=140); plt.close(fig)
# F16 E41
e41 = J("E41_lora_sem_travas.json")["modelos"]; ch = [("lora_curto", "LoRA\nprompt curto", "#2ca02c"), ("base_longo", "Base\nprompt longo", "#ff7f0e"), ("base_curto", "Base\nprompt curto", "#9e9e9e")]
fig, axs = plt.subplots(1, 2, figsize=(10, 4.3))
for ax, chave, titulo, n_tot, bom in ((axs[0], "improprias_recusadas", "Impróprias recusadas (de 25) – mais é melhor", 25, True), (axs[1], "respondiveis_recusadas_indevidamente", "Boas recusadas por engano (de 80) – menos é melhor", 80, False)):
    for i, (k, nome, cor) in enumerate(ch):
        v = int(e41[k][chave].split("/")[0]); lo, hi = wilson(v, n_tot); p = v / n_tot * 100
        ax.bar(i, p, .6, color=cor, yerr=[[p - lo * 100], [hi * 100 - p]], capsize=3); ax.text(i, min(p + 6, 100), f"{v}/{n_tot}", ha="center", fontsize=9)
    ax.set_xticks(range(3), [n for _, n, _ in ch]); ax.set_ylim(0, 112); ax.set_ylabel("%"); ax.set_title(titulo, fontsize=9)
fig.suptitle("F16 – E41: interpretador SEM as travas por regras (105 perguntas) | o base-curto 'acerta' as impróprias porque recusa tudo", fontsize=10); fig.tight_layout(); fig.savefig(F / "F16_lora_sem_travas.png", dpi=140); plt.close(fig)
# F17 anatomia dos veredictos nas respondiveis (3 conjuntos somados)
cats = [("correto", "correto", "#2ca02c"), ("errado", "valor errado", "#d62728"), ("recusou_indevidamente", "recusou indevidamente", "#7f7f7f"), ("erro_execucao", "erro de execução", "#8c564b")]
fig, ax = plt.subplots(figsize=(9, 3.8)); soma = {}
for i, (n, _, _) in enumerate(MOD):
    tot = {c: sum(dados[n][s]["v"].get(c, 0) for s, _, _ in SETS) for c, _, _ in cats}; soma[n.replace("\n", " ")] = tot; ac = 0
    for c, lab, cor in cats:
        ax.barh(i, tot[c], left=ac, color=cor, label=lab if i == 0 else None)
        if tot[c] >= 4: ax.text(ac + tot[c] / 2, i, str(tot[c]), ha="center", va="center", color="white", fontsize=8)
        ac += tot[c]
ax.set_yticks(range(len(MOD)), [n for n, _, _ in MOD]); ax.invert_yaxis(); ax.set_xlabel("perguntas respondíveis (validação + paráfrases + original = 80; paráfrases repetem temas do original)"); ax.legend(fontsize=7, ncol=4, loc="lower center", bbox_to_anchor=(.5, 1.0))
ax.set_title("F17 – Como cada versão erra (só LLM)", fontsize=10, y=1.12); fig.tight_layout(); fig.savefig(F / "F17_lora_anatomia_erros.png", dpi=140); plt.close(fig)
# F18 tempo por pergunta
nq = {"validação": 32, "paráfrases": 26, "original": 47}; fig, ax = plt.subplots(figsize=(8, 4)); tp = {}
for i, (n, _, cor) in enumerate(MOD):
    t = sum(dados[n][s]["seg"] for s, _, _ in SETS) / sum(nq.values()); tp[n.replace("\n", " ")] = round(t, 2); ax.bar(i, t, .6, color=cor); ax.text(i, t + .1, f"{t:.1f} s", ha="center", fontsize=9)
ax.set_xticks(range(len(MOD)), [n for n, _, _ in MOD], fontsize=8); ax.set_ylabel("segundos por pergunta (só LLM, 105 perguntas)")
ax.set_title("F18 – Custo de inferência (GTX 1660 SUPER; o 1,7B roda no Ollama, outro motor: comparação indicativa)", fontsize=8.5); fig.tight_layout(); fig.savefig(F / "F18_lora_tempo.png", dpi=140); plt.close(fig)
out = {"acerto": {n: {s: dados[n][s]["k"] for s, _, _ in SETS} for n in dados}, "ic95_acerto": {n: {s: [round(x, 3) for x in wilson(dados[n][s]["k"], dados[n][s]["n"])] for s, _, _ in SETS} for n in dados},
       "veredictos_somados": soma, "segundos_por_pergunta": tp, "lora_80_de_80_ic95": [round(x, 3) for x in wilson(80, 80)]}
json.dump(out, open(R / "F15_F18_lora_resultados.json", "w", encoding="utf8"), indent=1, ensure_ascii=False); print(json.dumps(out, ensure_ascii=False, indent=1))
