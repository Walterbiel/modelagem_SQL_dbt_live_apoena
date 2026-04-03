"""
============================================
SETUP: Ingestão Python — Pedidos → OLTP
Arquivo: setup/02_ingestao_python.py
⏱️  Tempo estimado: 2 minutos
📍 Posição no roteiro: Setup (antes da Parte 1)
============================================
Simula o sistema externo que envia pedidos para o banco OLTP.

Fluxo completo do projeto:
  1. 01_dados_oltp.sql  → cria tabelas + insere clientes, produtos, categorias, vendedores
  2. 02_ingestao_python.py (este) → insere pedidos e itens_pedido no OLTP
  3. dbt run            → copia oltp → raw → staging → olap
============================================
"""

from sqlalchemy import create_engine, text

# ─────────────────────────────────────────
# CONEXÃO COM O BANCO
# ─────────────────────────────────────────
# Em produção, usar variáveis de ambiente para a senha!
CONN_STRING = "postgresql+psycopg2://postgres:postgres@localhost:5432/vendas_db"

engine = create_engine(CONN_STRING)


def inserir_pedidos(engine):
    """
    Insere pedidos e itens_pedido no schema OLTP.
    Simula a chegada de dados de um sistema transacional externo.
    """
    with engine.connect() as conn:
        conn.execute(text("""
            INSERT INTO oltp.pedidos (id_cliente, id_vendedor, data_pedido, status, valor_total) VALUES
                (1, 1, '2024-01-10 14:30:00', 'entregue',  4500.00),
                (2, 1, '2024-01-15 10:00:00', 'entregue',  7100.00),
                (3, 2, '2024-02-03 09:15:00', 'entregue',  2800.00),
                (4, 2, '2024-02-20 16:45:00', 'enviado',   3350.00),
                (1, 3, '2024-03-05 11:00:00', 'entregue',  6500.00),
                (5, 1, '2024-03-12 13:30:00', 'entregue',  1050.00),
                (2, 3, '2024-04-01 08:00:00', 'entregue',  7800.00),
                (3, 2, '2024-04-18 15:00:00', 'pendente',   900.00),
                (4, 1, '2024-05-07 10:30:00', 'entregue',  4850.00),
                (5, 3, '2024-05-20 14:00:00', 'cancelado', 6500.00)
        """))
        conn.execute(text("""
            INSERT INTO oltp.itens_pedido (id_pedido, id_produto, quantidade, preco_unitario) VALUES
                (1,  1, 1, 4500.00),
                (2,  3, 1, 7800.00),
                (2,  7, 2,  150.00),
                (3,  4, 1, 2800.00),
                (4,  8, 1,  350.00),
                (4,  1, 1, 3000.00),
                (5,  5, 1, 6500.00),
                (6,  7, 1,  150.00),
                (6,  8, 1,  350.00),
                (6,  6, 1,  900.00),
                (7,  3, 1, 7800.00),
                (8,  6, 1,  900.00),
                (9,  2, 1, 3200.00),
                (9,  4, 1, 2800.00),
                (10, 5, 1, 6500.00)
        """))
        conn.commit()

    print("✅ 10 pedidos e 15 itens inseridos em oltp.pedidos / oltp.itens_pedido")
    print("\n💡 Próximo passo: rode o DBT para propagar até o raw:")
    print("   cd dbt_vendas && dbt run --select raw")


def main():
    print("🚀 Inserindo pedidos no OLTP\n")
    inserir_pedidos(engine)


if __name__ == "__main__":
    main()
