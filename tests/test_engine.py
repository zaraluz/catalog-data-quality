"""
test_engine.py
Validates engine.py against a synthetic dataset with deliberate edge cases
(tests/fixtures/gerar_fixtures.py). Each test isolates ONE engine rule.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from dq_cadastro import Config, MotorCadastro
from tests.fixtures.gerar_fixtures import produto, categoria


@pytest.fixture(scope="module")
def resultado():
    cfg = Config.from_yaml(str(Path(__file__).resolve().parents[1] / "config.yml"))
    return MotorCadastro(cfg).executar(produto.copy(), categoria.copy())


def test_orfao_e_detectado(resultado):
    # id 22 points to mercadologico1=99/mercadologico2=9999, which doesn't
    # exist in the category table -> must be flagged as an orphan.
    assert resultado.metricas["orfaos"] == 1
    assert 22 in resultado.metricas["orfaos_df"]["id"].values


def test_integridade_referencial(resultado):
    # 21 of the 22 products have a valid category
    assert resultado.metricas["total_produtos"] == 22
    assert resultado.metricas["taxa_integridade_referencial"] == pytest.approx(21 / 22, abs=1e-4)


def test_displacement_simples_biscoito(resultado):
    # ids 7 and 8 are "biscoito" registered under PLASTICOS; "biscoito"'s
    # home is BISCOITOS (6 correct occurrences). Must show up as a suggestion.
    ids_sugeridos = set(resultado.sugestoes[resultado.sugestoes["head_word"] == "biscoito"]["id"])
    assert ids_sugeridos == {7, 8}
    for _, row in resultado.sugestoes[resultado.sugestoes["id"].isin([7, 8])].iterrows():
        assert row["categoria_atual"] == "PLASTICOS"
        assert row["categoria_sugerida"] == "BISCOITOS"


def test_displacement_com_alerta_composto(resultado):
    # id 14 "ARROZ DE AVEIA INTEGRAL" is under PLASTICOS, "arroz"'s home is
    # CEREAIS. 2nd word "de" is a connector -> must come with the alert.
    linha = resultado.sugestoes[resultado.sugestoes["id"] == 14].iloc[0]
    assert linha["categoria_sugerida"] == "CEREAIS"
    assert linha["alerta"] == "revisar_composto"


def test_exclusao_categoria_por_uso(resultado):
    # ids 20 and 21 "copo medidor" are under USO CONSUMO (categoria_por_uso).
    # Even with a robust home in PLASTICOS, they must NOT become a suggestion --
    # this is the rule that prevents false positives in usage-based categories.
    ids_sugeridos = set(resultado.sugestoes["id"])
    assert 20 not in ids_sugeridos
    assert 21 not in ids_sugeridos


def test_produtos_corretos_nao_geram_sugestao(resultado):
    # the 6 correctly-registered biscuits, 5 rice products, and 5 cups
    # correctly under PLASTICOS must not show up as suggestions.
    ids_corretos = {1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19}
    ids_sugeridos = set(resultado.sugestoes["id"])
    assert ids_corretos.isdisjoint(ids_sugeridos)


def test_total_sugestoes_e_composto(resultado):
    # expected total: 2 (biscoito) + 1 (arroz de aveia) = 3
    # with 1 of them carrying the compound-name alert
    assert resultado.metricas["total_sugestoes"] == 3
    assert resultado.metricas["sugestoes_revisar_composto"] == 1
