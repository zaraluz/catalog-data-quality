"""
config.py
Loads and validates the configuration file that describes each
supermarket's catalog. This is what decouples the engine from each
client's specific schema.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class DisplacementConfig:
    home_freq_min: int = 5
    home_share_min: float = 0.6


@dataclass
class DeteccaoConfig:
    head_word_min_len: int = 3
    displacement: DisplacementConfig = field(default_factory=DisplacementConfig)
    categorias_por_uso: list[str] = field(default_factory=list)
    conectores_composto: list[str] = field(
        default_factory=lambda: ["de", "do", "da", "com", "tipo", "sabor"]
    )
    stopwords_extra: list[str] = field(default_factory=list)


@dataclass
class Config:
    # fonte
    coluna_id: str
    coluna_descricao: str
    colunas_hierarquia_produto: list[str]
    categoria_coluna_nivel: str
    categoria_coluna_nome: str
    colunas_hierarquia_categoria: list[str]
    # analise
    nivel_analise: int = 2
    idioma: str = "pt-br"
    # deteccao
    deteccao: DeteccaoConfig = field(default_factory=DeteccaoConfig)

    # -------------------------------------------------------------------------
    def validar(self) -> None:
        """Fail fast and with a clear message if the config is inconsistent."""
        n_prod = len(self.colunas_hierarquia_produto)
        n_cat = len(self.colunas_hierarquia_categoria)
        if n_prod == 0:
            raise ValueError("colunas_hierarquia_produto nao pode ser vazia.")
        if n_prod != n_cat:
            raise ValueError(
                "colunas_hierarquia_produto e colunas_hierarquia_categoria "
                f"precisam ter o mesmo tamanho (produto={n_prod}, categoria={n_cat})."
            )
        if not (1 <= self.nivel_analise <= n_prod):
            raise ValueError(
                f"nivel_analise={self.nivel_analise} fora do intervalo "
                f"1..{n_prod} (profundidade da hierarquia)."
            )
        d = self.deteccao.displacement
        if not (0 < d.home_share_min <= 1):
            raise ValueError("home_share_min precisa estar entre 0 e 1.")
        if d.home_freq_min < 1:
            raise ValueError("home_freq_min precisa ser >= 1.")

    # -------------------------------------------------------------------------
    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Config":
        fonte = raw.get("fonte", {})
        analise = raw.get("analise", {})
        det_raw = raw.get("deteccao", {})
        disp_raw = det_raw.get("displacement", {})

        deteccao = DeteccaoConfig(
            head_word_min_len=det_raw.get("head_word_min_len", 3),
            displacement=DisplacementConfig(
                home_freq_min=disp_raw.get("home_freq_min", 5),
                home_share_min=disp_raw.get("home_share_min", 0.6),
            ),
            categorias_por_uso=det_raw.get("categorias_por_uso", []),
            conectores_composto=det_raw.get(
                "conectores_composto", ["de", "do", "da", "com", "tipo", "sabor"]
            ),
            stopwords_extra=det_raw.get("stopwords_extra", []),
        )

        cfg = cls(
            coluna_id=fonte["coluna_id"],
            coluna_descricao=fonte["coluna_descricao"],
            colunas_hierarquia_produto=fonte["colunas_hierarquia_produto"],
            categoria_coluna_nivel=fonte["categoria_coluna_nivel"],
            categoria_coluna_nome=fonte["categoria_coluna_nome"],
            colunas_hierarquia_categoria=fonte["colunas_hierarquia_categoria"],
            nivel_analise=analise.get("nivel_analise", 2),
            idioma=analise.get("idioma", "pt-br"),
            deteccao=deteccao,
        )
        cfg.validar()
        return cfg

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Config":
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)
        return cls.from_dict(raw)
