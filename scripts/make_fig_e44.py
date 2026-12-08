"""E44: tabela e figura F27 do ensino progressivo (a partir de reports/E22_resultados_hf_qwen3_06b_lora_<tag>[_validacao|_parafrase].json).
Agrega os 3 conjuntos (nao independentes) so para ter n maior por familia; o conjunto original sozinho tambem e mostrado."""
import csv, json, pathlib, re
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent; R = ROOT / "reports"
NOVAS = {"variacao", "inativos", "devolucoes"}
CONF = [("r16fam", "0 exemplos novos\n(E43)"), ("rfam_k5", "5 novos\nsem revisão"), ("rfam_k20", "20 novos\nsem revisão"), ("rfam_k5r", "5 novos\n+ revisão"), ("rfam_k20r", "20 novos\n+ revisão"), ("rfam_var20", "20 só de\nvariação"), ("r16", "treino completo\n(E40, ref.)")]


def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); m = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** .5)
    return ((c - m) / d, (c + m) / d)


def ler(tag):
    novas = [0, 0]; antigas = [0, 0]; orig = [0, 0]; por_tipo_orig = {}
    for suf in ("", "_validacao", "_parafrase"):
        f = R / (f"E22_resultados_hf_qwen3_06b_lora_{tag}{suf}.json" if tag != "r16" else f"E22_resultados_hf_qwen3_06b_lora{suf}.json")
        m = json.load(open(f, encoding="utf8"))["modos"]["so_llm"]
        for t, kn in m["acerto_por_tipo"].items():
            k, n = map(int, kn.split("/")); alvo = novas if t in NOVAS else antigas; alvo[0] += k; alvo[1] += n
            if suf == "": orig[0] += k; orig[1] += n; por_tipo_orig[t] = kn
    return novas, antigas, orig, por_tipo_orig


dados = {t: ler(t) for t, _ in CONF}
linhas = []
for t, r in CONF:
    n_, a_, o_, pt = dados[t]
    linhas.append([r.replace("\n", " "), f"{n_[0]}/{n_[1]} ({n_[0]/n_[1]*100:.0f}%)", f"{a_[0]}/{a_[1]} ({a_[0]/a_[1]*100:.0f}%)", f"{o_[0]}/{o_[1]} ({o_[0]/o_[1]*100:.0f}%)", pt["variacao"], pt["inativos"], pt["devolucoes"]])
cab = ["Configuração", "Famílias novas (var+inat+dev), 3 conjuntos", "Famílias antigas, 3 conjuntos", "Conjunto original (respondíveis)", "variação (orig.)", "inativos (orig.)", "devoluções (orig.)"]
linhas = [[re.sub(r"(\d)\.(\d+)%", lambda m: m.group(1) + "," + m.group(2) + "%", c) for c in l] for l in linhas]
(R / "tabelas").mkdir(exist_ok=True)
with open(R / "tabelas" / "E44_ensino_progressivo.csv", "w", newline="", encoding="utf-8-sig") as f: w = csv.writer(f, delimiter=";"); w.writerow(cab); w.writerows(linhas)
(R / "tabelas" / "E44_ensino_progressivo.md").write_text("**Tabela E44 – Ensino progressivo: partindo do adaptador sem 3 famílias, 3 épocas, lr 1e-4**\n\n| " + " | ".join(cab) + " |\n|" + "---|" * len(cab) + "\n" + "\n".join("| " + " | ".join(l) + " |" for l in linhas)
                                       + "\n\n*'Revisão' = 5 exemplos de cada família antiga junto dos novos. Os 3 conjuntos de avaliação não são independentes; n por família é de 5 a 24. Mesmo autor em treino e avaliação.*\n", encoding="utf8")
fig, ax = plt.subplots(figsize=(10, 4.6)); w = .38
for i, (t, r) in enumerate(CONF):
    n_, a_, _, _ = dados[t]
    for j, (v, cor, rot) in enumerate(((n_, "#e45756", "famílias novas (variação, inativos, devoluções)"), (a_, "#4c78a8", "famílias antigas (6 tipos)"))):
        p = v[0] / v[1] * 100; lo, hi = wilson(*v); x = i + (j - .5) * w
        ax.bar(x, p, w, color=cor, label=rot if i == 0 else None); ax.errorbar(x, p, yerr=[[max(0, p - lo * 100)], [max(0, hi * 100 - p)]], color="black", capsize=2, lw=.8); ax.text(x, hi * 100 + 1.5, f"{p:.0f}", ha="center", fontsize=7)
ax.set_xticks(range(len(CONF))); ax.set_xticklabels([r for _, r in CONF], fontsize=7); ax.set_ylabel("acerto nos respondíveis (%), 3 conjuntos somados"); ax.set_ylim(0, 125); ax.legend(fontsize=8, loc="upper center", ncol=2)
ax.set_title("F27 – E44: ensino progressivo. Sem revisão, aprender o novo faz esquecer o antigo; com revisão, 20 exemplos novos bastam", fontsize=9.5)
fig.tight_layout(); fig.savefig(R / "figs" / "F27_ensino_progressivo.png", dpi=140); plt.close(fig); print("\n".join(" | ".join(l) for l in linhas))
