#!/bin/bash
# Retomada do E57 depois da interrupcao na semente 1 (original ja avaliada). Pasta businessmind.
set -e
PY="../.venv/Scripts/python -X utf8"
for c in validacao parafrase; do $PY scripts/eval_e22.py --sql-hf sql_s1 --modos sql_livre --conjunto $c; done
echo "== SEMENTE_1_PRONTA"
$PY scripts/exp_E57_lora_sql.py treinar --seed 2
for c in original validacao parafrase; do $PY scripts/eval_e22.py --sql-hf sql_s2 --modos sql_livre --conjunto $c; done
echo "== SEMENTE_2_PRONTA"
$PY scripts/exp_E57_lora_sql.py analisar
echo "== E57_FIM"
