"""
rodar_varejinho.py
Script that pulls the Athena tables and runs the catalog data quality engine.
Run from the project folder:  python rodar_varejinho.py
"""

import awswrangler as wr

from dq_cadastro import Config, MotorCadastro

# -----------------------------------------------------------------------------
# 1. Pull the Athena tables into a DataFrame
#    (uses credentials already configured via `aws configure`)
# -----------------------------------------------------------------------------
DATABASE = "varejinho"

# If Athena complains about "output location", uncomment and set your bucket:
# S3_OUTPUT = "s3://your-bucket/athena-results/"

produto = wr.athena.read_sql_query(
    "SELECT * FROM produto",
    database=DATABASE,
    # s3_output=S3_OUTPUT,
)
categoria = wr.athena.read_sql_query(
    "SELECT * FROM mercadologico",
    database=DATABASE,
    # s3_output=S3_OUTPUT,
)

print(f"produto: {len(produto)} linhas | mercadologico: {len(categoria)} linhas")

# -----------------------------------------------------------------------------
# 2. Run the engine
# -----------------------------------------------------------------------------
cfg = Config.from_yaml("config.yml")
res = MotorCadastro(cfg).executar(produto, categoria)

# -----------------------------------------------------------------------------
# 3. Show the metrics and save the results
# -----------------------------------------------------------------------------
m = res.metricas
print("\n=== MÉTRICAS DE QUALIDADE DE CADASTRO ===")
print(f"Total de produtos.........: {m['total_produtos']}")
print(f"Órfãos....................: {m['orfaos']}")
print(f"Integridade referencial...: {m['taxa_integridade_referencial']:.2%}")
print(f"Total de sugestões........: {m['total_sugestoes']}")
print(f"  a revisar (composto)....: {m['sugestoes_revisar_composto']}")

res.sugestoes.to_csv("sugestoes.csv", index=False)
m["orfaos_df"].to_csv("orfaos.csv", index=False)
m["inconsistencia_por_categoria"].to_csv("inconsistencia_por_categoria.csv", index=False)
print("\nArquivos salvos: sugestoes.csv, orfaos.csv, inconsistencia_por_categoria.csv")
