"""
dq_cadastro -- generic catalog data quality tool.

Detects products likely registered under the wrong category and suggests
the recategorization, in a schema-agnostic way (config-driven) and
supporting variable hierarchy depth.

Minimal usage:

    import pandas as pd
    from dq_cadastro import Config, MotorCadastro

    cfg = Config.from_yaml("config.yml")
    produto = pd.read_csv("produto.csv")
    categoria = pd.read_csv("mercadologico.csv")

    resultado = MotorCadastro(cfg).executar(produto, categoria)
    print(resultado.metricas["taxa_integridade_referencial"])
    resultado.sugestoes.to_csv("sugestoes.csv", index=False)
"""

from .config import Config, DeteccaoConfig, DisplacementConfig
from .engine import MotorCadastro, ResultadoDisplacement

__all__ = [
    "Config",
    "DeteccaoConfig",
    "DisplacementConfig",
    "MotorCadastro",
    "ResultadoDisplacement",
]

__version__ = "0.1.0"
