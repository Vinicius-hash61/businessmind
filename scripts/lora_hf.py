"""Fase 4 (LoRA) - E40. Treina um adaptador LoRA no Qwen3-0.6B para o interpretador do P2 (pergunta -> JSON) e
expoe `fazer_interpretador(modelo_hf, adaptador)` para a avaliacao (eval_e22.py --hf).
Treino e inferencia usam o MESMO prompt de sistema do interpretador com Ollama (bmind.interpret.SISTEMA), para comparar com o modelo base.
Uso: python scripts/lora_hf.py treinar [--epocas 2] [--lr 2e-4] [--r 16]
"""
import argparse, json, pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from bmind.interpret import SISTEMA, _limpar
from bmind.schema import Consulta
from pydantic import ValidationError

BASE = "Qwen/Qwen3-0.6B"
OUT = ROOT / "data" / "lora" / "adaptador_qwen3_06b_curto"


from bmind.schema import METRICAS
SISTEMA_CURTO = "Converta a pergunta em JSON de consulta (metrica, periodo, comparar_com, pais, top_n, dias_inatividade). Metricas: " + ", ".join(METRICAS) + ", nao_suportada. Responda so JSON."


def prompt(tok, pergunta, curto=True, exemplos=()):
    msgs = [{"role": "system", "content": SISTEMA_CURTO if curto else SISTEMA}]
    for ex in exemplos: msgs += [{"role": "user", "content": ex["pergunta"]}, {"role": "assistant", "content": ex["resposta"]}]  # RAG de exemplos (E48)
    return tok.apply_chat_template(msgs + [{"role": "user", "content": pergunta}], tokenize=False, add_generation_prompt=True, enable_thinking=False)


_RET = {}


def exemplos_parecidos(texto, k):
    """RAG de exemplos (E48): os k exemplos de data/lora/treino.jsonl mais parecidos com a pergunta (cosseno, multilingual-e5-small na CPU)."""
    if not k: return []
    if not _RET:
        import numpy as np
        from sentence_transformers import SentenceTransformer
        dados = [json.loads(l) for l in open(ROOT / "data/lora/treino.jsonl", encoding="utf8")]
        m = SentenceTransformer("intfloat/multilingual-e5-small", device="cpu")
        _RET.update(dados=dados, m=m, E=m.encode(["query: " + d["pergunta"] for d in dados], normalize_embeddings=True, batch_size=64), np=np)
    q = _RET["m"].encode(["query: " + texto], normalize_embeddings=True)[0]
    ix = _RET["np"].argsort(-(_RET["E"] @ q))[:k][::-1]  # o mais parecido fica por ultimo (perto da pergunta)
    return [_RET["dados"][i] for i in ix]


def treinar(epocas, lr, r, tag=None, seed=0, excluir=(), partir=None, amostra=None, variante='padrao', arquivo='treino.jsonl', val_arquivo='val_interna.jsonl'):
    OUT_ = OUT if tag is None else ROOT / "data" / "lora" / f"adaptador_{tag}"
    from peft import LoraConfig, get_peft_model
    torch.manual_seed(seed)
    tok = AutoTokenizer.from_pretrained(BASE)
    modelo = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.float32).cuda()
    modelo.gradient_checkpointing_enable(); modelo.enable_input_require_grads()
    estado = OUT_ / "estado.json"; passo0 = 0
    if partir and not estado.exists():  # ensino progressivo: continua de um adaptador ja treinado
        from peft import PeftModel
        modelo = PeftModel.from_pretrained(modelo, ROOT / 'data' / 'lora' / f'adaptador_{partir}', is_trainable=True); print('PARTINDO de', partir, flush=True)
    elif estado.exists():  # retomada apos queda
        from peft import PeftModel
        passo0 = json.load(open(estado))["passo"]; modelo = PeftModel.from_pretrained(modelo, OUT_, is_trainable=True); print("RETOMANDO do passo", passo0, flush=True)
    else:
        alvos = ["q_proj", "k_proj", "v_proj", "o_proj"] + ([] if variante == "atencao" else ["gate_proj", "up_proj", "down_proj"])  # variante atencao: sem MLP
        modelo = get_peft_model(modelo, LoraConfig(r=r, lora_alpha=2 * r, lora_dropout=0.05, target_modules=alvos, task_type="CAUSAL_LM", use_dora=(variante == "dora")))
    n_tr = sum(p.numel() for p in modelo.parameters() if p.requires_grad); n_tot = sum(p.numel() for p in modelo.parameters())
    dados = [json.loads(l) for l in open(ROOT / "data/lora" / arquivo, encoding="utf8")]
    if amostra:  # "gen_var:10,gen_fat:5": primeiros n exemplos de cada familia (ensino progressivo com poucos exemplos)
        qt = {k: int(v) for k, v in (x.split(":") for x in amostra.split(","))}; cont = {}; novo = []
        for d in dados:
            g = d["gerador"]
            if cont.get(g, 0) < qt.get(g, 0): novo.append(d); cont[g] = cont.get(g, 0) + 1
        dados = novo; print("amostra", cont, "-> n_treino", len(dados), flush=True)
    if excluir: dados = [d for d in dados if d["gerador"] not in excluir]; print("excluidos", excluir, "-> n_treino", len(dados), flush=True)
    val = [json.loads(l) for l in open(ROOT / "data/lora" / val_arquivo, encoding="utf8")]

    def tensor(ex):
        p = tok(prompt(tok, ex["pergunta"], True), add_special_tokens=False)["input_ids"]; a = tok(ex["resposta"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        return torch.tensor(p + a), torch.tensor([-100] * len(p) + a)

    opt = torch.optim.AdamW([p for p in modelo.parameters() if p.requires_grad], lr=lr, weight_decay=0.0)
    acum = 8; passos_tot = epocas * len(dados) // acum; passo = passo0; log = []; t0 = time.time()
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 10) * max(0.0, 1 - s / max(1, passos_tot)))
    modelo.train()
    for ep in range(epocas):
        g = torch.Generator().manual_seed(ep + 1000 * seed); ordem = torch.randperm(len(dados), generator=g).tolist(); soma = 0.0; k = 0
        for i, ix in enumerate(ordem):
            if ep * len(dados) + i < passo0 * acum: continue
            x, y = tensor(dados[ix])
            with torch.autocast("cuda", dtype=torch.float16):
                loss = modelo(input_ids=x[None].cuda(), labels=y[None].cuda()).loss
            (loss / acum).backward(); soma += loss.item(); k += 1
            if (i + 1) % acum == 0:
                torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0); opt.step(); sched.step(); opt.zero_grad(); passo += 1
                if passo % 25 == 0:
                    OUT_.mkdir(parents=True, exist_ok=True); modelo.save_pretrained(OUT_); json.dump({"passo": passo}, open(estado, "w"))
                if passo % 10 == 0:
                    log.append({"epoca": ep + 1, "passo": passo, "loss_media": round(soma / k, 4), "s": round(time.time() - t0)}); print(log[-1], flush=True); soma = 0.0; k = 0
    modelo.eval(); vl = 0.0
    with torch.no_grad():
        for ex in val:
            x, y = tensor(ex)
            with torch.autocast("cuda", dtype=torch.float16): vl += modelo(input_ids=x[None].cuda(), labels=y[None].cuda()).loss.item()
    OUT_.mkdir(parents=True, exist_ok=True); modelo.save_pretrained(OUT_)
    rel = {"variante": variante, "partiu_de": partir, "amostra": amostra, "seed": seed, "excluidos": list(excluir), "base": BASE, "epocas": epocas, "lr": lr, "r": r, "alpha": 2 * r, "n_treino": len(dados), "parametros_treinaveis": n_tr, "parametros_total": n_tot,
           "pct_treinavel": round(100 * n_tr / n_tot, 3), "segundos": round(time.time() - t0), "loss_val_interna": round(vl / len(val), 4), "curva": log,
           "gpu": torch.cuda.get_device_name(0), "vram_pico_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2)}
    json.dump(rel, open(ROOT / ("reports/E40_treino.json" if tag is None else f"reports/E42_treino_{tag}.json"), "w"), indent=1); print({k: v for k, v in rel.items() if k != "curva"})


def fazer_interpretador(adaptador=None, base=BASE, curto=True, forcar_json=None, k_exemplos=0):
    """forcar_json: comeca a resposta com "{" (equivale ao format=json do Ollama). Padrao: ligado so para o base (o LoRA aprendeu o formato)."""
    if forcar_json is None: forcar_json = adaptador is None
    """Retorna funcao (texto, modelo) -> (Consulta|None, info), compativel com bmind.interpret.interpretar_llm."""
    tok = AutoTokenizer.from_pretrained(base)
    m = AutoModelForCausalLM.from_pretrained(base, torch_dtype=torch.float32).cuda()
    if adaptador:
        from peft import PeftModel
        m = PeftModel.from_pretrained(m, adaptador).merge_and_unload()
    m.eval()

    def interpretar(texto, modelo=None, timeout=0):
        t0 = time.time(); ids = tok(prompt(tok, texto, curto, exemplos_parecidos(texto, k_exemplos)) + ("{" if forcar_json else ""), return_tensors="pt", add_special_tokens=False).to("cuda")
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
            out = m.generate(**ids, max_new_tokens=160, do_sample=False, pad_token_id=tok.eos_token_id)
        bruto = ("{" if forcar_json else "") + tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        info = {"bruto": bruto, "segundos": round(time.time() - t0, 2), "modelo": "hf:" + ("lora" if adaptador else "base") + ("_curto" if curto else "_longo") + (f"_rag{k_exemplos}" if k_exemplos else "")}
        try:
            d = _limpar(json.loads(bruto))
            if not isinstance(d, dict): raise ValueError("JSON nao e objeto")
            if d.get("metrica") == "nao_suportada": info["erro"] = "llm_nao_suportada"; return None, info
            return Consulta.model_validate(d), info
        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            info["erro"] = f"{type(e).__name__}: {str(e).splitlines()[0][:150]}"; return None, info
    return interpretar


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["treinar"]); ap.add_argument("--epocas", type=int, default=1); ap.add_argument("--lr", type=float, default=2e-4); ap.add_argument("--r", type=int, default=16); ap.add_argument("--tag", default=None); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--excluir", default=""); ap.add_argument("--partir", default=None); ap.add_argument("--amostra", default=None); ap.add_argument("--variante", default="padrao", choices=["padrao", "atencao", "dora"]); ap.add_argument("--dados", default="treino.jsonl")
    a = ap.parse_args(); treinar(a.epocas, a.lr, a.r, a.tag, a.seed, tuple(x for x in a.excluir.split(',') if x), a.partir, a.amostra, a.variante, a.dados)
