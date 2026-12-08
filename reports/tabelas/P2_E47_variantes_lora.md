**Tabela E47 – Variantes de LoRA no Qwen3-0.6B (1 época, semente 0, 1100 exemplos)**

| Variante | Parâmetros treináveis | Treino (s) | Validação (24) | Paráfrase (20) | Original (36) | Impróprias recusadas (E41) | Respondíveis recusadas (E41) |
|---|---|---|---|---|---|---|---|
| padrao (r=16, atenção+MLP) | 1,67% | ~2.000 | 24/24 | 20/20 | 36/36 | 21/25 | 0/80 |
| só atenção (q,k,v,o) | 0,76% | 2090 | 24/24 | 19/20 | 35/36 | 21/25 | 2/80 |
| DoRA (atenção+MLP) | 1,72% | 4486 | 24/24 | 20/20 | 36/36 | 21/25 | 0/80 |

*Acertos em perguntas respondíveis (so_llm). Três conjuntos do mesmo autor, n pequeno; uma semente; diferenças de 1 pergunta não são distinguíveis de ruído (ver E43).*
