# E57 – LoRA treinado para escrever a consulta (protocolo, gravado antes dos resultados, 29/11/2026)

**Pergunta.** Com o mesmo modelo (Qwen3 0,6B) e os mesmos 1.100 exemplos, treinar para escrever a consulta SQL alcança o mesmo acerto que treinar para só entender o pedido?

**Desenho 2 × 2.** {sem treino, com LoRA} × {entende o pedido (já medido, E22/E40/E48), escreve a consulta (E57)}.

**Dados de treino.** Os mesmos exemplos de `data/lora/treino.jsonl`. A resposta JSON de cada um é convertida em SQL a partir do compilador (`bmind/semantic.py`); `nao_suportada` vira `SELECT 'NAO_SUPORTADA'`. Cada SQL é executada e comparada com o resultado do compilador antes do treino.

**Treino.** Mesmos hiperparâmetros do E40 (1 época, lr 2e-4, r 16). Três sementes (0, 1, 2); todas são relatadas.

**Avaliação.** `scripts/eval_e22.py`, mesmos três conjuntos (36 + 20 + 24 = 80 respondíveis), mesmo gabarito, temperatura 0. Sem treino: instrução com o esquema, e também esquema + regras de negócio. Com treino: instrução com o esquema.

**Medida principal.** Acertos nas 80 respondíveis. Comparação pareada (McNemar exato) entre LoRA-consulta e LoRA-pedido, por semente.

**Leitura definida antes.**
- LoRA-consulta pior que LoRA-pedido com p < 0,05 nas três sementes: apoio a "mesmo treinada, melhor a IA só entender o pedido".
- Sem diferença com p < 0,05: não se pode afirmar que um desenho acerta mais depois do treino.
- LoRA-consulta melhor: a tese muda.

**Diferenças entre os desenhos que ficam declaradas.** O desenho do pedido tem travas programadas de recusa; a consulta livre não tem. A instrução de cada desenho é diferente. No modelo base do desenho do pedido a resposta é forçada a começar em JSON; na consulta, não. Treino e perguntas criados no próprio projeto.
