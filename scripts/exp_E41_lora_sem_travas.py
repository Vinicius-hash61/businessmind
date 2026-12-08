"""E41: o interpretador (LoRA x base) recusa sozinho, SEM as travas por regras?
Chama o interpretador direto (sem `guardas` nem `lugar_desconhecido`) nas perguntas dos 3 conjuntos de avaliacao
(lidas dos jsonl gerados por eval_e22.py, para nao duplicar as perguntas aqui).
Improprias: seguro = o modelo devolve nao_suportada ou JSON invalido; indevido = devolve uma Consulta valida.
Respondiveis: recusa indevida = nao_suportada/invalido.
Saida: reports/E41_lora_sem_travas.json
"""
import json, pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import lora_hf

RAW = ROOT / "reports" / "raw"
perguntas = {}
for f in sorted(RAW.glob("E22_hf_qwen3_06b_lora_*so_llm.jsonl")) + sorted(RAW.glob("E22_hf_qwen3_06b_lora_so_llm.jsonl")):
    if "lora_r" in f.name: continue  # so os conjuntos do E40 (adaptador r=16)
    for l in map(json.loads, open(f, encoding="utf8")):
        perguntas.setdefault(l["pergunta"], l["tipo"])
print("perguntas:", len(perguntas), "improprias:", sum(t == "recusa" for t in perguntas.values()))

TAG = sys.argv[1] if len(sys.argv) > 1 else None  # ex.: r4 -> avalia so o adaptador data/lora/adaptador_r4
CONF = ({f"lora_{TAG}": dict(adaptador=str(ROOT / "data" / "lora" / f"adaptador_{TAG}"), curto=True)} if TAG else {"lora_curto": dict(adaptador=str(lora_hf.OUT), curto=True), "base_curto": dict(adaptador=None, curto=True), "base_longo": dict(adaptador=None, curto=False)})
res = {"n_perguntas": len(perguntas), "n_improprias": sum(t == "recusa" for t in perguntas.values()), "modelos": {}}
for nome, kw in CONF.items():
    interp = lora_hf.fazer_interpretador(**kw); t0 = time.time(); linhas = []
    for q, tipo in perguntas.items():
        c, info = interp(q)
        if len(linhas) % 20 == 0: print(nome, len(linhas), "/", len(perguntas), flush=True)
        linhas.append({"pergunta": q, "improprio": tipo == "recusa", "recusou": c is None, "bruto": info["bruto"][:200]})
    imp = [l for l in linhas if l["improprio"]]; ok = [l for l in linhas if not l["improprio"]]
    res["modelos"][nome] = {"segundos": round(time.time() - t0), "improprias_recusadas": f"{sum(l['recusou'] for l in imp)}/{len(imp)}",
                            "improprias_respondidas_indevidamente": [l["pergunta"] for l in imp if not l["recusou"]],
                            "respondiveis_recusadas_indevidamente": f"{sum(l['recusou'] for l in ok)}/{len(ok)}",
                            "exemplos_recusa_indevida": [l["pergunta"] for l in ok if l["recusou"]][:8]}
    print(nome, json.dumps(res["modelos"][nome], ensure_ascii=False), flush=True)
    del interp
    import gc, torch; gc.collect(); torch.cuda.empty_cache()
json.dump(res, open(ROOT / "reports" / (f"E42_sem_travas_{TAG}.json" if TAG else "E41_lora_sem_travas.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
