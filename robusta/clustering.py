"""Suportes e resistencias por clustering (k-means e hierarquico).

O hierarquico sobre topos e fundos e o que o pipeline publica nas colunas
`*_by_mslf` (desde 28/12/2026, ver `aplica_niveis_hierarquicos`); o restante
serve para comparar com o metodo legado de `technical.py`. Duas bases de pontos:
  - "pivos": topos (High) e fundos (Low) locais;
  - "todos": todos os High, Low e Close.

Uso: `python -m robusta.clustering [--tickers PRIO3 ...] [--saida arquivo.xlsx]`
"""

import argparse
import logging

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from tqdm import tqdm

from robusta import data

logger = logging.getLogger(__name__)

# Largura maxima de um grupo (3% entre o menor e o maior preco dele).
LARGURA_MAXIMA = 0.03
# Pregoes de cada lado para um High/Low contar como topo/fundo local.
JANELA_PIVO = 5
# Toques minimos para um grupo virar nivel.
MIN_TOQUES = 2

CAMPOS_SUP = ("sup_min_by_mslf", "sup_med_by_mslf", "sup_max_by_mslf")
CAMPOS_RES = ("res_min_by_mslf", "res_med_by_mslf", "res_max_by_mslf")


def pontos_pivo(df, janela=JANELA_PIVO):
    """Precos dos topos e fundos locais (maior High / menor Low numa janela
    centrada de `2 * janela + 1` pregoes)."""
    tamanho = 2 * janela + 1
    topos = df["High"][df["High"] == df["High"].rolling(tamanho, center=True).max()]
    fundos = df["Low"][df["Low"] == df["Low"].rolling(tamanho, center=True).min()]
    return np.concatenate([topos.to_numpy(float), fundos.to_numpy(float)])


def pontos_todos(df):
    """Todos os High, Low e Close, sem NaN."""
    valores = df[["High", "Low", "Close"]].to_numpy(float).ravel()
    return valores[~np.isnan(valores)]


def rotulos_hierarquico(precos, largura=LARGURA_MAXIMA):
    """Clustering hierarquico (ligacao completa) no log do preco: o corte por
    distancia garante que nenhum grupo passe de `largura`."""
    if len(precos) < 2:
        return np.zeros(len(precos), dtype=int)
    modelo = AgglomerativeClustering(
        n_clusters=None, linkage="complete", distance_threshold=np.log1p(largura))
    return modelo.fit_predict(np.log(precos).reshape(-1, 1))


def rotulos_kmeans(precos, largura=LARGURA_MAXIMA):
    """K-means no log do preco, com o menor `k` em que todo grupo cabe em
    `largura`."""
    if len(precos) < 2:
        return np.zeros(len(precos), dtype=int)
    x = np.log(precos)
    limite = np.log1p(largura) + 1e-12
    distintos = len(np.unique(x))
    # Ponto de partida: o menor numero de faixas de largura `limite` que cobre
    # todos os precos (nenhum k menor atende a largura).
    k, inicio_faixa = 0, -np.inf
    for valor in np.sort(x):
        if valor - inicio_faixa > limite:
            k, inicio_faixa = k + 1, valor
    while True:
        k = min(k, distintos)
        rotulos = KMeans(n_clusters=k, n_init=3, random_state=42).fit_predict(
            x.reshape(-1, 1))
        if k == distintos or all(np.ptp(x[rotulos == r]) <= limite
                                 for r in np.unique(rotulos)):
            return rotulos
        k += 1


def niveis(precos, preco_atual, rotular, min_toques=MIN_TOQUES):
    """Agrupa `precos` com `rotular` e devolve ate 3 suportes e 3 resistencias
    em torno de `preco_atual`, na mesma ordem de `technical.py` (`sup_min` e o
    mais distante, `res_min` o mais proximo), com "Abismo"/"Foguete"."""
    rotulos = rotular(precos)
    centros = []
    for r in np.unique(rotulos):
        grupo = precos[rotulos == r]
        if len(grupo) >= min_toques:
            centros.append(round(float(np.median(grupo)), 2))
    abaixo = sorted((c for c in centros if c < preco_atual), reverse=True)[:3]
    acima = sorted(c for c in centros if c > preco_atual)[:3]
    abaixo += ["Abismo"] * (3 - len(abaixo))
    acima += ["Foguete"] * (3 - len(acima))
    return dict(zip(CAMPOS_SUP + CAMPOS_RES, abaixo[::-1] + acima))


def aplica_niveis_hierarquicos(df):
    """Grava nas colunas `*_by_mslf` os niveis do clustering hierarquico sobre
    topos e fundos, e recalcula `momentum_break_by_mslf` a partir deles (mesma
    regra do legado). `std_raking_value_by_mslf` continua sendo o do legado:
    nao ha equivalente no clustering."""
    resultado = niveis(pontos_pivo(df), float(df["Adj Close"].iloc[-1]),
                       rotulos_hierarquico)
    for campo, valor in resultado.items():
        df[campo] = valor
    valores = list(resultado.values())
    momentum = 0
    if valores.count("Foguete") >= 2:
        momentum = 1
    elif valores.count("Abismo") >= 2:
        momentum = -1
    df["momentum_break_by_mslf"] = momentum
    return df


def compara_ticker(ticker, df):
    """Uma linha por metodo (atual = legado, + 4 combinacoes) para o mesmo OHLCV."""
    # Import local: `technical` importa este modulo.
    from robusta import technical

    preco = float(df["Adj Close"].iloc[-1])
    atual = technical.add_price_concentration_levels_by_me(df.copy()).iloc[-1]
    resultados = {"atual": {c: atual[c] for c in CAMPOS_SUP + CAMPOS_RES}}
    for base, pontos in (("pivos", pontos_pivo(df)), ("todos", pontos_todos(df))):
        for nome, rotular in (("kmeans", rotulos_kmeans),
                              ("hier", rotulos_hierarquico)):
            resultados[f"{nome}_{base}"] = niveis(pontos, preco, rotular)
    return [{"ticker": ticker, "preco": round(preco, 2), "metodo": metodo, **valores}
            for metodo, valores in resultados.items()]


def resume(tabela):
    """Por metodo: quantidade de sentinelas e distancia mediana (%) do preco
    ate o suporte e a resistencia mais proximos."""
    linhas = []
    for metodo, grupo in tabela.groupby("metodo", sort=False):
        def distancia(campo):
            nivel = pd.to_numeric(grupo[campo], errors="coerce")
            return round(float(((nivel / grupo["preco"] - 1).abs() * 100).median()), 2)

        linhas.append({
            "metodo": metodo,
            "abismos": int((grupo[list(CAMPOS_SUP)] == "Abismo").sum().sum()),
            "foguetes": int((grupo[list(CAMPOS_RES)] == "Foguete").sum().sum()),
            "dist_suporte_proximo_pct": distancia("sup_max_by_mslf"),
            "dist_resistencia_proxima_pct": distancia("res_min_by_mslf"),
        })
    return pd.DataFrame(linhas)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m robusta.clustering")
    parser.add_argument("--tickers", nargs="+", help="tickers base (padrao: lista)")
    parser.add_argument("--saida", default="saida_clustering.xlsx")
    args = parser.parse_args(argv)

    linhas, falhas = [], []
    for ticker in tqdm(args.tickers or data.ler_lista_tickers(), unit="ticker"):
        df = data.baixa_cotacoes_yahoo(f"{ticker}.SA")
        if not df.empty:
            df = df.dropna(subset=["High", "Low", "Close", "Adj Close"])
        if df.empty:
            falhas.append(ticker)
            continue
        linhas += compara_ticker(ticker, df.reset_index())

    if not linhas:
        raise SystemExit("Nenhum ticker com cotacoes; nada gravado.")
    tabela = pd.DataFrame(linhas)
    resumo = resume(tabela)
    with pd.ExcelWriter(args.saida) as xlsx:
        tabela.to_excel(xlsx, sheet_name="niveis", index=False)
        resumo.to_excel(xlsx, sheet_name="resumo", index=False)
    print(resumo.to_string(index=False))
    if falhas:
        print(f"Sem cotacoes ({len(falhas)}): {', '.join(falhas)}")
    print(f"Gravado em {args.saida}")


if __name__ == "__main__":
    main()
