**Tabela E56 – LoRA contra o modelo base, pergunta a pergunta (análise posterior).**

| Conjunto | Base com | n | LoRA | Base | Só LoRA acerta | Só base acerta | p |
|---|---|---|---|---|---|---|---|
| original | prompt longo (4 exemplos fixos) | 36 | 36 | 18 | 18 | 0 | 7.6e-06 |
| original | prompt curto, 0 | 36 | 36 | 0 | 36 | 0 | 2.9e-11 |
| original | +1 exemplo | 36 | 36 | 18 | 18 | 0 | 7.6e-06 |
| original | +3 exemplos | 36 | 36 | 23 | 13 | 0 | 0.00024 |
| original | +5 exemplos | 36 | 36 | 26 | 10 | 0 | 0.002 |
| original | +8 exemplos | 36 | 36 | 29 | 7 | 0 | 0.016 |
| parafrase | prompt longo (4 exemplos fixos) | 20 | 20 | 6 | 14 | 0 | 0.00012 |
| parafrase | prompt curto, 0 | 20 | 20 | 0 | 20 | 0 | 1.9e-06 |
| parafrase | +1 exemplo | 20 | 20 | 8 | 12 | 0 | 0.00049 |
| parafrase | +3 exemplos | 20 | 20 | 14 | 6 | 0 | 0.031 |
| parafrase | +5 exemplos | 20 | 20 | 14 | 6 | 0 | 0.031 |
| parafrase | +8 exemplos | 20 | 20 | 16 | 4 | 0 | 0.12 |
| validacao | prompt longo (4 exemplos fixos) | 24 | 24 | 6 | 18 | 0 | 7.6e-06 |
| validacao | prompt curto, 0 | 24 | 24 | 0 | 24 | 0 | 1.2e-07 |
| validacao | +1 exemplo | 24 | 24 | 13 | 11 | 0 | 0.00098 |
| validacao | +3 exemplos | 24 | 24 | 19 | 5 | 0 | 0.062 |
| validacao | +5 exemplos | 24 | 24 | 24 | 0 | 0 | 1 |
| validacao | +8 exemplos | 24 | 24 | 22 | 2 | 0 | 0.5 |

*McNemar exato, sem correção para as várias comparações. Uma execução por configuração; conjuntos não independentes; mesmo autor.*
