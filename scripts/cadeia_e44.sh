#!/bin/bash
# E44: ensino progressivo. Parte do adaptador r16fam (treinado SEM gen_var, gen_dev, gen_inat) e ensina os tipos novos
# com poucos exemplos (k por familia), com e sem "revisao" (5 exemplos de cada familia antiga). lr 1e-4, 3 epocas.
cd "$(dirname "$0")/.." && export PYTHONIOENCODING=utf-8 && PY=../.venv/Scripts/python
F='warn|Loading weights|torch_dtype|deprecated|use_cache'
NOVAS="gen_var:K,gen_dev:K,gen_inat:K"; REV="gen_fat:5,gen_ped:5,gen_tkt:5,gen_ativ:5,gen_novos:5,gen_top:5,gen_rec:5"
rodar() { tag=$1; am=$2
  echo "#### $tag ($am)"; $PY -u -I scripts/lora_hf.py treinar --epocas 3 --lr 1e-4 --r 16 --tag $tag --partir r16fam --amostra "$am" 2>&1 | grep --line-buffered -v -i -E "$F" | grep -E "^amostra|^\{'partiu" | cut -c1-500
  for c in validacao parafrase original; do echo "== $tag $c"; $PY -u -I scripts/eval_e22.py --hf lora --adaptador $tag --conjunto $c --modos so_llm 2>&1 | grep --line-buffered -v -i -E "$F" | grep -E "^so_llm|Error|Traceback" | cut -c1-900; done; }
rodar rfam_k5 "${NOVAS//K/5}"
rodar rfam_k20 "${NOVAS//K/20}"
rodar rfam_k5r "${NOVAS//K/5},$REV"
rodar rfam_k20r "${NOVAS//K/20},$REV"
rodar rfam_var20 "gen_var:20"
echo CADEIA_FIM
