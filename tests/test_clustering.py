"""Testes do clustering de suportes e resistencias (sem rede)."""

import numpy as np
import pandas as pd
import pytest

from robusta import clustering, data, technical

METODOS = [clustering.rotulos_hierarquico, clustering.rotulos_kmeans]


def _df(high, low, close):
    return pd.DataFrame({"High": high, "Low": low, "Close": close, "Adj Close": close})


def test_pontos_pivo_so_pega_topos_e_fundos_locais():
    high = [10, 11, 15, 11, 10, 10.5, 10.6]
    low = [9, 8, 9, 7, 5, 8, 9]
    pontos = clustering.pontos_pivo(_df(high, low, high), janela=2)
    assert sorted(pontos) == [5, 15]


def test_pontos_todos_junta_high_low_close_e_ignora_nan():
    pontos = clustering.pontos_todos(_df([3, np.nan], [1, 1], [2, 2]))
    assert sorted(pontos) == [1, 1, 2, 2, 3]


@pytest.mark.parametrize("rotular", METODOS)
def test_grupos_respeitam_largura_maxima(rotular):
    precos = np.linspace(10, 20, 200)
    rotulos = rotular(precos, largura=0.03)
    for r in np.unique(rotulos):
        grupo = precos[rotulos == r]
        assert grupo.max() / grupo.min() <= 1.03 + 1e-9


@pytest.mark.parametrize("rotular", METODOS)
def test_niveis_ordem_e_sentinelas(rotular):
    precos = np.array([10, 10.1, 20, 20.2, 30, 30.2, 50])  # 50 tem 1 toque so
    r = clustering.niveis(precos, 25, rotular)
    assert r["sup_min_by_mslf"] == "Abismo"
    assert r["sup_med_by_mslf"] == pytest.approx(10.05)
    assert r["sup_max_by_mslf"] == pytest.approx(20.1)
    assert r["res_min_by_mslf"] == pytest.approx(30.1)
    assert r["res_med_by_mslf"] == "Foguete"
    assert r["res_max_by_mslf"] == "Foguete"


@pytest.mark.parametrize("rotular", METODOS)
@pytest.mark.parametrize("precos", [[], [10.0], [10.0, 10.0, 10.0]])
def test_niveis_com_poucos_pontos_nao_quebra(rotular, precos):
    r = clustering.niveis(np.array(precos), 25, rotular)
    assert r["res_min_by_mslf"] == "Foguete"
    assert r["sup_max_by_mslf"] == (10.0 if len(precos) > 1 else "Abismo")


def test_compara_ticker_devolve_os_5_metodos(ohlcv_fixtures):
    df = ohlcv_fixtures["PRIO3"].reset_index()
    original = df.copy()
    linhas = clustering.compara_ticker("PRIO3", df)
    assert [l["metodo"] for l in linhas] == [
        "atual", "kmeans_pivos", "hier_pivos", "kmeans_todos", "hier_todos"]
    for linha in linhas:
        for k, v in linha.items():
            if k.startswith("sup_") and v != "Abismo":
                assert v < linha["preco"]
            if k.startswith("res_") and v != "Foguete":
                assert v > linha["preco"]
    pd.testing.assert_frame_equal(df, original)  # nao altera a entrada
    resumo = clustering.resume(pd.DataFrame(linhas))
    assert len(resumo) == 5


def test_extrai_cotacoes_usa_niveis_hierarquicos_de_pivos(ohlcv_fixtures, monkeypatch):
    """O pipeline publica os niveis do hierarquico, nao os do legado."""
    bruto = ohlcv_fixtures["PRIO3"]
    monkeypatch.setattr(data, "baixa_cotacoes_yahoo", lambda t: bruto.copy())
    _, df = technical.extrai_cotacoes("PRIO3.SA")

    esperado = clustering.niveis(
        clustering.pontos_pivo(bruto), float(bruto["Adj Close"].iloc[-1]),
        clustering.rotulos_hierarquico)
    for campo, valor in esperado.items():
        assert df[campo].iloc[-1] == valor


@pytest.mark.parametrize("preco, momentum", [(100, 1), (1, -1), (25, 0)])
def test_aplica_niveis_recalcula_momentum(preco, momentum, monkeypatch):
    pivos = np.array([10.0, 10, 20, 20, 30, 30, 40, 40])
    monkeypatch.setattr(clustering, "pontos_pivo", lambda df: pivos)
    df = _df([preco], [preco], [preco])
    df["momentum_break_by_mslf"] = 99
    r = clustering.aplica_niveis_hierarquicos(df)
    assert r["momentum_break_by_mslf"].iloc[-1] == momentum
