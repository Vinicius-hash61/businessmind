"""Interpretador LLM (Qwen3 via Ollama): pergunta -> JSON -> Consulta validada. O LLM NUNCA escreve SQL."""
from __future__ import annotations

import json
import time
import urllib.request

from pydantic import ValidationError

from .schema import METRICAS, Consulta
from .semantic import CATALOGO

OLLAMA = "http://localhost:11434/api/chat"

SISTEMA = (
    "Você converte perguntas de negócio em um JSON de consulta. Responda APENAS com JSON válido.\n"
    "Campos: metrica (uma de: " + ", ".join(METRICAS) + "), periodo, comparar_com (só em variacao_faturamento), pais (nome do país, opcional), "
    "top_n (só em top_clientes), dias_inatividade (só em clientes_inativos).\n"
    "Formatos de periodo: {\"tipo\":\"mes\",\"ano\":2011,\"mes\":3} | {\"tipo\":\"ano\",\"ano\":2010} | {\"tipo\":\"trimestre\",\"ano\":2011,\"trimestre\":1} | "
    "{\"tipo\":\"intervalo\",\"inicio\":\"2011-06-01\",\"fim\":\"2011-06-30\"} | {\"tipo\":\"ultimos_dias\",\"dias\":30} | {\"tipo\":\"tudo\"}.\n"
    "Os dados vão de 2009-12-01 a 2011-12-09. Em variacao_faturamento, periodo = período mais recente e comparar_com = período base (mais antigo).\n"
    "Métricas:\n" + "\n".join(f"- {k}: {v}" for k, v in CATALOGO.items()) + "\n"
    "Se a pergunta pedir algo fora dessas métricas, responda {\"metrica\":\"nao_suportada\"}.\n"
    "Exemplos:\n"
    "P: Qual o faturamento de março de 2011?\nR: {\"metrica\":\"faturamento\",\"periodo\":{\"tipo\":\"mes\",\"ano\":2011,\"mes\":3}}\n"
    "P: Quem são os 5 maiores clientes da Alemanha em 2010?\nR: {\"metrica\":\"top_clientes\",\"periodo\":{\"tipo\":\"ano\",\"ano\":2010},\"pais\":\"Alemanha\",\"top_n\":5}\n"
    "P: Qual a variação do faturamento de janeiro para fevereiro de 2011?\nR: {\"metrica\":\"variacao_faturamento\",\"periodo\":{\"tipo\":\"mes\",\"ano\":2011,\"mes\":2},"
    "\"comparar_com\":{\"tipo\":\"mes\",\"ano\":2011,\"mes\":1}}\n"
    "P: Quantos clientes não compram há mais de 120 dias?\nR: {\"metrica\":\"clientes_inativos\",\"dias_inatividade\":120}"
)


def _limpar(o):
    """Remove campos nulos que o modelo costuma emitir."""
    if isinstance(o, dict):
        return {k: _limpar(v) for k, v in o.items() if v is not None}
    return o


def interpretar_llm(texto: str, modelo: str = "qwen3:1.7b", timeout: int = 120) -> tuple[Consulta | None, dict]:
    """Retorna (Consulta ou None, info). None = JSON invalido, metrica fora do catalogo ou 'nao_suportada'."""
    corpo = {"model": modelo, "stream": False, "think": False, "format": "json",
             "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": 300},
             "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": texto}]}
    t0 = time.time()
    r = json.load(urllib.request.urlopen(urllib.request.Request(OLLAMA, json.dumps(corpo).encode(), {"Content-Type": "application/json"}), timeout=timeout))
    bruto = r["message"]["content"]
    info = {"bruto": bruto, "segundos": round(time.time() - t0, 2), "modelo": modelo}
    try:
        d = _limpar(json.loads(bruto))
        if not isinstance(d, dict):
            raise ValueError("JSON nao e objeto")
        if d.get("metrica") == "nao_suportada":
            info["erro"] = "llm_nao_suportada"; return None, info
        return Consulta.model_validate(d), info
    except (json.JSONDecodeError, ValidationError, ValueError) as e:
        info["erro"] = f"{type(e).__name__}: {str(e).splitlines()[0][:150]}"
        return None, info
