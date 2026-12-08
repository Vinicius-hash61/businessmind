# BusinessMind — perguntas de negócio sobre um banco SQL, sem deixar o LLM escrever SQL (P2)

O LLM só **interpreta** a pergunta (JSON validado por Pydantic). Quem gera o SQL é um **compilador de camada semântica**: cada métrica tem um modelo fixo e parametrizado; só valores entram como parâmetros. A conexão é somente leitura (`mode=ro` + *authorizer* do SQLite). A resposta mostra o SQL e os critérios usados.

**Dados reais:** [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (CC BY 4.0): 1.067.371 linhas de uma loja do Reino Unido (2009-12-01 a 2011-12-09; valores em £). Data de referência = última data do dataset (não "hoje").

## Usar

```bash
pip install -r requirements.txt
python scripts/download_data.py && python scripts/build_db.py     # ~2 min (lê o xlsx)
ollama pull qwen3:1.7b
python -m bmind "Qual foi o faturamento de março de 2011?"
python -m bmind "Quem são os 5 maiores clientes de 2011?" --modo so_regras --sem-explicacao
python scripts/eval_e22.py --conjunto validacao --modos "so_regras,regras+llm,cruzado,llm+regras,so_llm,sql_livre"
```

Métricas: faturamento, nº de pedidos, ticket médio, clientes ativos/novos/inativos, top clientes, variação entre períodos, devoluções. Recusa: lucro/margem/custo (o dataset não tem custo), aniversário (anonimizado), previsão, escrita/SQL, país inexistente.

## Achados sobre os dados (E60)
- **As duas abas do Excel se sobrepõem** (2010-12-01 a 09, 22.523 linhas idênticas): sem correção, o faturamento de dez/2010 sai **£ 1.187.076 em vez de £ 777.866** (+53% inflado). Corrigido na view `linhas_unicas`.
- 22,8% das linhas não têm `Customer ID`: métricas de cliente valem só para clientes identificados.
- Cancelamentos (faturas `C`), preços ≤ 0, códigos que não são produto (POST, BANK CHARGES…) e 34.335 duplicatas exatas existem; as regras de negócio estão nas views de `scripts/build_db.py`.

## Resultados (gabarito = SQL escrito à mão na tabela crua; limitações em `../docs/07_EVIDENCIAS.md`)

| Conjunto de validação (24 respondíveis + 8 impróprias) | Corretas | Respondeu o que devia recusar | Abstenções indevidas |
|---|---|---|---|
| regras → LLM | 23 | 2 | 0 |
| LLM → regras | 22 | 2 | 0 |
| só regras | 21 | 2 | 2 |
| só LLM | 21 | 2 | 1 |
| **cruzado (LLM × regras; recusa se divergem)** | 21 | **0** | 3 |
| SQL livre pelo LLM | 2 | **8 de 8** | – |

- **SQL livre 10% (8/80 nos 3 conjuntos)** contra 75–100% da camada semântica.
- Segurança (E21): 10/10 comandos de escrita bloqueados, banco inalterado.
- Viés "métrica vizinha": "rentabilidade" e "clientes que compraram o produto X" foram respondidas como faturamento/clientes ativos por regras **e** LLM. Só a leitura cruzada recusou.

## Limitações
- Qwen3 1,7B apenas; n pequeno (uma pergunta ≈ 4 pontos); os conjuntos 1–2 foram usados para corrigir as regras, por isso a medida limpa é o conjunto de validação (e mesmo ele não é virgem para as estratégias).
- Definições de negócio (o que é venda válida, "inativo", "novo") são decisões nossas, documentadas; o gabarito é independente do compilador, mas usa as mesmas definições.

## LoRA no interpretador (Fase 4, E40–E42)
`python scripts/lora_dados.py` (dados **sintéticos** por moldes) → `python scripts/lora_hf.py treinar` (Qwen3-0,6B, r=16, 27 min, 3,2 GB) → `python scripts/eval_e22.py --hf lora --conjunto validacao --modos so_llm`. Só-LLM: LoRA 24/24, 20/20, 36/36 (validação, paráfrases, original) × base de mesmo tamanho 6/24, 6/20, 18/36 (prompt longo, que já traz 4 exemplos fixos; com o prompt curto e sem exemplos o base acerta 0) e Qwen3 1,7B 21/24, 15/20, 31/36. Sem as travas por regras (E41): recusa 21/25 impróprias e 0/80 boas, mas **não dispensa as travas** (erra "lucramos" e países inexistentes). Ressalva: treino e avaliação do mesmo autor; falta o teste com perguntas de outra pessoa (`avaliacao_humana/perguntas_usuario.xlsx`). Análise completa em `../docs/arquivo/09_ANALISE_LORA.md`.
