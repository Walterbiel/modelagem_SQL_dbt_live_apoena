-- ============================================
-- Exercícios — Intermediário
-- Modelagem de Dados com SQL e DBT
-- ============================================
-- Combina 2 ou mais conceitos: joins com múltiplas dimensões,
-- agrupamentos, filtros por período usando dim_data.
-- ============================================


-- ─────────────────────────────────────────
-- Exercício 1
-- ─────────────────────────────────────────
-- Contexto: o gerente comercial quer um ranking de vendedores por receita.
-- Tarefa: liste cada vendedor com o total de receita gerada,
--         ordenado do maior para o menor.
--         Ignore pedidos cancelados.
-- Resultado esperado: 3 vendedores com suas receitas.

-- SEU CÓDIGO AQUI:


-- GABARITO:
-- select
--     dv.nome_vendedor,
--     dv.regiao,
--     sum(f.valor_total_item)  as receita_total,
--     sum(f.quantidade)        as unidades_vendidas
-- from olap.fct_pedidos f
-- join olap.dim_vendedor dv on f.sk_vendedor = dv.sk_vendedor
-- where f.status != 'CANCELADO'
-- group by dv.nome_vendedor, dv.regiao
-- order by receita_total desc;


-- ─────────────────────────────────────────
-- Exercício 2
-- ─────────────────────────────────────────
-- Contexto: a diretoria quer ver a receita mensal de 2024.
-- Tarefa: mostre a receita total por mês em 2024,
--         usando a dim_data para filtrar e agrupar.
--         Exiba o nome do mês (nome_mes) e o total.
-- Resultado esperado: meses de Jan a Mai de 2024 com receita.

-- SEU CÓDIGO AQUI:


-- GABARITO:
-- select
--     dd.mes,
--     dd.nome_mes,
--     sum(f.valor_total_item)  as receita_total
-- from olap.fct_pedidos f
-- join olap.dim_data dd on f.sk_data = dd.sk_data
-- where dd.ano = 2024
--   and f.status != 'CANCELADO'
-- group by dd.mes, dd.nome_mes
-- order by dd.mes;


-- ─────────────────────────────────────────
-- Exercício 3
-- ─────────────────────────────────────────
-- Contexto: o time de produto quer saber quais categorias vendem mais.
-- Tarefa: mostre a receita total e quantidade de unidades vendidas
--         por categoria de produto, ordenado por receita decrescente.
--         Ignore pedidos cancelados.
-- Resultado esperado: 3 categorias com receita e unidades.

-- SEU CÓDIGO AQUI:


-- GABARITO:
-- select
--     dp.nome_categoria,
--     sum(f.valor_total_item)  as receita_total,
--     sum(f.quantidade)        as unidades_vendidas
-- from olap.fct_pedidos f
-- join olap.dim_produto dp on f.sk_produto = dp.sk_produto
-- where f.status != 'CANCELADO'
-- group by dp.nome_categoria
-- order by receita_total desc;
