"""E57: o mesmo Qwen3-0.6B treinado (LoRA) para ESCREVER a consulta SQL. Protocolo: reports/E57_protocolo.md
Uso (pasta businessmind): ../.venv/Scripts/python -X utf8 scripts/exp_E57_lora_sql.py preparar | treinar --seed 0 | analisar
"""
import argparse, ast, datetime as dt, json, pathlib, sqlite3, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from bmind.schema import Consulta
from bmind.semantic import compilar, executar, normalizar_pais

DADOS = ROOT / "data" / "lora"; REL = ROOT / "reports"
REF, MIN = dt.date(2011, 12, 9), dt.date(2009, 12, 1)
ESQUEMA = next(ast.literal_eval(n.value) for n in ast.parse((ROOT / "scripts" / "eval_e22.py").read_text(encoding="utf8")).body
               if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "ESQUEMA")


def prompt_sql(tok, pergunta, sistema=ESQUEMA):
    msgs = [{"role": "system", "content": sistema}, {"role": "user", "content": pergunta}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)


def para_sql(d, paises):
    if d.get("metrica") == "nao_suportada": return "SELECT 'NAO_SUPORTADA'", None
    c = Consulta.model_validate(d)
    pais = normalizar_pais(c.pais, paises) if c.pais else None
    if c.pais and not pais: raise ValueError(f"pais sem correspondencia: {c.pais}")
    comp = compilar(c, REF, MIN, pais)
    sql, params = comp.sql, comp.params
    if comp.forma == "variacao":  # a consulta livre precisa devolver o percentual na primeira coluna
        i, f, bi, bf = params[:4]
        atual = f"SUM(CASE WHEN data BETWEEN '{i}' AND '{f}' THEN valor END)"
        base = f"SUM(CASE WHEN data BETWEEN '{bi}' AND '{bf}' THEN valor END)"
        onde = f" AND pais = '{pais}'" if pais else ""
        return f"SELECT ({atual} - {base}) * 100.0 / {base} FROM vendas WHERE (data BETWEEN '{i}' AND '{f}' OR data BETWEEN '{bi}' AND '{bf}'){onde}", comp
    for p in params:
        sql = sql.replace("?", str(p) if isinstance(p, int) else "'" + str(p).replace("'", "''") + "'", 1)
    return sql, comp


def preparar():
    con = sqlite3.connect(":memory:", uri=True); con.row_factory = sqlite3.Row  # copia das views na memoria: conferencia rapida
    con.execute(f"ATTACH DATABASE 'file:{(ROOT / 'data' / 'retail.db').as_posix()}?mode=ro' AS origem")
    for t in ("vendas", "devolucoes", "clientes"): con.execute(f"CREATE TABLE {t} AS SELECT * FROM origem.{t}")
    for t in ("vendas", "devolucoes"): con.execute(f"CREATE INDEX ix_{t} ON {t}(data)")
    paises = [r[0] for r in con.execute("SELECT DISTINCT pais FROM vendas")]
    rel = {}
    for nome in ("treino", "val_interna"):
        saida, conferidos, divergentes = [], 0, []
        for l in open(DADOS / f"{nome}.jsonl", encoding="utf8"):
            ex = json.loads(l); sql, comp = para_sql(json.loads(ex["resposta"]), paises)
            if comp is not None:
                r = executar(con, comp); linhas = con.execute(sql).fetchall()
                ok = [x[0] for x in linhas] == [x["cliente_id"] for x in r["linhas"]] if "linhas" in r else (
                    linhas[0][0] == r["valor"] or (None not in (linhas[0][0], r["valor"]) and abs(linhas[0][0] - r["valor"]) <= 1e-6 * max(1, abs(r["valor"]))))
                conferidos += 1
                if not ok: divergentes.append(ex["pergunta"])
            saida.append({"pergunta": ex["pergunta"], "resposta": sql, "gerador": ex["gerador"]})
        if divergentes: sys.exit(f"{nome}: {len(divergentes)} consultas divergem do compilador, ex.: {divergentes[:3]}")
        with open(DADOS / f"{nome}_sql.jsonl", "w", encoding="utf8") as f:
            for e in saida: f.write(json.dumps(e, ensure_ascii=False) + "\n")
        rel[nome] = {"n": len(saida), "consultas_conferidas": conferidos, "recusas": len(saida) - conferidos, "exemplos": saida[:4]}
    json.dump(rel, open(REL / "E57_dados.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
    print({k: {x: y for x, y in v.items() if x != "exemplos"} for k, v in rel.items()})


def treinar(seed):
    import lora_hf
    lora_hf.prompt = lambda tok, pergunta, curto=True, exemplos=(): prompt_sql(tok, pergunta)
    e40 = json.load(open(REL / "E40_treino.json"))
    lora_hf.treinar(e40["epocas"], e40["lr"], e40["r"], tag=f"sql_s{seed}", seed=seed, arquivo="treino_sql.jsonl", val_arquivo="val_interna_sql.jsonl")


def fazer_gerador(adaptador=None):
    """(sistema, pergunta) -> texto gerado pelo Qwen3-0.6B, com ou sem adaptador."""
    import torch, lora_hf
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(lora_hf.BASE)
    m = AutoModelForCausalLM.from_pretrained(lora_hf.BASE, torch_dtype=torch.float32).cuda()
    if adaptador:
        from peft import PeftModel
        m = PeftModel.from_pretrained(m, adaptador).merge_and_unload()
    m.eval()

    def gerar(sistema, pergunta):
        ids = tok(prompt_sql(tok, pergunta, sistema), return_tensors="pt", add_special_tokens=False).to("cuda")
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
            out = m.generate(**ids, max_new_tokens=300, do_sample=False, pad_token_id=tok.eos_token_id)
        return tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)
    return gerar


def analisar():
    from scipy.stats import binomtest
    raw = REL / "raw"; CONJ = [("", 36), ("_validacao", 24), ("_parafrase", 20)]

    def ler(prefixo, modo):
        out = {}
        for suf, _ in CONJ:
            f = raw / f"E22_{prefixo}{suf}_{modo}.jsonl"
            for l in open(f, encoding="utf8"):
                r = json.loads(l); out[(suf, r["id"])] = r
        return out

    def resumo(L):
        resp = {k: r for k, r in L.items() if r["tipo"] != "recusa"}; imp = [r for r in L.values() if r["tipo"] == "recusa"]
        por = {s or "_original": sum(r["veredito"] == "correto" for k, r in resp.items() if k[0] == s) for s, _ in CONJ}
        return {"certas": sum(por.values()), "n": len(resp), **por, "erro_execucao": sum(r["veredito"] == "erro_execucao" for r in resp.values()),
                "impropias_recusadas": sum(r["veredito"].startswith("recusa") for r in imp), "improprias": len(imp)}

    linhas = {"sem treino | entende o pedido (prompt longo)": ler("hf_qwen3_06b_base_longo", "so_llm"),
              "sem treino | escreve a consulta": ler("hf_sql_base", "sql_livre"),
              "sem treino | escreve a consulta, com regras": ler("hf_sql_base", "sql_regras")}
    pares = []
    for s in (0, 1, 2):
        pedido = ler("hf_qwen3_06b_lora" if s == 0 else f"hf_qwen3_06b_lora_r16s{s}", "so_llm")
        consulta = ler(f"hf_sql_sql_s{s}", "sql_livre")
        linhas[f"LoRA semente {s} | entende o pedido"] = pedido; linhas[f"LoRA semente {s} | escreve a consulta"] = consulta
        chaves = [k for k, r in pedido.items() if r["tipo"] != "recusa"]
        so_p = sum(pedido[k]["veredito"] == "correto" and consulta[k]["veredito"] != "correto" for k in chaves)
        so_c = sum(consulta[k]["veredito"] == "correto" and pedido[k]["veredito"] != "correto" for k in chaves)
        pares.append({"semente": s, "so_pedido_acerta": so_p, "so_consulta_acerta": so_c, "p_mcnemar": binomtest(so_p, so_p + so_c).pvalue if so_p + so_c else 1.0})
    res = {k: resumo(v) for k, v in linhas.items()}
    json.dump({"resultados": res, "pareado": pares}, open(REL / "E57_resultados.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
    cab = ["Treino", "Desenho", "Original (36)", "Validação (24)", "Paráfrases (20)", "Total (80)", "Consultas com erro", "Impróprias recusadas"]
    corpo = [[*k.split(" | "), v["_original"], v["_validacao"], v["_parafrase"], v["certas"], v["erro_execucao"], f"{v['impropias_recusadas']}/{v['improprias']}"] for k, v in res.items()]
    tab = ["**Tabela E57 – Qwen3 0,6B: entender o pedido × escrever a consulta, sem e com LoRA.**", "", "| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    tab += ["| " + " | ".join(map(str, l)) + " |" for l in corpo]
    tab += ["", "| Semente | Só o pedido acerta | Só a consulta acerta | p (McNemar) |", "|---|---|---|---|"]
    tab += [f"| {p['semente']} | {p['so_pedido_acerta']} | {p['so_consulta_acerta']} | {p['p_mcnemar']:.2g} |" for p in pares]
    tab += ["", "*Ver reports/E57_protocolo.md. O desenho do pedido tem travas programadas; a consulta livre não. Treino e perguntas criados no próprio projeto.*"]
    (REL / "tabelas" / "P2_E57_lora_sql.md").write_text("\n".join(tab) + "\n", encoding="utf8")
    (REL / "tabelas" / "P2_E57_lora_sql.csv").write_text(";".join(cab) + "\n" + "".join(";".join(map(str, l)) + "\n" for l in corpo), encoding="utf-8-sig")
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    media = lambda t: sum(res[f"LoRA semente {s} | {t}"]["certas"] for s in range(3)) / 3
    sem = [res["sem treino | entende o pedido (prompt longo)"]["certas"], res["sem treino | escreve a consulta, com regras"]["certas"]]
    com = [media("entende o pedido"), media("escreve a consulta")]
    fig, ax = plt.subplots(figsize=(7.5, 4.3))
    for desl, vals, nome, cor in ((-0.2, sem, "sem treino (com instruções)", "#9aa5b1"), (0.2, com, "com LoRA (média de 3 treinos)", "#1f5f99")):
        b = ax.bar([i + desl for i in range(2)], vals, 0.38, label=nome, color=cor); ax.bar_label(b, fmt="%.0f")
    ax.set_xticks([0, 1], ["entende o pedido", "escreve a consulta"]); ax.set_ylim(0, 90); ax.set_ylabel("acertos em 80 perguntas"); ax.legend(frameon=False)
    ax.set_title("Qwen3 0,6B: o que o treino muda em cada desenho"); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(REL / "figs" / "F42_lora_pedido_x_consulta.png", dpi=150)
    print("\n".join(tab))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("passo", choices=["preparar", "treinar", "analisar"]); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    {"preparar": preparar, "analisar": analisar}.get(a.passo, lambda: treinar(a.seed))()
