#!/bin/bash
# E57: treina 3 sementes e avalia. Uso (pasta businessmind): bash scripts/cadeia_E57.sh
set -e
PY="../.venv/Scripts/python -X utf8"
for c in original validacao parafrase; do $PY scripts/eval_e22.py --sql-hf base --modos sql_livre,sql_regras --conjunto $c; done
for s in 0 1 2; do
  $PY scripts/exp_E57_lora_sql.py treinar --seed $s
  for c in original validacao parafrase; do $PY scripts/eval_e22.py --sql-hf sql_s$s --modos sql_livre --conjunto $c; done
  echo "== SEMENTE_${s}_PRONTA"
done
$PY scripts/exp_E57_lora_sql.py analisar
echo "== E57_FIM"
