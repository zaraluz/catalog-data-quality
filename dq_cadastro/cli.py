"""
cli.py
Runs the engine from the terminal, no code required:

    python -m dq_cadastro.cli \
        --config config.yml \
        --produto produto.csv \
        --categoria mercadologico.csv \
        --saida ./resultado

Generates, in the output folder:
    sugestoes.csv                  -> prioritized recategorization list
    orfaos.csv                     -> products with a non-existent category
    inconsistencia_por_categoria.csv
    metricas.txt                   -> DQ KPI summary
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .config import Config
from .engine import MotorCadastro


def main() -> None:
    p = argparse.ArgumentParser(
        description="Detecta erros de cadastro mercadologico e sugere recategorizacao."
    )
    p.add_argument("--config", required=True, help="caminho do config.yml")
    p.add_argument("--produto", required=True, help="CSV da tabela de produtos")
    p.add_argument("--categoria", required=True, help="CSV da tabela de categorias")
    p.add_argument("--saida", default="./resultado", help="pasta de saida")
    args = p.parse_args()

    cfg = Config.from_yaml(args.config)
    produto = pd.read_csv(args.produto)
    categoria = pd.read_csv(args.categoria)

    res = MotorCadastro(cfg).executar(produto, categoria)

    out = Path(args.saida)
    out.mkdir(parents=True, exist_ok=True)

    res.sugestoes.to_csv(out / "sugestoes.csv", index=False)
    res.metricas["orfaos_df"].to_csv(out / "orfaos.csv", index=False)
    res.metricas["inconsistencia_por_categoria"].to_csv(
        out / "inconsistencia_por_categoria.csv", index=False
    )

    linhas = [
        "RESUMO DE QUALIDADE DE CADASTRO",
        "=" * 40,
        f"Total de produtos............: {res.metricas['total_produtos']}",
        f"Orfaos.......................: {res.metricas['orfaos']}",
        f"Integridade referencial......: {res.metricas['taxa_integridade_referencial']:.2%}",
        f"Nivel de analise.............: {res.metricas['nivel_analise']}",
        f"Sugestoes de recategorizacao.: {res.metricas['total_sugestoes']}",
        f"  - a revisar (composto).....: {res.metricas['sugestoes_revisar_composto']}",
    ]
    texto = "\n".join(linhas)
    (out / "metricas.txt").write_text(texto + "\n", encoding="utf-8")

    print(texto)
    print(f"\nArquivos gravados em: {out.resolve()}")


if __name__ == "__main__":
    main()
