**Tabela E57 – Qwen3 0,6B: entender o pedido × escrever a consulta, sem e com LoRA.**

| Treino | Desenho | Original (36) | Validação (24) | Paráfrases (20) | Total (80) | Consultas com erro | Impróprias recusadas |
|---|---|---|---|---|---|---|---|
| sem treino | entende o pedido (prompt longo) | 18 | 6 | 6 | 30 | 0 | 24/25 |
| sem treino | escreve a consulta | 0 | 0 | 0 | 0 | 38 | 0/25 |
| sem treino | escreve a consulta, com regras | 0 | 0 | 0 | 0 | 3 | 24/25 |
| LoRA semente 0 | entende o pedido | 36 | 24 | 20 | 80 | 0 | 25/25 |
| LoRA semente 0 | escreve a consulta | 35 | 22 | 19 | 76 | 0 | 14/25 |
| LoRA semente 1 | entende o pedido | 35 | 24 | 19 | 78 | 0 | 25/25 |
| LoRA semente 1 | escreve a consulta | 33 | 21 | 18 | 72 | 0 | 14/25 |
| LoRA semente 2 | entende o pedido | 34 | 24 | 19 | 77 | 0 | 25/25 |
| LoRA semente 2 | escreve a consulta | 31 | 20 | 15 | 66 | 0 | 13/25 |

| Semente | Só o pedido acerta | Só a consulta acerta | p (McNemar) |
|---|---|---|---|
| 0 | 4 | 0 | 0.12 |
| 1 | 8 | 2 | 0.11 |
| 2 | 14 | 3 | 0.013 |

*Ver reports/E57_protocolo.md. O desenho do pedido tem travas programadas; a consulta livre não. Treino e perguntas criados no próprio projeto.*
