"""F14: o que o LoRA mudou, a partir dos PESOS REAIS do adaptador (E40). Cada camada linear faz y = W x; o LoRA soma dW = (alpha/r) B A (posto <= r).
Esquerda: valores singulares de dW (so ha r=16 nao nulos = posto baixo). Direita: tamanho da mudanca ||dW||_F por camada e tipo."""
import json, pathlib, re
import numpy as np
from safetensors import safe_open
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent; D = ROOT / "data/lora/adaptador_qwen3_06b_curto"; F = ROOT / "reports" / "figs"
cfg = json.load(open(D / "adapter_config.json")); esc = cfg["lora_alpha"] / cfg["r"]
f = safe_open(str(D / "adapter_model.safetensors"), "np"); mods = {}
for k in f.keys():
    m = re.match(r"base_model\.model\.model\.layers\.(\d+)\.(.+)\.lora_([AB])\.weight", k)
    mods.setdefault((int(m[1]), m[2].split(".")[-1]), {})[m[3]] = f.get_tensor(k).astype(np.float64)
def sv(A, B):  # valores singulares de esc * B @ A sem montar a matriz grande
    _, rb = np.linalg.qr(B); _, ra = np.linalg.qr(A.T); return esc * np.linalg.svd(rb @ ra.T, compute_uv=False)
cores = {"q_proj": "#1f77b4", "k_proj": "#9467bd", "v_proj": "#2ca02c", "o_proj": "#8c564b", "gate_proj": "#ff7f0e", "up_proj": "#d62728", "down_proj": "#17becf"}
fig, axs = plt.subplots(1, 2, figsize=(11, 4.4)); resumo = {}
for tipo, c in cores.items():
    s = sv(mods[(14, tipo)]["A"], mods[(14, tipo)]["B"]); axs[0].plot(range(1, len(s) + 1), s, "o-", color=c, ms=3, label=tipo)
axs[0].set_yscale("log"); axs[0].set_xlabel("índice do valor singular (de ΔW = B·A, camada 14)"); axs[0].set_ylabel("valor singular"); axs[0].legend(fontsize=7, ncol=2)
axs[0].set_title("ΔW tem posto 16 (o limite de r): as 16 direções são usadas", fontsize=9)
for tipo, c in cores.items():
    ls = sorted(l for l, t in mods if t == tipo); nm = [np.linalg.norm(esc * mods[(l, tipo)]["B"] @ mods[(l, tipo)]["A"]) for l in ls]
    axs[1].plot(ls, nm, "-", color=c, label=tipo); resumo[tipo] = {"media_frobenius": round(float(np.mean(nm)), 4)}
axs[1].set_xlabel("camada do modelo (0 = entrada, 27 = saída)"); axs[1].set_ylabel("‖ΔW‖ (norma de Frobenius)"); axs[1].set_title("Onde o LoRA mexeu mais", fontsize=9)
fig.suptitle("F14 – E40: pesos reais do adaptador LoRA (Qwen3-0,6B, r=16, α=32): y = W·x + (α/r)·B·A·x", fontsize=10)
fig.tight_layout(); fig.savefig(F / "F14_lora_pesos.png", dpi=140); plt.close(fig)
json.dump({"r": cfg["r"], "alpha": cfg["lora_alpha"], "n_modulos": len(mods), "por_tipo": resumo}, open(ROOT / "reports/F14_lora_pesos.json", "w"), indent=1); print(resumo)
