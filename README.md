# Projeto 2 — Modelagem de Dados com SQL e DBT

> Workshop "Encontros de Engenharia" · Dia 2 de 3

Transformamos um banco OLTP de vendas em um modelo dimensional analítico (Star Schema) usando **dbt-core** e **PostgreSQL**.

---

## Arquitetura

```
CSV / Excel
    │
    ▼
Python (ingestão)
    │
    ▼
PostgreSQL — schema: oltp  (sistema transacional)
    │
    ▼
DBT
    ├── schema: raw      →  espelho bruto das fontes
    ├── schema: staging  →  limpeza e padronização
    └── schema: olap     →  Star Schema (dim + fct)
```

## Modelo Final — Star Schema

```
       dim_data
          │
dim_cliente ── fct_pedidos ── dim_produto
                   │
              dim_vendedor
```

---

## Estrutura do Repositório

```
modelagem-sql-dbt/
├── setup/
│   ├── 01_dados_oltp.sql       ← cria tabelas + insere clientes, produtos, categorias, vendedores
│   ├── 02_ingestao_python.py   ← insere 10 pedidos de exemplo no OLTP (demo)
│   └── 03_massa_dados.py       ← gera 50k pedidos no OLTP (carga completa)
│
├── dbt_vendas/                 ← projeto DBT completo
│   ├── dbt_project.yml
│   ├── profiles.yml
│   └── models/
│       ├── sources.yml
│       ├── raw/                ← select * from oltp (espelho bruto)
│       ├── staging/            ← limpeza, cast, rename
│       └── olap/               ← dim_* + fct_*
│
└── exercicios/
    ├── basico.sql
    ├── intermediario.sql
    └── avancado.sql
```

---

## Pré-requisitos

```bash
# 1. Criar e ativar o ambiente virtual
python -m venv venv

# Linux/macOS
source venv/bin/activate

# Windows (PowerShell)
venv\Scripts\Activate.ps1

# Windows (CMD)
venv\Scripts\activate.bat

# 2. Instalar dependências
pip install dbt-core dbt-postgres psycopg2-binary pandas openpyxl sqlalchemy
```

PostgreSQL rodando em `localhost:5432`, database `vendas_db`.

## Como rodar

```bash
# 1. Criar o banco e schema OLTP (tabelas + clientes, produtos, categorias, vendedores)
psql -U postgres -c "CREATE DATABASE vendas_db;" 2>/dev/null || true
psql -U postgres -d vendas_db -f setup/01_dados_oltp.sql

# 2a. Demo rápida — insere 10 pedidos de exemplo no OLTP
python setup/02_ingestao_python.py

# 2b. Carga completa — gera 50.000 pedidos + ~100-150k itens no OLTP (substitui o 2a)
python setup/03_massa_dados.py

# 3. Entrar no projeto e testar conexão
cd dbt_vendas
dbt debug

# 4. Rodar todas as camadas (oltp → raw → staging → olap)
dbt run

# 5. Rodar testes
dbt test

# 6. Documentação interativa
dbt docs generate && dbt docs serve
```
