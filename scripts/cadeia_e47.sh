#!/bin/bash
# E47: variantes de LoRA com r=16, semente 0, 1 epoca: so atencao (sem MLP) e DoRA. Espera o E44 acabar (um treino por vez).
cd "$(dirname "$0")/.." && export PYTHONIOENCODING=utf-8 && PY=../.venv/Scripts/python
F='warn|Loading weights|torch_dtype|deprecated|use_cache'
E44OUT="$1"
while ! grep -q CADEIA_FIM "$E44OUT" 2>/dev/null; do sleep 60; done
rodar() { tag=$1; shift
  echo "#### $tag treino"; $PY -u -I scripts/lora_hf.py treinar --epocas 1 --r 16 --tag $tag "$@" 2>&1 | grep --line-buffered -v -i -E "$F" | tail -3 | cut -c1-500
  for c in validacao parafrase original; do echo "== $tag $c"; $PY -u -I scripts/eval_e22.py --hf lora --adaptador $tag --conjunto $c --modos so_llm 2>&1 | grep --line-buffered -v -i -E "$F" | grep -E "^so_llm|Error|Traceback" | cut -c1-900; done
  echo "== $tag E41"; $PY -u -I scripts/exp_E41_lora_sem_travas.py $tag 2>&1 | grep --line-buffered -E "^lora|Error|Traceback" | tail -1 | cut -c1-700; }
rodar rv_atencao --variante atencao
rodar rv_dora --variante dora
echo CADEIA_FIM
