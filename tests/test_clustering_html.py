"""Testes do HTML de comparacao do clustering (sem rede)."""

import json

from robusta import clustering, clustering_html


def test_dados_ticker_bate_com_o_clustering(ohlcv_fixtures):
    df = ohlcv_fixtures["PRIO3"].reset_index()
    d = clustering_html.dados_ticker("PRIO3", df)
    precos = [p["v"] for p in d["pivos"]]
    assert sorted(precos) == sorted(clustering.pontos_pivo(df).round(2).tolist())

    linhas = {l["metodo"]: l for l in clustering.compara_ticker("PRIO3", df)}
    for chave, metodo in (("kmeans", "kmeans_pivos"), ("hier", "hier_pivos")):
        esperado = sorted(v for k, v in linhas[metodo].items()
                          if k.startswith(("sup_", "res_")) and not isinstance(v, str))
        niveis = d["metodos"][chave]
        assert sorted(n["v"] for n in niveis) == esperado
        for n in niveis:
            assert len(n["membros"]) >= clustering.MIN_TOQUES
            assert n["tipo"] == ("sup" if n["v"] < d["preco"] else "res")


def test_gera_html_e_autocontido_e_escapa_o_json(ohlcv_fixtures):
    d = clustering_html.dados_ticker("PRIO3", ohlcv_fixtures["PRIO3"].reset_index())
    d["ticker"] = "</script>"
    html = clustering_html.gera_html([d], "28/12/2026")
    assert html.count("</script>") == 1
    assert "http://" not in html.replace("http://www.w3.org/2000/svg", "")
    bloco = html.split("const DADOS = ")[1].split(";\n")[0]
    assert json.loads(bloco)[0]["ticker"] == "</script>"
