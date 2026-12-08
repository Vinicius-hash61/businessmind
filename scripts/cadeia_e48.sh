#!/bin/bash
# E48: RAG de exemplos (few-shot buscado nos 1100 exemplos de treino) no Qwen3-0.6B base e com o LoRA r=16. so_llm, 3 conjuntos. Espera o E47 acabar.
cd "$(dirname "$0")/.." && export PYTHONIOENCODING=utf-8 && PY=../.venv/Scripts/python
F='warn|Loading weights|torch_dtype|deprecated|use_cache'
while ! grep -q CADEIA_FIM "$1" 2>/dev/null; do sleep 60; done
rodar() { nome=$1; shift
  for c in validacao parafrase original; do echo "== $nome $c"; $PY -u -I scripts/eval_e22.py "$@" --conjunto $c --modos so_llm 2>&1 | grep --line-buffered -v -i -E "$F" | grep -E "^so_llm|Error|Traceback" | cut -c1-900; done; }
for k in 1 3 5 8; do rodar base_rag_k$k --hf base_rag --k $k; done
rodar lora_rag_k5 --hf lora_rag --k 5
echo CADEIA_FIM
