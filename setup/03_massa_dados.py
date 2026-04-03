"""
============================================
SETUP: Geração de Massa de Dados — OLTP
Arquivo: setup/03_massa_dados.py
============================================
Gera ~50k pedidos com 2-3 itens cada → ~100-150k linhas
na tabela fct_pedidos após rodar o pipeline DBT.

Pré-requisito: 01_dados_oltp.sql já executado
               (categorias, produtos, clientes, vendedores existem)
============================================
"""

import random
from datetime import date, timedelta

import numpy as np
import pandas as pd
import psycopg2
from sqlalchemy import create_engine, text

# ─────────────────────────────────────────
# CONFIGURAÇÃO
# ─────────────────────────────────────────
DB_PARAMS = {
    "host":     "localhost",
    "port":     5432,
    "dbname":   "vendas_db",
    "user":     "postgres",
    "password": "admin",
}

N_PEDIDOS = 50_000          # gera ~100-150k itens (2-3 por pedido)
BATCH_SIZE = 5_000          # insere em lotes para não travar memória
DATA_INICIO = date(2023, 1, 1)
DATA_FIM    = date(2024, 12, 31)

# IDs que já existem no OLTP após o script 01
IDS_CLIENTES  = [1, 2, 3, 4, 5]          # id 6 = inativo, excluído de pedidos novos
IDS_VENDEDORES = [1, 2, 3]
IDS_PRODUTOS   = [1, 2, 3, 4, 5, 6, 7, 8]

PRECOS_PRODUTO = {
    1: 4500.00,
    2: 3200.00,
    3: 7800.00,
    4: 2800.00,
    5: 6500.00,
    6:  900.00,
    7:  150.00,
    8:  350.00,
}

STATUS_PEDIDO = ["entregue", "entregue", "entregue", "enviado", "pendente", "cancelado"]
# entregue com peso maior (realismo)


def datas_aleatorias(n: int, inicio: date, fim: date) -> list[str]:
    delta = (fim - inicio).days
    dias  = np.random.randint(0, delta + 1, size=n)
    return [(inicio + timedelta(days=int(d))).strftime("%Y-%m-%d") for d in dias]


def gerar_pedidos(n: int) -> pd.DataFrame:
    return pd.DataFrame({
        "id_cliente":  np.random.choice(IDS_CLIENTES,   size=n),
        "id_vendedor": np.random.choice(IDS_VENDEDORES, size=n),
        "data_pedido": datas_aleatorias(n, DATA_INICIO, DATA_FIM),
        "status":      np.random.choice(STATUS_PEDIDO,  size=n),
        "valor_total": 0.0,   # recalculado depois via itens
    })


def gerar_itens(id_pedido_inicio: int, n_pedidos: int) -> pd.DataFrame:
    """Gera 2-3 itens por pedido. Retorna DataFrame e valor_total por pedido."""
    rows = []
    totais = {}

    for i in range(n_pedidos):
        id_pedido = id_pedido_inicio + i
        n_itens   = random.randint(2, 3)

        # sem repetição de produto no mesmo pedido
        produtos = random.sample(IDS_PRODUTOS, n_itens)
        total_pedido = 0.0

        for id_produto in produtos:
            quantidade = random.randint(1, 3)
            # variação de preço ±10% para simular descontos/reajustes
            preco = round(PRECOS_PRODUTO[id_produto] * random.uniform(0.90, 1.10), 2)
            rows.append({
                "id_pedido":      id_pedido,
                "id_produto":     id_produto,
                "quantidade":     quantidade,
                "preco_unitario": preco,
            })
            total_pedido += quantidade * preco

        totais[id_pedido] = round(total_pedido, 2)

    return pd.DataFrame(rows), totais


def truncar_transacoes(engine):
    """Remove apenas pedidos e itens gerados; mantém dimensões."""
    with engine.connect() as conn:
        conn.execute(text("TRUNCATE oltp.itens_pedido RESTART IDENTITY CASCADE"))
        conn.execute(text("TRUNCATE oltp.pedidos      RESTART IDENTITY CASCADE"))
        conn.commit()
    print("🗑️  Tabelas pedidos e itens_pedido limpas.")


def inserir_em_lotes(df: pd.DataFrame, tabela: str, schema: str, engine, batch: int = BATCH_SIZE):
    total = len(df)
    inseridos = 0
    for start in range(0, total, batch):
        chunk = df.iloc[start : start + batch]
        chunk.to_sql(tabela, engine, schema=schema, if_exists="append", index=False)
        inseridos += len(chunk)
        pct = inseridos / total * 100
        print(f"  → {tabela}: {inseridos:,}/{total:,} ({pct:.0f}%)", end="\r")
    print(f"  ✅ {tabela}: {total:,} linhas inseridas{' ' * 20}")


def main():
    engine = create_engine(
        "postgresql+psycopg2://",
        creator=lambda: psycopg2.connect(**DB_PARAMS),
    )
    random.seed(42)
    np.random.seed(42)

    print(f"🚀 Gerando massa de dados — {N_PEDIDOS:,} pedidos\n")

    truncar_transacoes(engine)

    # ── Gera e insere pedidos em lotes ──────────────────────────────────
    print("📋 Gerando pedidos...")
    todos_pedidos = gerar_pedidos(N_PEDIDOS)

    # Inserir lote a lote para pegar os IDs sequenciais do SERIAL
    # Simplificação: insert sem retornar ID → reconstruímos o id_pedido_inicio
    # a partir do ponto onde o SERIAL está (começa em 1 após o RESTART IDENTITY)
    inserir_em_lotes(todos_pedidos.drop(columns=["valor_total"]), "pedidos", "oltp", engine)

    # ── Busca IDs dos pedidos inseridos ─────────────────────────────────
    with engine.connect() as conn:
        result = conn.execute(text("SELECT MIN(id_pedido), MAX(id_pedido) FROM oltp.pedidos"))
        id_min, id_max = result.fetchone()
    print(f"   IDs dos pedidos: {id_min:,} → {id_max:,}")

    # ── Gera itens e atualiza valor_total ───────────────────────────────
    print("\n📦 Gerando itens de pedido...")
    df_itens, totais = gerar_itens(id_min, N_PEDIDOS)
    inserir_em_lotes(df_itens, "itens_pedido", "oltp", engine)

    # ── Atualiza valor_total nos pedidos ────────────────────────────────
    print("\n💰 Atualizando valor_total dos pedidos...")
    totais_df = pd.DataFrame(
        [(k, v) for k, v in totais.items()],
        columns=["id_pedido", "valor_total"]
    )
    with engine.connect() as conn:
        for _, row in totais_df.iterrows():
            conn.execute(
                text("UPDATE oltp.pedidos SET valor_total = :vt WHERE id_pedido = :id"),
                {"vt": float(row["valor_total"]), "id": int(row["id_pedido"])}
            )
        conn.commit()
    print("   ✅ valor_total atualizado.")

    # ── Resumo final ─────────────────────────────────────────────────────
    print("\n" + "─" * 50)
    print("📊 Resumo final:")
    with engine.connect() as conn:
        for tabela in ["pedidos", "itens_pedido"]:
            n = conn.execute(text(f"SELECT COUNT(*) FROM oltp.{tabela}")).scalar()
            print(f"   oltp.{tabela:<20} {n:>10,} linhas")

    print("\n✅ Massa gerada! Próximo passo:")
    print("   cd dbt_vendas && dbt run   ← oltp → raw → staging → olap")
    print("   fct_pedidos terá ~100-150k linhas")


if __name__ == "__main__":
    main()
