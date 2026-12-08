"""E54: retira do treino os exemplos com molde igual (ou >=80% das palavras) a alguma pergunta de avaliacao.
Uso (pasta businessmind): ../.venv/Scripts/python -X utf8 scripts/exp_E54_sem_moldes.py preparar   (antes do treino)
                          ../.venv/Scripts/python -X utf8 scripts/exp_E54_sem_moldes.py analisar   (depois da avaliacao)
"""
import json, pathlib, re, sys, unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "reports" / "raw"
CONJ = {"original": "", "validacao": "_validacao", "parafrase": "_parafrase"}


def molde(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    s = re.sub(r"\b(janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\b", "<mes>", s)
    s = re.sub(r"\b(reino unido|alemanha|franca|holanda|irlanda|espanha|brasil|portugal|italia|belgica|suica|australia)\b", "<pais>", s)
    s = re.sub(r"\d+", "<n>", s)
    return frozenset(re.findall(r"<\w+>|\w+", s))


def parecido(a, b): return len(a & b) / len(a | b) >= 0.8


def ler(adaptador, c):
    nome = "E22_hf_qwen3_06b_lora" + (f"_{adaptador}" if adaptador else "") + CONJ[c] + "_so_llm.jsonl"
    f = RAW / nome
    return [json.loads(l) for l in open(f, encoding="utf8")] if f.exists() else None


aval = [molde(r["pergunta"]) for c in CONJ for r in ler(None, c)]
if sys.argv[1] == "preparar":
    treino = [json.loads(l) for l in open(ROOT / "data/lora/treino.jsonl", encoding="utf8")]
    fica = [d for d in treino if not any(parecido(molde(d["pergunta"]), a) for a in aval)]
    with open(ROOT / "data/lora/treino_sem_moldes.jsonl", "w", encoding="utf8") as f:
        for d in fica: f.write(json.dumps(d, ensure_ascii=False) + "\n")
    import collections
    rel = {"perguntas_de_avaliacao": len(aval), "treino_antes": len(treino), "treino_depois": len(fica),
           "por_gerador_antes": dict(collections.Counter(d["gerador"] for d in treino)), "por_gerador_depois": dict(collections.Counter(d["gerador"] for d in fica))}
    json.dump(rel, open(ROOT / "reports/E54_dados.json", "w", encoding="utf8"), indent=1); print(rel)
else:
    treino = [molde(json.loads(l)["pergunta"]) for l in open(ROOT / "data/lora/treino.jsonl", encoding="utf8")]
    out = {}
    for c in CONJ:
        for nome, ad in (("lora_antigo", None), ("lora_sem_moldes", "semmoldes")):
            L = ler(ad, c)
            if L is None: continue
            for sub, filtro in (("todas", lambda r: True), ("sem_molde_repetido_no_treino_antigo", lambda r: not any(parecido(molde(r["pergunta"]), t) for t in treino))):
                S = [r for r in L if filtro(r)]
                resp = [r for r in S if r["tipo"] != "recusa"]; imp = [r for r in S if r["tipo"] == "recusa"]
                out[f"{c}|{nome}|{sub}"] = {"respondiveis_certas": f"{sum(r['veredito'] == 'correto' for r in resp)}/{len(resp)}",
                                            "improprias_recusadas": f"{sum(r['veredito'].startswith('recusa') for r in imp)}/{len(imp)}"}
    json.dump(out, open(ROOT / "reports/E54_resultados.json", "w", encoding="utf8"), indent=1); print(json.dumps(out, indent=1))
    tab = ["**Tabela E54 – LoRA com e sem os moldes parecidos com a avaliação.**", "", "| Conjunto | Modelo | Perguntas | Respondíveis certas | Impróprias recusadas |", "|---|---|---|---|---|"]
    tab += [f"| {' | '.join(k.split('|'))} | {v['respondiveis_certas']} | {v['improprias_recusadas']} |" for k, v in out.items()]
    (ROOT / "reports/tabelas/P2_E54_sem_moldes.md").write_text("\n".join(tab) + "\n", encoding="utf8")
    (ROOT / "reports/tabelas/P2_E54_sem_moldes.csv").write_text("conjunto;modelo;perguntas;respondiveis_certas;improprias_recusadas\n" + "".join(f"{k.replace('|', ';')};{v['respondiveis_certas']};{v['improprias_recusadas']}\n" for k, v in out.items()), encoding="utf-8-sig")
