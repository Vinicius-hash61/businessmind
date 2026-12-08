"""Pipeline completo do P2: pergunta -> guardas -> interpretacao (LLM, plano B regras) -> SQL parametrizado somente leitura -> explicacao."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import time
import urllib.request
from dataclasses import dataclass, field

from . import regras
from .interpret import OLLAMA, interpretar_llm
from .schema import Consulta, Recusa
from .semantic import compilar, conectar_somente_leitura, executar, normalizar_pais

DB = pathlib.Path(__file__).resolve().parent.parent / "data" / "retail.db"


@dataclass
class Resposta:
    pergunta: str
    origem: str                         # 'llm' | 'regras' | 'recusa'
    consulta: Consulta | None = None
    recusa: Recusa | None = None
    resultado: dict | None = None
    sql: str | None = None
    parametros: tuple | None = None
    criterios: list[str] = field(default_factory=list)
    explicacao: str = ""
    info: dict = field(default_factory=dict)


def fmt_valor(metrica: str, v) -> str:
    if v is None:
        return "sem dados no período"
    if metrica in ("faturamento", "ticket_medio", "devolucoes"):
        return "£ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if metrica == "variacao_faturamento":
        return f"{v:+.2f}%".replace(".", ",")
    return f"{int(round(v)):,}".replace(",", ".")


class BusinessMind:
    def __init__(self, db: pathlib.Path = DB, modelo: str = "qwen3:1.7b", modo: str = "llm+regras", explicar: bool = True):
        """modo: 'llm+regras' (LLM com plano B), 'so_llm' ou 'so_regras'."""
        self.con = conectar_somente_leitura(db)
        self.modelo, self.modo, self.explicar = modelo, modo, explicar
        self.referencia = dt.date.fromisoformat(self.con.execute("SELECT MAX(data) FROM vendas").fetchone()[0])
        self.minimo = dt.date.fromisoformat(self.con.execute("SELECT MIN(data) FROM vendas").fetchone()[0])
        self.paises = [r[0] for r in self.con.execute("SELECT DISTINCT pais FROM vendas")]

    def _llm(self, texto: str):
        try:
            return interpretar_llm(texto, self.modelo)
        except Exception as e:  # Ollama fora do ar etc.
            return None, {"erro": f"{type(e).__name__}: {e}"}

    def _equivalentes(self, a: Consulta, b: Consulta) -> bool:
        """Duas leituras sao equivalentes se geram a mesma consulta efetiva (campos irrelevantes para a metrica sao ignorados)."""
        def chave(c: Consulta):
            pais = normalizar_pais(c.pais, self.paises) if c.pais else None
            per = lambda p: None if p is None else p.limites(self.referencia, self.minimo)
            comp = compilar(c, self.referencia, self.minimo, pais)
            return (comp.sql, comp.params)
        try:
            return chave(a) == chave(b)
        except Exception:
            return False

    def perguntar(self, texto: str) -> Resposta:
        t0 = time.time()
        r = Resposta(pergunta=texto, origem="recusa")
        if (rec := regras.guardas(texto)):
            r.recusa = rec; r.explicacao = f"Não posso responder: {rec.motivo}."; return r
        if (rec := regras.lugar_desconhecido(texto, self.paises)):
            r.recusa = rec; r.explicacao = f"Não há dados: {rec.motivo}."; return r
        consulta = None
        if self.modo == "regras+llm":      # regras primeiro; LLM so como reserva quando as regras nao entendem
            res = regras.interpretar(texto, self.paises)
            if isinstance(res, Consulta):
                consulta, r.origem = res, "regras"
            else:
                consulta, r.info["llm"] = self._llm(texto)
                if consulta:
                    r.origem = "llm"
                else:
                    r.recusa = res; r.explicacao = f"Não entendi a pergunta: {res.motivo}."; return r
        elif self.modo == "cruzado":       # LLM e regras leem a pergunta; se divergirem, pede confirmacao em vez de arriscar
            c_llm, r.info["llm"] = self._llm(texto)
            res = regras.interpretar(texto, self.paises); c_reg = res if isinstance(res, Consulta) else None
            if c_llm and c_reg and not self._equivalentes(c_llm, c_reg):
                r.info["divergencia"] = {"llm": c_llm.model_dump(mode="json", exclude_none=True), "regras": c_reg.model_dump(mode="json", exclude_none=True)}
                r.recusa = Recusa(codigo="nao_entendida", motivo="duas leituras da pergunta divergem; reformule ou confirme período, país e métrica")
                r.explicacao = "Não tenho certeza de como interpretar: " + r.recusa.motivo + "."; return r
            consulta = c_reg or c_llm
            r.origem = "regras" if c_reg else "llm"
        elif self.modo in ("llm+regras", "so_llm"):
            consulta, r.info["llm"] = self._llm(texto)
            if consulta:
                r.origem = "llm"
        if consulta is None and self.modo in ("llm+regras", "so_regras", "cruzado"):
            res = regras.interpretar(texto, self.paises)
            if isinstance(res, Recusa):
                r.recusa = res; r.explicacao = f"Não entendi a pergunta: {res.motivo}."; return r
            consulta, r.origem = res, "regras"
        if consulta is None:
            r.recusa = Recusa(codigo="nao_entendida", motivo="o interpretador não produziu uma consulta válida"); r.explicacao = "Não entendi a pergunta."; return r
        pais_db = None
        if consulta.pais:
            pais_db = normalizar_pais(consulta.pais, self.paises)
            if pais_db is None:
                r.recusa = Recusa(codigo="pais_desconhecido", motivo=f"país '{consulta.pais}' não existe no dataset"); r.explicacao = f"Não há dados do país '{consulta.pais}'."; return r
        comp = compilar(consulta, self.referencia, self.minimo, pais_db)
        r.consulta, r.sql, r.parametros, r.criterios = consulta, comp.sql, comp.params, comp.criterios
        r.resultado = executar(self.con, comp)
        r.explicacao = self._explicar(r)
        r.info["segundos_total"] = round(time.time() - t0, 2)
        return r

    def listar_inativos(self, dias: int = 90, limite: int = 5000) -> list[dict]:
        """Lista (cliente_id, pais, ultima_compra) dos clientes inativos. SQL fixo e parametrizado; usada pela acao de exportacao do P3."""
        corte = (self.referencia - dt.timedelta(days=dias)).isoformat()
        cur = self.con.execute("SELECT cliente_id, pais, ultima_compra FROM clientes WHERE ultima_compra < ? ORDER BY ultima_compra DESC, cliente_id LIMIT ?", (corte, limite))
        return [dict(r) for r in cur.fetchall()]

    # ---- explicacao: o LLM recebe SO os numeros calculados; se citar numero que nao existe, usa o modelo de texto fixo ----
    def _texto_fixo(self, r: Resposta) -> str:
        m, res = r.consulta.metrica, r.resultado
        if "linhas" in res:
            linhas = "; ".join(f"cliente {l['cliente_id']} ({l['pais']}): {fmt_valor('faturamento', l['faturamento'])}" for l in res["linhas"])
            return f"{m}: {linhas}. Critérios: {' | '.join(r.criterios)}."
        extra = f" (atual {fmt_valor('faturamento', res['atual'])}, base {fmt_valor('faturamento', res['base'])})" if m == "variacao_faturamento" and res.get("base") else ""
        return f"{m}: {fmt_valor(m, res['valor'])}{extra}. Critérios: {' | '.join(r.criterios)}."

    def _explicar(self, r: Resposta) -> str:
        fixo = self._texto_fixo(r)
        if not self.explicar:
            return fixo
        dados = json.dumps({"metrica": r.consulta.metrica, "resultado": r.resultado, "criterios": r.criterios}, ensure_ascii=False, default=str)
        corpo = {"model": self.modelo, "stream": False, "think": False, "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": 200},
                 "messages": [{"role": "system", "content": "Explique o resultado em 1 a 3 frases em português do Brasil. Use SOMENTE os números fornecidos, sem inventar nem recalcular. Mencione o período e os critérios. Moeda: libra esterlina (£)."},
                              {"role": "user", "content": f"Pergunta: {r.pergunta}\nDados: {dados}"}]}
        try:
            txt = json.load(urllib.request.urlopen(urllib.request.Request(OLLAMA, json.dumps(corpo).encode(), {"Content-Type": "application/json"}), timeout=120))["message"]["content"].strip()
        except Exception:
            return fixo
        permitidos = set(re.findall(r"\d+", dados)) | set(re.findall(r"\d+", fixo))
        inventados = [n for n in re.findall(r"\d+", txt) if n not in permitidos]
        if inventados:
            r.info["explicacao_rejeitada"] = {"numeros_inventados": inventados, "texto": txt}
            return fixo
        return txt
