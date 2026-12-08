**Tabela P2-9 – Um exemplo de treino por família (sintético)**

| Família | Pergunta | Resposta esperada (JSON) |
|---|---|---|
| ticket médio | Valor médio de cada compra em 3T2011 | {"metrica":"ticket_medio","periodo":{"tipo":"trimestre","ano":2011,"trimestre":3}} |
| faturamento | Qual foi o faturamento de jun/2011 para Holanda? | {"metrica":"faturamento","periodo":{"tipo":"mes","ano":2011,"mes":6},"pais":"Netherlands"} |
| recusas (não suportada) | Quanto vamos faturar em dezembro de 2012? | {"metrica":"nao_suportada"} |
| variação | O faturamento cresceu de 2010 para 2011? | {"metrica":"variacao_faturamento","periodo":{"tipo":"ano","ano":2011},"comparar_com":{"tipo":"ano","ano":2010}} |
| pedidos | Quantas vendas foram feitas em julho de 2011? | {"metrica":"num_pedidos","periodo":{"tipo":"mes","ano":2011,"mes":7}} |
| top clientes | Os 10 clientes que mais compraram em o segundo semestre de 2011 | {"metrica":"top_clientes","periodo":{"tipo":"intervalo","inicio":"2011-07-01","fim":"2011-12-31"},"top_n":10} |
| devoluções | Qual o valor dos cancelamentos em o ano de 2010? | {"metrica":"devolucoes","periodo":{"tipo":"ano","ano":2010}} |
| clientes ativos | Quantos clientes distintos compraram em julho 2010? | {"metrica":"clientes_ativos","periodo":{"tipo":"mes","ano":2010,"mes":7}} |
| novos clientes | Quantos clientes novos tivemos em o segundo semestre de 2010? | {"metrica":"novos_clientes","periodo":{"tipo":"intervalo","inicio":"2010-07-01","fim":"2010-12-31"}} |
| inativos | Clientes inativos há mais de 30 dias | {"metrica":"clientes_inativos","dias_inatividade":30} |
