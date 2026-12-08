**Tabela E48 – Exemplos no prompt × LoRA (exemplos buscados com e5-small entre os 1.100 de treino)**

| Configuração | Exemplos buscados no prompt | Validação (24) | Paráfrase (20) | Original (36) | Recusas indevidas (soma) | Respostas a pergunta imprópria (soma) |
|---|---|---|---|---|---|---|
| base, prompt longo | 4 fixos | 6/24 | 6/20 | 18/36 | 23 | 1 |
| base, prompt curto | 0 | 0/24 | 0/20 | 0/36 | 80 | 0 |
| base + 1 exemplo | 1 | 13/24 | 8/20 | 18/36 | 29 | 0 |
| base + 3 exemplos | 3 | 19/24 | 14/20 | 23/36 | 13 | 1 |
| base + 5 exemplos | 5 | 24/24 | 14/20 | 26/36 | 8 | 1 |
| base + 8 exemplos | 8 | 22/24 | 16/20 | 29/36 | 7 | 0 |
| LoRA, prompt curto | 0 | 24/24 | 20/20 | 36/36 | 0 | 0 |
| LoRA + 5 exemplos | 5 | 23/24 | 18/20 | 30/36 | 4 | 0 |

*Todas as linhas usam o prompt curto, exceto a primeira, cujo prompt longo traz instruções, catálogo de métricas e 4 exemplos fixos. No modelo base a resposta é forçada a começar em JSON; no LoRA, não. Acertos em perguntas respondíveis (so_llm, 1 execução). Os exemplos buscados vêm do mesmo autor das perguntas de teste e há quase-duplicatas, o que favorece o RAG. Respostas a imprópria: contagem de 'respondeu_indevidamente'.*
