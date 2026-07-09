"""
gerar_fixtures.py
Builds a small synthetic dataset, with deliberate edge cases, to validate
engine.py without depending on Athena. Mirrors the real schema (config.yml):
id, descricaocompleta, mercadologico1..5 / nivel, descricao.
"""

import pandas as pd

# --- category table (level 2 is what the analysis uses) --------------------
categoria_rows = [
    ("10", "1001", "0", "0", "0", 2, "BISCOITOS"),
    ("10", "1002", "0", "0", "0", 2, "CEREAIS"),
    ("10", "1003", "0", "0", "0", 2, "USO CONSUMO"),
    ("20", "2001", "0", "0", "0", 2, "PLASTICOS"),
]
categoria = pd.DataFrame(
    categoria_rows,
    columns=[
        "mercadologico1", "mercadologico2", "mercadologico3",
        "mercadologico4", "mercadologico5", "nivel", "descricao",
    ],
)

def _p(id_, desc, m1, m2):
    return {
        "id": id_,
        "descricaocompleta": desc,
        "mercadologico1": m1,
        "mercadologico2": m2,
        "mercadologico3": "0",
        "mercadologico4": "0",
        "mercadologico5": "0",
    }

produtos = []

for i, desc in enumerate([
    "BISCOITO RECHEADO CHOCOLATE", "BISCOITO CREAM CRACKER",
    "BISCOITO MAISENA", "BISCOITO AGUA E SAL",
    "BISCOITO WAFER MORANGO", "BISCOITO ROSQUINHA COCO",
], start=1):
    produtos.append(_p(i, desc, "10", "1001"))

for i, desc in enumerate([
    "BISCOITO PARA CACHORRO", "BISCOITO PET SABOR CARNE",
], start=7):
    produtos.append(_p(i, desc, "20", "2001"))

for i, desc in enumerate([
    "ARROZ BRANCO TIPO 1", "ARROZ BRANCO AGULHINHA",
    "ARROZ BRANCO PARBOILIZADO", "ARROZ BRANCO INTEGRAL",
    "ARROZ BRANCO ORGANICO",
], start=9):
    produtos.append(_p(i, desc, "10", "1002"))

produtos.append(_p(14, "ARROZ DE AVEIA INTEGRAL", "20", "2001"))

for i, desc in enumerate([
    "COPO DESCARTAVEL 200ML", "COPO DESCARTAVEL 300ML",
    "COPO DESCARTAVEL TRANSPARENTE", "COPO DESCARTAVEL COLORIDO",
    "COPO DESCARTAVEL BIODEGRAVEL",
], start=15):
    produtos.append(_p(i, desc, "20", "2001"))

produtos.append(_p(20, "COPO MEDIDOR CULINARIA", "10", "1003"))
produtos.append(_p(21, "COPO MEDIDOR PLASTICO USO", "10", "1003"))

produtos.append(_p(22, "PRODUTO FANTASMA SEM CATEGORIA", "99", "9999"))

produto = pd.DataFrame(produtos)

if __name__ == "__main__":
    produto.to_csv("tests/fixtures/produto_teste.csv", index=False)
    categoria.to_csv("tests/fixtures/mercadologico_teste.csv", index=False)
    print(f"produto: {len(produto)} linhas | categoria: {len(categoria)} linhas")
