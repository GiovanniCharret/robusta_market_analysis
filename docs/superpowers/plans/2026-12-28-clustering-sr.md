# Clustering de suportes e resistências - plano

**Goal:** níveis por k-means e hierárquico, em duas bases de pontos, comparados com o atual.
**Spec:** docs/superpowers/specs/2026-12-28-clustering-sr-design.md
**Constraints:** não alterar `technical.py`, JSON, site ou workflows; testes sem rede; nomes em português.
**Review focus:** menos de 2 pontos; preço na máxima/mínima; histórico vazio; NaN em High/Low/Close; ticker sem pivôs.

## Task 1: `robusta/clustering.py` + `tests/test_clustering.py`
- `pontos_pivo(df, janela=5) -> np.ndarray`, `pontos_todos(df) -> np.ndarray`
- `rotulos_hierarquico(precos, largura=0.03)`, `rotulos_kmeans(precos, largura=0.03)`
- `niveis(precos, preco_atual, rotular, min_toques=2) -> dict` com as 6 chaves `sup_*`/`res_*`
- [ ] testes falhando -> implementação -> testes passando

## Task 2: comparação
- `compara_ticker(ticker, df) -> list[dict]` (atual + 4 combinações), `resume(tabela)`, `main(argv)`
- [ ] teste com fixtures -> implementação -> `requirements.txt` ganha `scikit-learn` -> execução real
