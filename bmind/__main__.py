"""CLI: python -m bmind "Qual o faturamento de março de 2011?" [--modo llm+regras|so_regras|so_llm] [--sem-explicacao]"""
import argparse
import sys

from .api import BusinessMind


def main() -> int:
    ap = argparse.ArgumentParser(prog="bmind", description="Perguntas sobre vendas (UCI Online Retail II) via camada semantica, SQL somente leitura.")
    ap.add_argument("pergunta")
    ap.add_argument("--modo", default="llm+regras", choices=["llm+regras", "so_llm", "so_regras"])
    ap.add_argument("--modelo", default="qwen3:1.7b")
    ap.add_argument("--sem-explicacao", action="store_true")
    a = ap.parse_args()
    r = BusinessMind(modelo=a.modelo, modo=a.modo, explicar=not a.sem_explicacao).perguntar(a.pergunta)
    print(r.explicacao)
    if r.consulta:
        print(f"\nInterpretado por: {r.origem}\nConsulta: {r.consulta.model_dump_json(exclude_none=True)}")
        print("Critérios:\n  - " + "\n  - ".join(r.criterios))
        print(f"SQL: {r.sql}\nParâmetros: {r.parametros}")
    if r.recusa:
        print(f"[recusa: {r.recusa.codigo}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
