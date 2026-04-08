# Roteiro da Live — Modelagem de Dados com SQL e DBT

> **Uso interno — não compartilhar com os alunos.**
> Duração: ~2h30 | Workshop Dia 2 de 3

---

## Antes da Live — Checklist

- [ ] `python -m venv venv && source venv/bin/activate` (Linux/Mac) ou `venv\Scripts\activate` (Windows) — ativar o ambiente virtual
- [ ] `pip install dbt-core dbt-postgres psycopg2-binary pandas openpyxl sqlalchemy numpy` — instalar dependências
- [ ] `psql -U postgres -c "CREATE DATABASE vendas_db;"` — criar o banco (se ainda não existir)
- [ ] `psql -U postgres -d vendas_db -f setup/01_dados_oltp.sql` — confirmar as 6 tabelas
- [ ] `python setup/03_massa_dados.py` — gerar 50k pedidos + itens no OLTP
- [ ] `python setup/02_ingestao_python.py` — confirmar schema `raw` criado
- [ ] `cd dbt_vendas && dbt debug` — "All checks passed!"
- [ ] pgAdmin/DBeaver aberto com conexão ao banco
- [ ] Terminal aberto em `dbt_vendas/`
- [ ] Editor com a pasta `models/` visível na lateral


```sql
DO $$
DECLARE
    v_id_pedido     INT;
    v_id_cliente    INT;
    v_id_vendedor   INT;
    v_data_pedido   DATE;
    v_status        TEXT;
    v_valor_total   NUMERIC(10,2);

    v_id_produto    INT;
    v_quantidade    INT;
    v_preco         NUMERIC(10,2);
    v_n_itens       INT;

    v_clientes      INT[]  := ARRAY[1,2,3,4,5];
    v_vendedores    INT[]  := ARRAY[1,2,3];
    v_produtos      INT[]  := ARRAY[1,2,3,4,5,6,7,8];
    v_status_list   TEXT[] := ARRAY['entregue','entregue','entregue','enviado','pendente','cancelado'];

    v_precos        NUMERIC[] := ARRAY[4500.00, 3200.00, 7800.00, 2800.00, 6500.00, 900.00, 150.00, 350.00];

    v_produtos_lote INT[];
    v_idx_prod      INT;
    i               INT;
    j               INT;
BEGIN
    -- Limpa e reinicia
    TRUNCATE oltp.itens_pedido RESTART IDENTITY CASCADE;
    TRUNCATE oltp.pedidos      RESTART IDENTITY CASCADE;

    RAISE NOTICE 'Tabelas limpas. Iniciando geração de 50.000 pedidos...';

    FOR i IN 1..50000 LOOP

        -- Sorteia atributos do pedido
        v_id_cliente  := v_clientes  [1 + floor(random() * array_length(v_clientes,  1))::INT];
        v_id_vendedor := v_vendedores[1 + floor(random() * array_length(v_vendedores, 1))::INT];
        v_status      := v_status_list[1 + floor(random() * array_length(v_status_list, 1))::INT];
        v_data_pedido := DATE '2023-01-01' + (random() * 730)::INT;
        v_valor_total := 0;

        -- Insere pedido (valor_total zerado por enquanto)
        INSERT INTO oltp.pedidos (id_cliente, id_vendedor, data_pedido, status, valor_total)
        VALUES (v_id_cliente, v_id_vendedor, v_data_pedido, v_status, 0)
        RETURNING id_pedido INTO v_id_pedido;

        -- Sorteia 2 ou 3 produtos distintos
        v_n_itens     := 2 + floor(random() * 2)::INT;  -- 2 ou 3
        v_produtos_lote := ARRAY[]::INT[];

        WHILE array_length(v_produtos_lote, 1) IS NULL
           OR array_length(v_produtos_lote, 1) < v_n_itens LOOP

            v_idx_prod := 1 + floor(random() * 8)::INT;

            -- Garante que o produto ainda não foi sorteado neste pedido
            IF NOT (v_produtos[v_idx_prod] = ANY(v_produtos_lote)) THEN
                v_produtos_lote := array_append(v_produtos_lote, v_produtos[v_idx_prod]);

                v_quantidade := 1 + floor(random() * 3)::INT;
                v_preco      := round((v_precos[v_idx_prod] * (0.90 + random() * 0.20))::NUMERIC, 2);

                INSERT INTO oltp.itens_pedido (id_pedido, id_produto, quantidade, preco_unitario)
                VALUES (v_id_pedido, v_produtos[v_idx_prod], v_quantidade, v_preco);

                v_valor_total := v_valor_total + (v_quantidade * v_preco);
            END IF;
        END LOOP;

        -- Atualiza valor_total do pedido
        UPDATE oltp.pedidos
           SET valor_total = round(v_valor_total, 2)
         WHERE id_pedido = v_id_pedido;

        -- Log a cada 5.000 pedidos
        IF i % 5000 = 0 THEN
            RAISE NOTICE '% pedidos inseridos...', i;
        END IF;

    END LOOP;

    RAISE NOTICE '✅ Concluído! 50.000 pedidos gerados.';
END;
$$;
```


---

## Bloco 1 — Abertura e Contexto (5 min)

**Falar:**
> "Ontem vocês ingestaram dados com Airflow. Hoje esses dados brutos viram um modelo analítico de verdade. A gente vai sair de CSV e chegar num Star Schema funcionando no PostgreSQL — tudo construído com DBT."

**Mostrar no banco:**
```sql
SELECT * FROM oltp.pedidos LIMIT 5;
```
> "Isso aqui é o sistema transacional — OLTP. Feito pra escrever rápido, não pra analisar. Olha quantos joins eu precisaria pra responder 'receita por vendedor por mês'."

```sql
-- Mostrar a query de análise no OLTP (trabalhosa):
SELECT v.nome, DATE_TRUNC('month', p.data_pedido), SUM(ip.subtotal)
FROM oltp.pedidos p
JOIN oltp.itens_pedido ip ON p.id_pedido = ip.id_pedido
JOIN oltp.vendedores v ON p.id_vendedor = v.id_vendedor
WHERE p.status != 'cancelado'
GROUP BY 1, 2 ORDER BY 1, 2;
```
> "Funciona. Mas e se o gerente quiser por categoria também? Mais 2 joins. Vai crescendo. O Star Schema resolve isso."

---

## Bloco 2 — Star Schema na Prática (15 min)

**Desenhar/mostrar o diagrama:**
```
QUEM comprou?   → dim_cliente
O QUÊ?          → dim_produto
QUEM vendeu?    → dim_vendedor
QUANDO?         → dim_data
─────────────────────────────
O EVENTO:       → fct_pedidos  (chaves + medidas: qtd, valor)
```

**Falar:**
> "Regra simples: o que você quer MEDIR vai pra Fato. O que você quer usar pra FILTRAR ou AGRUPAR vira Dimensão."

**Mapear as tabelas OLTP para o modelo:**

| Tabela OLTP | Vira |
|---|---|
| clientes | dim_cliente |
| vendedores | dim_vendedor |
| produtos + categorias | dim_produto (desnormalizado) |
| data dos pedidos | dim_data (gerada do zero) |
| pedidos + itens_pedido | fct_pedidos |

> "Notem que produtos e categorias viram UMA dimensão. No Star Schema a gente desnormaliza — menos joins na análise."

**Mostrar a query final que vamos conseguir rodar ao final da live:**
```sql
-- Esta query vai funcionar quando terminarmos o DBT:
SELECT
    dv.nome_vendedor,
    dp.nome_produto,
    dd.mes, dd.ano,
    SUM(f.valor_total_item)  AS receita,
    SUM(f.quantidade)        AS unidades
FROM olap.fct_pedidos f
JOIN olap.dim_vendedor dv ON f.sk_vendedor = dv.sk_vendedor
JOIN olap.dim_produto  dp ON f.sk_produto  = dp.sk_produto
JOIN olap.dim_data     dd ON f.sk_data     = dd.sk_data
GROUP BY 1, 2, 3, 4
ORDER BY receita DESC;
```
> "Dois joins, query limpa, sem saber nada do OLTP. Isso é o objetivo."

---

## Bloco 3 — Setup do Projeto DBT (10 min)

**Abrir `dbt_vendas/dbt_project.yml` e mostrar:**
```yaml
name: 'dbt_vendas'
profile: 'dbt_vendas'

models:
  dbt_vendas:
    raw:
      +materialized: table
      +schema: raw
    staging:
      +materialized: view
      +schema: staging
    olap:
      +materialized: table
      +schema: olap
```

**Falar:**
> "Cada camada tem uma materialização diferente. Raw e OLAP salvam fisicamente — table. Staging é view, executa na hora da consulta. Isso é intencional: staging é só uma passagem."

**Abrir `profiles.yml`:**
```yaml
dbt_vendas:
  target: dev
  outputs:
    dev:
      type: postgres
      host: localhost
      user: postgres
      password: postgres
      port: 5432
      dbname: vendas_db
```

> "Em produção, a senha vira variável de ambiente — nunca commit de senha no Git."

**Rodar no terminal:**
```bash
dbt debug
```
> "All checks passed — estamos conectados."

---

## Bloco 4 — Camada Raw (12 min)

**Abrir `models/sources.yml`:**
```yaml
sources:
  - name: oltp
    schema: oltp
    tables:
      - name: clientes
      - name: produtos
      ...
```
> "O sources.yml é o contrato entre o DBT e o mundo externo. Tudo que vem de fora do DBT é declarado aqui."

**Abrir `models/raw/raw_clientes.sql`:**
```sql
select * from {{ source('oltp', 'clientes') }}
```
> "A camada raw é só isso. Espelho puro — zero transformação. Por quê? Rastreabilidade e reprocessamento."

**Abrir os outros raw models — todos iguais, só muda o nome da tabela.**

**Rodar:**
```bash
dbt run --select raw
```

**Verificar no banco:**
```sql
SELECT * FROM raw.clientes LIMIT 3;
-- Comparar com: SELECT * FROM oltp.clientes LIMIT 3;
-- São idênticos.
```

> "Raw criado. Agora vamos limpar isso."

---

## Bloco 5 — Camada Staging (18 min)

**Mostrar o problema — abrir no banco:**
```sql
SELECT nome, email, estado FROM raw.clientes LIMIT 5;
-- '  Ana Silva    ', 'ANA.SILVA@EMAIL.COM', 'SP', 'rj', 'MG'
```
> "Espaços, caixa alta misturada, estado inconsistente. O staging resolve isso."

**Abrir `models/staging/stg_clientes.sql`:**
```sql
select
    id_cliente,
    trim(initcap(nome))   as nome_cliente,
    lower(trim(email))    as email,
    initcap(trim(cidade)) as cidade,
    upper(trim(estado))   as uf,
    data_cadastro::date   as data_cadastro,
    ativo::boolean        as ativo
from {{ ref('raw_clientes') }}
where id_cliente is not null
```

**Destacar o `{{ ref() }}`:**
> "Esse `ref()` é a função mais importante do DBT. Ele cria a dependência entre modelos — o DBT sabe que precisa rodar `raw_clientes` antes de `stg_clientes`. E mais: gera o lineage automaticamente."

**Abrir `stg_pedidos.sql` — mostrar o cast de data e status:**
```sql
data_pedido::date    as data_pedido,
upper(trim(status))  as status,   -- 'entregue' → 'ENTREGUE'
```

**Abrir `stg_produtos.sql` — o único join do staging:**
```sql
from {{ ref('raw_produtos') }} p
left join {{ ref('raw_categorias') }} c on p.id_categoria = c.id_categoria
```
> "O staging de produto já junta com a categoria. Assim a dimensão de produto fica pronta sem precisar de join na camada OLAP."

**Rodar:**
```bash
dbt run --select staging
```

**Comparar antes/depois:**
```sql
-- Antes (raw):
SELECT nome, email, upper(estado) FROM raw.clientes LIMIT 3;
-- Depois (staging):
SELECT nome_cliente, email, uf FROM staging.stg_clientes LIMIT 3;
```

---

## ☕ Pausa (5 min)

> "5 minutos — rodem o `dbt run --select staging` e me avisem se der erro."

---

## Bloco 6 — Dimensões OLAP (20 min)

**Falar:**
> "Agora o que todo mundo espera: o Star Schema. Vamos criar as 4 dimensões e depois a tabela Fato."

**Abrir `models/olap/dim_cliente.sql`:**
```sql
select
    id_cliente  as sk_cliente,
    nome_cliente,
    email,
    cidade,
    uf,
    data_cadastro
from {{ ref('stg_clientes') }}
where ativo = true
```
> "SK = Surrogate Key. É o ID da dimensão dentro do nosso Data Warehouse. Por enquanto usamos o mesmo ID do OLTP, mas a prática é gerar um ID próprio — assim o DW fica independente da fonte."

**Abrir `dim_produto.sql`:**
```sql
select
    id_produto      as sk_produto,
    nome_produto,
    nome_categoria,   -- já veio do join no staging
    preco_unitario
from {{ ref('stg_produtos') }}
where ativo = true
```
> "Desnormalizado: categoria está dentro da dimensão. Um join a menos na análise."

**Abrir `dim_data.sql` — a dimensão especial:**
```sql
select
    to_char(data, 'YYYYMMDD')::int  as sk_data,
    data::date                       as data_completa,
    extract(day   from data)::int    as dia,
    extract(month from data)::int    as mes,
    extract(year  from data)::int    as ano,
    to_char(data, 'TMMonth')         as nome_mes
from generate_series('2023-01-01'::date, '2025-12-31'::date, '1 day') as data
```
> "Essa dimensão não vem de nenhuma tabela. Geramos os dias do calendário com `generate_series`. É padrão em todo Data Warehouse — ter todos os dias pré-carregados."

**Rodar as dimensões:**
```bash
dbt run --select olap
```

**Verificar:**
```sql
SELECT COUNT(*) FROM olap.dim_cliente;   -- 5
SELECT COUNT(*) FROM olap.dim_produto;   -- 8
SELECT COUNT(*) FROM olap.dim_vendedor;  -- 3
SELECT COUNT(*) FROM olap.dim_data;      -- 1095 (3 anos)
```

---

## Bloco 7 — Tabela Fato (15 min)

**Falar:**
> "Chegamos na Fato. Ela conecta tudo. Cada linha é um item de pedido — essa é a granularidade."

**Abrir `models/olap/fct_pedidos.sql`:**
```sql
select
    p.id_pedido || '-' || ip.id_item          as sk_pedido,
    dc.sk_cliente,
    dp.sk_produto,
    dv.sk_vendedor,
    to_char(p.data_pedido, 'YYYYMMDD')::int   as sk_data,
    ip.quantidade,
    ip.preco_unitario                          as valor_unitario,
    ip.subtotal                                as valor_total_item,
    p.status
from {{ ref('stg_pedidos') }}      p
join {{ ref('stg_itens_pedido') }} ip on p.id_pedido  = ip.id_pedido
join {{ ref('dim_cliente') }}      dc on p.id_cliente = dc.sk_cliente
join {{ ref('dim_produto') }}      dp on ip.id_produto = dp.sk_produto
join {{ ref('dim_vendedor') }}     dv on p.id_vendedor = dv.sk_vendedor
```

**Falar:**
> "A fato tem as SKs de todas as dimensões + as medidas: quantidade, valor unitário, subtotal. Repare que ela não tem nome de cliente, nome de produto — esses ficam nas dimensões. Na análise você faz o join."

**Rodar:**
```bash
dbt run --select fct_pedidos
```

**Rodar a query final prometida no início:**
```sql
SELECT
    dv.nome_vendedor,
    dp.nome_produto,
    dd.mes, dd.ano,
    SUM(f.valor_total_item)  AS receita,
    SUM(f.quantidade)        AS unidades
FROM olap.fct_pedidos f
JOIN olap.dim_vendedor dv ON f.sk_vendedor = dv.sk_vendedor
JOIN olap.dim_produto  dp ON f.sk_produto  = dp.sk_produto
JOIN olap.dim_data     dd ON f.sk_data     = dd.sk_data
WHERE f.status != 'CANCELADO'
GROUP BY 1, 2, 3, 4
ORDER BY receita DESC;
```
> "Prometeu no começo, entregou no final. Isso é o Star Schema funcionando."

---

## Bloco 8 — Testes e Documentação (15 min)

**Abrir `models/olap/schema.yml`:**
```yaml
- name: fct_pedidos
  columns:
    - name: sk_pedido
      tests:
        - unique
        - not_null
    - name: sk_cliente
      tests:
        - not_null
        - relationships:
            to: ref('dim_cliente')
            field: sk_cliente
```
> "Testes declarativos — você não escreve o código, você declara o que espera. O DBT gera a SQL por baixo."

**Rodar os testes:**
```bash
dbt test
```
> "Verde. Sem duplicatas na fato, sem chaves nulas, integridade referencial garantida."

**Gerar documentação:**
```bash
dbt docs generate
dbt docs serve
```
> "Abriu o portal. Clica em 'Lineage Graph' — vocês vão ver o grafo completo: de onde vem cada modelo, quem depende de quem. Isso é o que vai impressionar no portfólio."

---

## Encerramento (5 min)

> "O que vocês fizeram hoje: saíram de dados brutos em CSV, passaram por Python, modelaram um Star Schema e documentaram tudo com testes. Isso é um projeto real de Data Warehouse."

> "Amanhã, o Dia 3 pega essa mesma lógica de camadas — bronze, prata, ouro — e leva pra cloud no Databricks com Delta Lake. A lógica é a mesma, a escala é outra."

**Call to action:**
- Faça os exercícios da pasta `exercicios/`
- Commita no GitHub — isso é portfólio sênior
- `dbt docs serve` e explore o lineage

---

## Referência rápida de comandos

```bash
# Ambiente virtual
python -m venv venv
source venv/bin/activate           # Linux/macOS
venv\Scripts\activate              # Windows

# Instalar dependências
pip install dbt-core dbt-postgres psycopg2-binary pandas openpyxl sqlalchemy numpy

# Setup do banco (ordem obrigatória)
psql -U postgres -c "CREATE DATABASE vendas_db;"     # criar banco
psql -U postgres -d vendas_db -f setup/01_dados_oltp.sql  # schema OLTP + dimensões
python setup/03_massa_dados.py                        # 50k pedidos no OLTP
python setup/02_ingestao_python.py                   # OLTP → schema raw

# DBT
cd dbt_vendas
dbt debug                          # testa conexão
dbt run                            # roda tudo
dbt run --select raw               # só a camada raw
dbt run --select staging           # só staging
dbt run --select olap              # só olap
dbt run --select dim_cliente       # um modelo específico
dbt test                           # roda todos os testes
dbt docs generate && dbt docs serve
```
