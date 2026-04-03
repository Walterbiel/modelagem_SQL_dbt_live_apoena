-- ============================================
-- Exercícios — Básico
-- Modelagem de Dados com SQL e DBT
-- ============================================
-- Dica: consulte os modelos em dbt_vendas/models/olap/
-- Todos os exercícios usam o schema olap (Star Schema pronto)
-- ============================================


-- ─────────────────────────────────────────
-- Exercício 1
-- ─────────────────────────────────────────
-- Contexto: o gerente quer saber quais clientes compraram e em qual cidade.
-- Tarefa: liste o nome de todos os clientes que aparecem na tabela fato,
--         com a cidade de cada um.
-- Resultado esperado: 4 clientes distintos com suas cidades.

-- SEU CÓDIGO AQUI:


-- GABARITO:
-- select distinct
--     dc.nome_cliente,
--     dc.cidade
-- from olap.fct_pedidos f
-- join olap.dim_cliente dc on f.sk_cliente = dc.sk_cliente
-- order by dc.nome_cliente;


-- ─────────────────────────────────────────
-- Exercício 2
-- ─────────────────────────────────────────
-- Contexto: o time de marketing quer saber quais produtos foram vendidos.
-- Tarefa: liste todos os produtos que aparecem na fct_pedidos,
--         com o nome da categoria de cada um.
-- Resultado esperado: lista de produtos com categoria.

-- SEU CÓDIGO AQUI:


-- GABARITO:
-- select distinct
--     dp.nome_produto,
--     dp.nome_categoria
-- from olap.fct_pedidos f
-- join olap.dim_produto dp on f.sk_produto = dp.sk_produto
-- order by dp.nome_categoria, dp.nome_produto;


-- ─────────────────────────────────────────
-- Exercício 3
-- ─────────────────────────────────────────
-- Contexto: o financeiro quer o total geral de receita do período.
-- Tarefa: calcule a soma de valor_total_item da fct_pedidos,
--         excluindo pedidos com status 'CANCELADO'.
-- Resultado esperado: um único número (a receita total).

-- SEU CÓDIGO AQUI:


-- GABARITO:
-- select
--     sum(valor_total_item) as receita_total
-- from olap.fct_pedidos
-- where status != 'CANCELADO';
