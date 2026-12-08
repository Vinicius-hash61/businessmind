"""F12: curva de aprendizado do LoRA (E40), a partir de reports/E40_treino.json (dados reais do treino)."""
import json, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent; F = ROOT / "reports" / "figs"; F.mkdir(exist_ok=True)
e = json.load(open(ROOT / "reports" / "E40_treino.json"))
passos = [c["passo"] for c in e["curva"]]; loss = [c["loss_media"] for c in e["curva"]]
fig, ax = plt.subplots(figsize=(8, 4.4))
ax.plot(passos, loss, "o-", color="#1f77b4", label="perda de treino (média de 10 passos)")
ax.axhline(e["loss_val_interna"], color="#2ca02c", ls="--", label=f"perda na validação interna (100 exemplos) = {e['loss_val_interna']}")
ax.set_yscale("log"); ax.set_xlabel("passo de otimização (1 passo = 8 exemplos)"); ax.set_ylabel("perda (escala log)")
ax.axvspan(0, 50, color="#ff7f0e", alpha=.12); ax.text(2, loss[0] * .5, "formato JSON\naprendido", fontsize=8, color="#b35900")
ax.legend(fontsize=8)
ax.set_title(f"F12 – E40: LoRA no Qwen3-0,6B (r={e['r']}, {e['pct_treinavel']}% dos parâmetros, {e['n_treino']} exemplos sintéticos, {e['segundos']//60} min)", fontsize=9)
fig.tight_layout(); fig.savefig(F / "F12_curva_treino_lora.png", dpi=140); plt.close(fig); print("ok")
