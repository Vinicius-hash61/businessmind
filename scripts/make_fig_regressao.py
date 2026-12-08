"""F13: regressao linear simples com dados reais do P2: pedidos por dia (x) x faturamento diario em GBP (y).
Fonte: view `vendas` de data/retail.db (sem sobreposicao das abas). Um ponto = um dia com vendas."""
import pathlib, sqlite3, json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent; F = ROOT / "reports" / "figs"; F.mkdir(exist_ok=True)
con = sqlite3.connect(f"file:{ROOT/'data'/'retail.db'}?mode=ro", uri=True)
rows = con.execute("SELECT date(data_hora) d, COUNT(DISTINCT invoice) n, SUM(quantidade*preco) v FROM linhas_unicas WHERE invoice NOT LIKE 'C%' AND quantidade>0 AND preco>0 AND stockcode GLOB '[0-9]*' GROUP BY d").fetchall()
x = np.array([r[1] for r in rows], float); y = np.array([r[2] for r in rows], float)
b1, b0 = np.polyfit(x, y, 1); yh = b0 + b1 * x; r2 = 1 - ((y - yh) ** 2).sum() / ((y - y.mean()) ** 2).sum(); res = y - yh
fig, ax = plt.subplots(figsize=(8, 4.8))
ax.scatter(x, y, s=12, color="black", alpha=.7, label=f"dias (n={len(x)})")
xs = np.linspace(x.min(), x.max(), 50); ax.plot(xs, b0 + b1 * xs, color="#1b5e20", lw=2.2, label=f"reta ajustada: y = {b0:,.0f} + {b1:,.1f}·x".replace(",", "."))
i = int(np.argmax(np.abs(res))); ax.annotate("", xy=(x[i], yh[i]), xytext=(x[i], y[i]), arrowprops=dict(arrowstyle="<->", color="#b71c1c"))
ax.text(x[i] + 2, (y[i] + yh[i]) / 2, "ε (resíduo)", color="#b71c1c", fontsize=9)
ax.set_xlabel("pedidos por dia (x)"); ax.set_ylabel("faturamento diário em £ (y)"); ax.legend(loc="upper left", fontsize=8)
ax.text(.98, .06, f"R² = {r2:.2f}\ninclinação ≈ £ {b1:,.0f} por pedido".replace(",", "."), transform=ax.transAxes, ha="right", fontsize=9, bbox=dict(boxstyle="round", fc="white", ec="gray"))
ax.set_title("F13 – Regressão linear simples: y = β₀ + β₁x + ε | UCI Online Retail II (CC BY 4.0)", fontsize=9.5)
fig.tight_layout(); fig.savefig(F / "F13_regressao_pedidos_faturamento.png", dpi=140); plt.close(fig)
json.dump({"n_dias": len(x), "beta0": round(b0, 2), "beta1": round(b1, 3), "r2": round(r2, 4)}, open(ROOT / "reports" / "F13_regressao.json", "w"))
print(len(x), round(b0, 1), round(b1, 2), round(r2, 3))
