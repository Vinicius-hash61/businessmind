**Tabela P2-8 – Dados SINTÉTICOS de treino do LoRA por família de template**

| Família | Tipo de consulta | Exemplos | % | Palavras por pergunta (mediana) |
|---|---|---|---|---|
| gen_fat | faturamento | 228 | 20,7% | 7 |
| gen_ped | pedidos | 152 | 13,8% | 8 |
| gen_ativ | clientes ativos | 145 | 13,2% | 8 |
| gen_tkt | ticket médio | 131 | 11,9% | 10 |
| gen_top | top clientes | 124 | 11,3% | 9 |
| gen_novos | novos clientes | 90 | 8,2% | 8 |
| gen_rec | recusas (não suportada) | 72 | 6,5% | 8 |
| gen_var | variação | 61 | 5,5% | 10 |
| gen_dev | devoluções | 57 | 5,2% | 8 |
| gen_inat | inativos | 40 | 3,6% | 9 |

*Total: 1100 exemplos de treino + 100 de validação interna. Gerados por templates (lora_dados.py); 30 perguntas idênticas às de avaliação foram descartadas.*
