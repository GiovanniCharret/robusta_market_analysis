# Suportes e resistências por clustering (design aprovado)

**Intenção:** construir novos níveis, a partir do preço atual, com k-means e clustering
hierárquico, para comparar com os `*_by_mslf` de `technical.py`.

**Objetivos:** arquivo novo `robusta/clustering.py`; duas bases de pontos no mesmo arquivo;
Excel lado a lado (atual, k-means, hierárquico).
**Fora do escopo:** alterar `technical.py`, `latest.json`, o site ou os workflows.

## Abordagens
- A) topos e fundos locais: só viradas reais; menos pontos.
- B) todos os High/Low/Close: mesma base do método atual; marca onde o preço ficou parado.
- **Escolha do usuário: as duas**, comparadas entre si e com o método atual.

## Regras (iguais para A e B, k-means e hierárquico)
- Distância em % (log do preço).
- Grupos com largura máxima de ~3%; isso define o número de clusters.
- Nível = mediana do grupo; mínimo de 2 toques.
- Até 3 suportes abaixo e 3 resistências acima do último `Adj Close`, na mesma ordem de
  `technical.py` (`sup_min` o mais distante); faltando nível: "Abismo" / "Foguete".
- Dependência nova: `scikit-learn`.

## A critério de quem implementa
Janela do topo/fundo local, formato do Excel, como executar.
