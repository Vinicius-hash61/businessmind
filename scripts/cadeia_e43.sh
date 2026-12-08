#!/bin/bash
# E43: robustez do LoRA r=16: 2 sementes extras (treino) e exclusao de familias de template (gen_var, gen_dev, gen_inat)
cd "$(dirname "$0")/.." && export PYTHONIOENCODING=utf-8 && PY=../.venv/Scripts/python
F='warn|Loading weights|torch_dtype|deprecated|use_cache'
rodar() { tag=$1; shift
  echo "#### $tag treino"; $PY -u -I scripts/lora_hf.py treinar --epocas 1 --r 16 --tag $tag "$@" 2>&1 | grep --line-buffered -v -i -E "$F" | tail -3 | cut -c1-400
  for c in validacao parafrase original; do echo "== $tag $c"; $PY -u -I scripts/eval_e22.py --hf lora --adaptador $tag --conjunto $c --modos so_llm 2>&1 | grep --line-buffered -v -i -E "$F" | grep -E "^so_llm|Error|Traceback" | cut -c1-900; done; }
rodar r16s1 --seed 1
rodar r16s2 --seed 2
rodar r16fam --excluir gen_var,gen_dev,gen_inat
echo CADEIA_FIM
