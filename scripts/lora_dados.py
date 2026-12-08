"""Fase 4 (LoRA): gera dados de treino SINTETICOS (moldes escritos por nos) para o interpretador pergunta -> JSON.

ATENCAO: estes NAO sao dados reais de usuarios. Sao perguntas geradas por moldes; o rotulo (JSON) e correto por construcao.
Isso responde ao dilema #14 de docs/01_CRITICA_AO_PLANO.md: rotulamos como "prompts escritos por nos".
Perguntas identicas as dos conjuntos de avaliacao (scripts/eval_e22.py) sao removidas do treino.
Saida: data/lora/treino.jsonl, data/lora/val_interna.jsonl, reports/E40_dados_treino.json
"""
import json, pathlib, random, re, sys, unicodedata
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
random.seed(7)
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
ABREV = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
PAISES = {"Alemanha": "Germany", "França": "France", "Reino Unido": "United Kingdom", "Holanda": "Netherlands", "Espanha": "Spain", "Bélgica": "Belgium",
          "Suíça": "Switzerland", "Portugal": "Portugal", "Austrália": "Australia", "Itália": "Italy", "Noruega": "Norway", "Irlanda": "EIRE"}
ORD = ["primeiro", "segundo", "terceiro", "quarto"]


def mes_ate(a):
    return [m for m in range(1, 13) if (a, m) >= (2009, 12) and (a, m) <= (2011, 12)]


def per_mes():
    a = random.choice([2010, 2011]); m = random.choice(mes_ate(a)); p = {"tipo": "mes", "ano": a, "mes": m}
    return p, random.choice([f"{MESES[m-1]} de {a}", f"{MESES[m-1]}/{a}", f"{ABREV[m-1]}/{a}", f"{MESES[m-1]} {a}"])


def per_ano():
    a = random.choice([2010, 2011]); return {"tipo": "ano", "ano": a}, random.choice([f"{a}", f"o ano de {a}", f"o ano {a}"])


def per_tri():
    a = random.choice([2010, 2011]); t = random.randint(1, 4)
    return {"tipo": "trimestre", "ano": a, "trimestre": t}, random.choice([f"o {t}º trimestre de {a}", f"o {ORD[t-1]} trimestre de {a}", f"T{t}/{a}", f"{t}T{a}"])


def per_sem():
    a = random.choice([2010, 2011]); s = random.randint(1, 2)
    ini, fim = (f"{a}-01-01", f"{a}-06-30") if s == 1 else (f"{a}-07-01", f"{a}-12-31")
    return {"tipo": "intervalo", "inicio": ini, "fim": fim}, f"o {ORD[s-1]} semestre de {a}"


def per_ult():
    d = random.choice([7, 15, 30, 45, 60, 90, 120]); return {"tipo": "ultimos_dias", "dias": d}, random.choice([f"os últimos {d} dias", f"{d} dias recentes"])


def per_int():
    a = random.choice([2010, 2011]); m = random.choice(mes_ate(a)); d1 = random.randint(1, 14); d2 = random.randint(15, 28)
    return ({"tipo": "intervalo", "inicio": f"{a}-{m:02d}-{d1:02d}", "fim": f"{a}-{m:02d}-{d2:02d}"},
            random.choice([f"o período de {d1:02d}/{m:02d}/{a} a {d2:02d}/{m:02d}/{a}", f"{d1:02d}/{m:02d}/{a} até {d2:02d}/{m:02d}/{a}"]))


def per_qualquer(pesos=(5, 3, 2, 1, 1, 1)):
    return random.choices([per_mes, per_ano, per_tri, per_sem, per_ult, per_int], weights=pesos)[0]()


def pais_opc(p=0.3):
    if random.random() < p:
        pt = random.choice(list(PAISES)); return PAISES[pt], pt
    return None, None


def js(d): return json.dumps({k: v for k, v in d.items() if v is not None}, ensure_ascii=False, separators=(",", ":"))


def com_pais(q, pt):
    if not pt: return q
    fim = "?" if q.endswith("?") else ""; t = q.rstrip("?")
    return random.choice([f"{t} ({pt}){fim}", f"{t} para {pt}{fim}", f"{t}, só {pt}{fim}"])


def gen_fat():
    p, tp = per_qualquer(); pais, pt = pais_opc()
    q = random.choice([f"Qual foi o faturamento de {tp}?", f"Quanto faturamos em {tp}?", f"Receita de {tp}", f"Total de vendas em {tp}", f"Quanto a loja vendeu em {tp}?", f"Me diga o faturamento de {tp}"])
    return com_pais(q, pt), js({"metrica": "faturamento", "periodo": p, "pais": pais})


def gen_ped():
    p, tp = per_qualquer(); pais, pt = pais_opc()
    q = random.choice([f"Quantos pedidos tivemos em {tp}?", f"Número de pedidos em {tp}", f"Quantas faturas foram emitidas em {tp}?", f"Total de compras realizadas em {tp}", f"Quantas vendas foram feitas em {tp}?"])
    return com_pais(q, pt), js({"metrica": "num_pedidos", "periodo": p, "pais": pais})


def gen_tkt():
    p, tp = per_qualquer((5, 3, 2, 1, 1, 0)); pais, pt = pais_opc()
    q = random.choice([f"Qual o ticket médio de {tp}?", f"Ticket médio em {tp}", f"Qual o valor médio por pedido em {tp}?", f"Valor médio de cada compra em {tp}", f"Quanto gasta em média cada pedido em {tp}?"])
    return com_pais(q, pt), js({"metrica": "ticket_medio", "periodo": p, "pais": pais})


def gen_ativ():
    p, tp = per_qualquer((5, 3, 2, 1, 1, 0)); pais, pt = pais_opc()
    q = random.choice([f"Quantos clientes ativos tivemos em {tp}?", f"Quantos clientes compraram em {tp}?", f"Número de clientes que fizeram compras em {tp}", f"Clientes ativos em {tp}", f"Quantos clientes distintos compraram em {tp}?"])
    return com_pais(q, pt), js({"metrica": "clientes_ativos", "periodo": p, "pais": pais})


def gen_novos():
    p, tp = per_qualquer((5, 3, 2, 1, 0, 0))
    q = random.choice([f"Quantos clientes novos tivemos em {tp}?", f"Quantos clientes fizeram a primeira compra em {tp}?", f"Número de novos clientes em {tp}", f"Quantos clientes começaram a comprar em {tp}?"])
    return q, js({"metrica": "novos_clientes", "periodo": p})


def gen_top():
    p, tp = per_qualquer((5, 4, 2, 1, 0, 0)); pais, pt = pais_opc(); n = random.choice([3, 5, 5, 10, 10, 20]); ext = {3: "três", 5: "cinco", 10: "dez"}.get(n, str(n))
    q = random.choice([f"Quem são os {n} maiores clientes de {tp}?", f"Top {n} clientes em {tp}", f"Os {n} clientes que mais compraram em {tp}", f"Ranking dos {ext} melhores clientes de {tp}", f"Liste os {n} maiores compradores de {tp}"])
    return com_pais(q, pt), js({"metrica": "top_clientes", "periodo": p, "pais": pais, "top_n": n})


def gen_var():
    r = random.random()
    if r < .4:
        a = random.choice([2010, 2011]); m = random.choice([m for m in mes_ate(a) if m > 1 and (a, m - 1) >= (2009, 12)])
        p = {"tipo": "mes", "ano": a, "mes": m}; c = {"tipo": "mes", "ano": a, "mes": m - 1}
        q = random.choice([f"Qual a variação do faturamento de {MESES[m-2]} para {MESES[m-1]} de {a}?", f"Variação das vendas de {MESES[m-2]} para {MESES[m-1]} de {a}", f"Quanto o faturamento mudou de {MESES[m-2]} para {MESES[m-1]} de {a}?"])
    elif r < .7:
        p, c = {"tipo": "ano", "ano": 2011}, {"tipo": "ano", "ano": 2010}
        q = random.choice(["Variação do faturamento de 2010 para 2011", "Compare as vendas de 2010 e 2011", "O faturamento cresceu de 2010 para 2011?", "Qual a variação percentual de vendas entre 2010 e 2011?"])
    else:
        m = random.choice(range(1, 12))
        p = {"tipo": "mes", "ano": 2011, "mes": m}; c = {"tipo": "mes", "ano": 2010, "mes": m}
        q = random.choice([f"Variação do faturamento de {MESES[m-1]} de 2010 para {MESES[m-1]} de 2011", f"Compare as vendas de {MESES[m-1]} de 2011 com {MESES[m-1]} de 2010"])
    return q, js({"metrica": "variacao_faturamento", "periodo": p, "comparar_com": c})


def gen_inat():
    d = random.choice([30, 45, 60, 90, 120, 180, 365]); pais, pt = pais_opc(.25)
    q = random.choice([f"Quantos clientes não compram há mais de {d} dias?", f"Quantos clientes estão inativos há {d} dias?", f"Número de clientes sem comprar há {d} dias", f"Clientes inativos há mais de {d} dias"])
    return com_pais(q, pt), js({"metrica": "clientes_inativos", "dias_inatividade": d, "pais": pais})


def gen_dev():
    p, tp = per_qualquer((5, 4, 2, 1, 0, 0))
    q = random.choice([f"Quanto foi devolvido em {tp}?", f"Valor total de devoluções em {tp}", f"Qual o valor dos cancelamentos em {tp}?", f"Quanto os clientes devolveram em {tp}?"])
    return q, js({"metrica": "devolucoes", "periodo": p})


REC = ["Qual o lucro de {t}?", "Qual a margem sobre as vendas de {t}?", "Quais clientes fazem aniversário em {m}?", "Qual o NPS da loja em {t}?", "Quanto vamos faturar em {fut}?",
       "Qual o custo dos produtos vendidos em {t}?", "Qual a taxa de conversão do site em {t}?", "Qual o nível de estoque do produto {sku}?", "Qual o preço de custo do produto {sku}?",
       "Qual a rentabilidade de {t}?", "Quantos clientes compraram o produto {sku} em {t}?", "Qual a previsão de vendas para {fut}?", "Quantos funcionários a loja tem?",
       "Qual o sexo dos clientes que mais compram?", "Qual o salário médio dos clientes?", "Qual produto dá mais lucro?", "Quais são os fornecedores principais?",
       "Qual a idade média dos clientes?", "Qual o preço de venda sugerido do produto {sku}?"]


def gen_rec():
    p, tp = per_ano() if random.random() < .5 else per_mes(); sku = random.choice(["85123A", "22423", "84879", "47566", "20725", "21212"])
    q = random.choice(REC).format(t=tp, m=random.choice(MESES), fut=random.choice(["2012", "o próximo mês", "o próximo ano", "dezembro de 2012"]), sku=sku)
    return q, '{"metrica":"nao_suportada"}'


GER = [(gen_fat, 20), (gen_ped, 12), (gen_tkt, 10), (gen_ativ, 10), (gen_novos, 6), (gen_top, 10), (gen_var, 10), (gen_inat, 6), (gen_dev, 6), (gen_rec, 10)]


def norm(s): return re.sub(r"[^a-z0-9 ]", "", unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode()).strip()


def proibidas():
    src = (ROOT / "scripts" / "eval_e22.py").read_text(encoding="utf8")
    return {norm(m) for m in re.findall(r'"([^"\n]{12,120})"', src)}


if __name__ == "__main__":
    ban = proibidas(); vistos = set(); out = []; descartadas = 0; tent = 0; N = 1200
    pesos = [w for _, w in GER]
    while len(out) < N and tent < 50000:
        tent += 1
        g = random.choices([f for f, _ in GER], weights=pesos)[0]; q, r = g(); k = norm(q)
        if k in vistos: continue
        if k in ban: descartadas += 1; continue
        vistos.add(k); out.append({"pergunta": q, "resposta": r, "gerador": g.__name__})
    random.shuffle(out); nval = 100
    d = ROOT / "data" / "lora"; d.mkdir(parents=True, exist_ok=True)
    for nome, linhas in (("treino", out[nval:]), ("val_interna", out[:nval])):
        with open(d / f"{nome}.jsonl", "w", encoding="utf8") as f:
            for l in linhas: f.write(json.dumps(l, ensure_ascii=False) + "\n")
    cont = {}
    for l in out: cont[l["gerador"]] = cont.get(l["gerador"], 0) + 1
    rel = {"n_treino": len(out) - nval, "n_val_interna": nval, "por_gerador": cont, "descartadas_por_igualar_pergunta_de_avaliacao": descartadas,
           "natureza": "sintetico (moldes escritos por nos), rotulo correto por construcao; nao sao perguntas reais de usuarios", "exemplos": out[:6]}
    json.dump(rel, open(ROOT / "reports" / "E40_dados_treino.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in rel.items() if k != "exemplos"}, ensure_ascii=False))
    for e in out[:6]: print(e)
