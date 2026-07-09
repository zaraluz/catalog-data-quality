"""
engine.py
Catalog inconsistency detection engine.

v1: displacement (recategorization suggester).
The logic is UNSUPERVISED: it learns each word's "home category" from the
dataset it receives. That's what makes it generic -- what transfers between
supermarkets is the method, not the vocabulary. Each dataset teaches the
engine about itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from .config import Config


# tokens = sequences of letters (unicode), no digits/punctuation.
_TOKEN_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def _tokens(texto: str) -> list[str]:
    if not isinstance(texto, str):
        return []
    return _TOKEN_RE.findall(texto.lower())


@dataclass
class ResultadoDisplacement:
    """Standardized engine output."""
    sugestoes: pd.DataFrame      # products likely in the wrong category
    metricas: dict               # Data Quality KPIs
    vocabulario: pd.DataFrame    # frequency of each head_word per category (audit trail)


class MotorCadastro:
    def __init__(self, config: Config):
        self.cfg = config

    # -------------------------------------------------------------------------
    def _chave_categoria(self, df: pd.DataFrame, colunas: list[str]) -> pd.Series:
        """
        Builds the category key at the analysis level by concatenating the
        first N hierarchy codes (N = nivel_analise). Works with variable
        depth: only uses the columns it needs.
        """
        n = self.cfg.nivel_analise
        cols = colunas[:n]
        return df[cols].astype(str).agg("|".join, axis=1)

    # -------------------------------------------------------------------------
    def _resolver_nomes(
        self, produto: pd.DataFrame, categoria: pd.DataFrame
    ) -> pd.DataFrame:
        """Joins product x category to attach the category NAME at the analysis level."""
        cfg = self.cfg
        n = cfg.nivel_analise

        cat = categoria[categoria[cfg.categoria_coluna_nivel] == n].copy()
        cat["__chave__"] = self._chave_categoria(cat, cfg.colunas_hierarquia_categoria)
        cat = cat[["__chave__", cfg.categoria_coluna_nome]].drop_duplicates("__chave__")
        cat = cat.rename(columns={cfg.categoria_coluna_nome: "categoria_nome"})
        # strip padding whitespace (CHAR columns in the source DB come right-padded);
        # without this, categorias_por_uso exclusion and output names break.
        cat["categoria_nome"] = cat["categoria_nome"].astype(str).str.strip()

        prod = produto.copy()
        prod["__chave__"] = self._chave_categoria(prod, cfg.colunas_hierarquia_produto)
        # same for the product description (used in the output and in tokenization)
        prod[cfg.coluna_descricao] = prod[cfg.coluna_descricao].astype(str).str.strip()
        prod = prod.merge(cat, on="__chave__", how="left")
        return prod

    # -------------------------------------------------------------------------
    def executar(
        self, produto: pd.DataFrame, categoria: pd.DataFrame
    ) -> ResultadoDisplacement:
        cfg = self.cfg
        det = cfg.deteccao

        prod = self._resolver_nomes(produto, categoria)

        # --- orphans: product whose key doesn't exist in the category table ---
        orfaos = prod[prod["categoria_nome"].isna()].copy()
        total = len(prod)
        taxa_integridade = (total - len(orfaos)) / total if total else 0.0

        # from here on, only the ones with a resolved category
        base = prod[prod["categoria_nome"].notna()].copy()

        # --- first and second word of the description ---
        toks = base[cfg.coluna_descricao].map(_tokens)
        base["head_word"] = toks.map(lambda t: t[0] if t else "")
        base["segunda_palavra"] = toks.map(lambda t: t[1] if len(t) > 1 else "")

        stop = set(det.stopwords_extra)
        base = base[
            (base["head_word"].str.len() >= det.head_word_min_len)
            & (~base["head_word"].isin(stop))
        ].copy()

        # --- frequency of each head_word per category ---
        freq = (
            base.groupby(["head_word", "__chave__", "categoria_nome"])
            .size()
            .reset_index(name="freq_cat")
        )
        freq_total = (
            freq.groupby("head_word")["freq_cat"].sum().reset_index(name="freq_total")
        )

        # --- home category = where the head_word appears most ---
        idx = freq.groupby("head_word")["freq_cat"].idxmax()
        home = freq.loc[idx].copy()
        home = home.merge(freq_total, on="head_word")
        home["home_share"] = home["freq_cat"] / home["freq_total"]
        home = home.rename(
            columns={
                "__chave__": "home_chave",
                "categoria_nome": "categoria_sugerida",
                "freq_cat": "home_freq",
            }
        )[["head_word", "home_chave", "categoria_sugerida", "home_freq", "home_share"]]

        # --- join the home category back and flag the "out of place" ones ---
        sug = base.merge(home, on="head_word", how="left")

        d = det.displacement
        conectores = set(det.conectores_composto)
        por_uso = set(det.categorias_por_uso)

        cond = (
            (sug["home_chave"] != sug["__chave__"])          # home differs from current
            & (sug["home_freq"] >= d.home_freq_min)          # robust home category
            & (sug["home_share"] >= d.home_share_min)        # word is concentrated
            & (~sug["categoria_nome"].isin(por_uso))         # exclude usage-based categories
        )
        sug = sug[cond].copy()
        sug["alerta"] = sug["segunda_palavra"].map(
            lambda w: "revisar_composto" if w in conectores else "ok"
        )

        saida_cols = [
            cfg.coluna_id,
            cfg.coluna_descricao,
            "categoria_nome",
            "categoria_sugerida",
            "head_word",
            "segunda_palavra",
            "home_freq",
            "home_share",
            "alerta",
        ]
        sug = (
            sug[saida_cols]
            .rename(columns={"categoria_nome": "categoria_atual"})
            .sort_values(["home_share", "home_freq"], ascending=False)
            .reset_index(drop=True)
        )
        sug["home_share"] = sug["home_share"].round(3)

        # --- DQ metrics ---
        n_sug = len(sug)
        # inconsistency rate per category (origin)
        inc_por_cat = (
            sug.groupby("categoria_atual").size().reset_index(name="suspeitos")
        )
        tot_por_cat = (
            base.groupby("categoria_nome").size().reset_index(name="total_produtos")
        )
        inc_por_cat = inc_por_cat.merge(
            tot_por_cat, left_on="categoria_atual", right_on="categoria_nome", how="left"
        )
        inc_por_cat["taxa_inconsistencia"] = (
            inc_por_cat["suspeitos"] / inc_por_cat["total_produtos"]
        ).round(4)
        inc_por_cat = inc_por_cat[
            ["categoria_atual", "suspeitos", "total_produtos", "taxa_inconsistencia"]
        ].sort_values("taxa_inconsistencia", ascending=False)

        metricas = {
            "total_produtos": total,
            "orfaos": len(orfaos),
            "taxa_integridade_referencial": round(taxa_integridade, 4),
            "total_sugestoes": n_sug,
            "sugestoes_revisar_composto": int((sug["alerta"] == "revisar_composto").sum()),
            "nivel_analise": cfg.nivel_analise,
            "inconsistencia_por_categoria": inc_por_cat,
            "orfaos_df": orfaos[[cfg.coluna_id, cfg.coluna_descricao]].copy(),
        }

        return ResultadoDisplacement(
            sugestoes=sug, metricas=metricas, vocabulario=freq
        )
