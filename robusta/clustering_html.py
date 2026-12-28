"""Gera um HTML com topos, fundos e niveis (k-means x hierarquico) dos papeis
acompanhados em `site/data/carteira.json`. Nao faz parte do site publicado.

Uso: `python -m robusta.clustering_html [--saida arquivo.html]`
"""

import argparse
import json

import numpy as np
import pandas as pd

from robusta import clustering, config, data

CARTEIRA = config.RAIZ / "site" / "data" / "carteira.json"
SAIDA = config.RAIZ / "planning" / "clustering_sr.html"
ROTULADORES = {"kmeans": clustering.rotulos_kmeans,
               "hier": clustering.rotulos_hierarquico}


def _pivos(df):
    """Topos e fundos com o indice do pregao (mesma regra de `pontos_pivo`)."""
    tamanho = 2 * clustering.JANELA_PIVO + 1
    pontos = []
    for coluna, tipo, extremo in (("High", "topo", "max"), ("Low", "fundo", "min")):
        serie = df[coluna].reset_index(drop=True)
        janela = serie.rolling(tamanho, center=True)
        for i, valor in serie[serie == getattr(janela, extremo)()].items():
            pontos.append({"i": int(i), "v": round(float(valor), 2), "tipo": tipo})
    return pontos


def dados_ticker(ticker, df):
    """Tudo o que o HTML precisa de um ticker."""
    linhas = {l["metodo"]: l for l in clustering.compara_ticker(ticker, df)}
    brutos = clustering.pontos_pivo(df)
    pivos = _pivos(df)
    preco = linhas["atual"]["preco"]

    metodos = {}
    for chave, rotular in ROTULADORES.items():
        linha = linhas[f"{chave}_pivos"]
        escolhidos = {linha[c] for c in clustering.CAMPOS_SUP + clustering.CAMPOS_RES
                      if not isinstance(linha[c], str)}
        rotulos = rotular(brutos)
        niveis = {}
        for r in np.unique(rotulos):
            indices = np.flatnonzero(rotulos == r)
            valor = round(float(np.median(brutos[indices])), 2)
            if len(indices) >= clustering.MIN_TOQUES and valor in escolhidos:
                # `pivos` segue a mesma ordem de `brutos` (topos, depois fundos).
                niveis[valor] = {"v": valor, "membros": indices.tolist(),
                                 "tipo": "sup" if valor < preco else "res"}
        metodos[chave] = [niveis[v] for v in sorted(niveis, reverse=True)]

    atual = linhas["atual"]
    return {
        "ticker": ticker,
        "preco": preco,
        "datas": pd.to_datetime(df["Date"]).dt.strftime("%d/%m/%y").tolist(),
        "fechamento": df["Close"].astype(float).round(2).tolist(),
        "pivos": pivos,
        "metodos": metodos,
        "tabela": {m: [l[c] for c in clustering.CAMPOS_SUP + clustering.CAMPOS_RES]
                   for m, l in (("legado", atual), ("k-means", linhas["kmeans_pivos"]),
                                ("hierárquico", linhas["hier_pivos"]))},
    }


def gera_html(dados, data_geracao):
    """Pagina autocontida (sem recursos externos)."""
    bloco = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    return _MODELO.replace("__DATA__", data_geracao).replace("__DADOS__", bloco)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m robusta.clustering_html")
    parser.add_argument("--saida", default=str(SAIDA))
    args = parser.parse_args(argv)

    dados, falhas = [], []
    for ticker in json.loads(CARTEIRA.read_text(encoding="utf-8"))["tickers"]:
        df = data.baixa_cotacoes_yahoo(f"{ticker}.SA")
        if not df.empty:
            df = df.dropna(subset=["High", "Low", "Close", "Adj Close"])
        if df.empty:
            falhas.append(ticker)
            continue
        dados.append(dados_ticker(ticker, df.reset_index()))
    if not dados:
        raise SystemExit("Nenhum ticker com cotacoes; nada gravado.")

    with open(args.saida, "w", encoding="utf-8") as arquivo:
        arquivo.write(gera_html(dados, pd.Timestamp.now().strftime("%d/%m/%Y %H:%M")))
    if falhas:
        print(f"Sem cotacoes: {', '.join(falhas)}")
    print(f"Gravado em {args.saida}")


_MODELO = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ROBUSTA · clustering</title>
<style>
:root{--ivory:#FAF9F5;--slate:#141413;--clay:#D97757;--olive:#788C5D;--rust:#8A3B1E;
--g150:#F0EEE6;--g300:#D1CFC5;--g500:#87867F;--g700:#3D3D3A;
--mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--ivory);color:var(--g700);line-height:1.55}
main{max-width:1180px;margin:0 auto;padding:40px 20px 72px}
h1{font-family:ui-serif,Georgia,serif;color:var(--slate);font-weight:600;text-align:center}
.sub,.legenda,nav{font-family:var(--mono);font-size:12px;color:var(--g500);text-align:center}
.legenda{margin-top:14px}.legenda span{margin:0 8px;white-space:nowrap}
nav{margin:14px 0}nav a{color:var(--clay);margin:0 8px;text-decoration:none}
section{background:#fff;border:1px solid var(--g150);border-radius:10px;padding:18px;margin-top:24px}
h2{font-family:var(--mono);color:var(--slate);font-size:18px}h2 small{color:var(--clay);font-size:14px;margin-left:10px}
.paineis{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:18px;margin-top:8px}
h3{font-family:var(--mono);font-size:12px;color:var(--g500);font-weight:600;letter-spacing:.06em}
svg{width:100%;height:auto;display:block;font-family:var(--mono)}
.rolagem{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-family:var(--mono);font-size:12px;margin-top:12px;font-variant-numeric:tabular-nums}
th,td{padding:5px 8px;border-bottom:1px solid var(--g150);text-align:right;white-space:nowrap}
th{color:var(--g500);font-weight:600}th:first-child,td:first-child{text-align:left}
td.s{font-style:italic;color:var(--g500)}
#dica{position:fixed;pointer-events:none;background:var(--slate);color:#fff;font-family:var(--mono);font-size:11px;padding:6px 9px;border-radius:5px;white-space:pre;display:none}
@media(max-width:520px){.paineis{grid-template-columns:1fr}}
</style>
</head>
<body>
<main>
<h1>ROBUSTA · clustering</h1>
<div class="sub">topos e fundos locais · 2 anos · gerado em __DATA__</div>
<div class="legenda"><span>▲ topo</span><span>▼ fundo</span>
<span style="color:var(--olive)">━ suporte</span><span style="color:var(--rust)">━ resistência</span>
<span style="color:var(--clay)">┄ preço atual</span><span>cinza claro: fora dos níveis exibidos</span></div>
<nav id="nav"></nav>
<div id="conteudo"></div>
</main>
<div id="dica"></div>
<script>
const DADOS = __DADOS__;
const fmt = v => v.toLocaleString("pt-BR",{minimumFractionDigits:2,maximumFractionDigits:2});
const pct = (v,p) => (v>p?"+":"−") + Math.abs((v/p-1)*100).toFixed(1).replace(".",",") + "%";
const cor = t => t==="sup" ? "#788C5D" : "#8A3B1E";
const dica = document.getElementById("dica");

function el(nome, attrs, pai, texto){
  const e = document.createElementNS("http://www.w3.org/2000/svg", nome);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (texto !== undefined) e.textContent = texto;
  if (pai) pai.appendChild(e);
  return e;
}
function html(nome, pai, texto, classe){
  const e = document.createElement(nome);
  if (texto !== undefined) e.textContent = texto;
  if (classe) e.className = classe;
  pai.appendChild(e);
  return e;
}
function comDica(alvo, texto){
  alvo.addEventListener("pointermove", ev => {
    dica.textContent = texto; dica.style.display = "block";
    dica.style.left = Math.min(ev.clientX+12, innerWidth-dica.offsetWidth-4)+"px";
    dica.style.top = (ev.clientY+12)+"px";
  });
  alvo.addEventListener("pointerleave", () => dica.style.display = "none");
}

function grafico(d, niveis){
  const L=560, A=340, esq=42, dir=104, topo=10, base=22;
  const svg = el("svg",{viewBox:`0 0 ${L} ${A}`,role:"img","aria-label":"Preço, topos, fundos e níveis de "+d.ticker});
  const todos = d.fechamento.concat(d.pivos.map(p=>p.v));
  let min = Math.min(...todos), max = Math.max(...todos);
  const folga = (max-min)*.04; min-=folga; max+=folga;
  const n = d.fechamento.length;
  const x = i => esq + i/(n-1||1)*(L-esq-dir);
  const y = v => topo + (max-v)/(max-min)*(A-topo-base);
  for (let k=0;k<=4;k++){
    const v = min+(max-min)*k/4;
    el("line",{x1:esq,x2:L-dir,y1:y(v),y2:y(v),stroke:"#F0EEE6"},svg);
    el("text",{x:esq-5,y:y(v)+3,"text-anchor":"end","font-size":10,fill:"#87867F"},svg,fmt(v));
  }
  [0,Math.floor(n/2),n-1].forEach((i,k)=>el("text",{x:x(i),y:A-6,"text-anchor":["start","middle","end"][k],"font-size":10,fill:"#87867F"},svg,d.datas[i]));
  el("polyline",{points:d.fechamento.map((v,i)=>x(i)+","+y(v)).join(" "),fill:"none",stroke:"#87867F","stroke-width":1.3},svg);

  // rótulos à direita, afastados para não colidir
  const rotulos = niveis.map(nv=>({y:y(nv.v),t:`${fmt(nv.v)} ${pct(nv.v,d.preco)}`,c:cor(nv.tipo)}))
    .concat([{y:y(d.preco),t:`${fmt(d.preco)} atual`,c:"#D97757"}]).sort((a,b)=>a.y-b.y);
  rotulos.forEach((r,i)=>r.py = Math.max(r.y, i ? rotulos[i-1].py+12 : topo));
  for (let i=rotulos.length-1, teto=A-base; i>=0; i--){ rotulos[i].py = Math.min(rotulos[i].py, teto); teto = rotulos[i].py-12; }

  const dono = new Map();
  niveis.forEach(nv=>nv.membros.forEach(m=>dono.set(m,nv.tipo)));
  for (const nv of niveis){
    el("line",{x1:esq,x2:L-dir,y1:y(nv.v),y2:y(nv.v),stroke:cor(nv.tipo),"stroke-width":2},svg);
    const alvo = el("line",{x1:esq,x2:L-dir,y1:y(nv.v),y2:y(nv.v),stroke:"transparent","stroke-width":9},svg);
    comDica(alvo, `${nv.tipo==="sup"?"suporte":"resistência"} ${fmt(nv.v)}\\n${nv.membros.length} toques · ${pct(nv.v,d.preco)}`);
  }
  el("line",{x1:esq,x2:L-dir,y1:y(d.preco),y2:y(d.preco),stroke:"#D97757","stroke-width":1.5,"stroke-dasharray":"5 4"},svg);
  d.pivos.forEach((p,k)=>{
    const cx=x(p.i), cy=y(p.v), s=p.tipo==="topo"?1:-1;
    const m = el("path",{d:`M${cx} ${cy-4.5*s}L${cx+4.5} ${cy+3.5*s}L${cx-4.5} ${cy+3.5*s}Z`,
      fill:dono.has(k)?cor(dono.get(k)):"#D1CFC5",stroke:"#fff","stroke-width":.8},svg);
    comDica(m, `${p.tipo} ${fmt(p.v)}\\n${d.datas[p.i]}`);
  });
  for (const r of rotulos){
    el("line",{x1:L-dir,x2:L-dir+6,y1:r.y,y2:r.py,stroke:r.c},svg);
    el("text",{x:L-dir+9,y:r.py+3,"font-size":10,fill:"#141413"},svg,r.t);
  }
  return svg;
}

const conteudo = document.getElementById("conteudo");
for (const d of DADOS){
  const a = html("a", document.getElementById("nav"), d.ticker); a.href = "#"+d.ticker;
  const sec = html("section", conteudo); sec.id = d.ticker;
  const h2 = html("h2", sec, d.ticker); html("small", h2, "R$ "+fmt(d.preco));
  const paineis = html("div", sec, undefined, "paineis");
  for (const [chave,nome] of [["kmeans","K-MEANS"],["hier","HIERÁRQUICO"]]){
    const div = html("div", paineis); html("h3", div, nome); div.appendChild(grafico(d, d.metodos[chave]));
  }
  const tab = html("table", html("div", sec, undefined, "rolagem"));
  const cab = html("tr", tab);
  ["método","sup_min","sup_med","sup_max","res_min","res_med","res_max"].forEach(t=>html("th",cab,t));
  for (const [metodo,valores] of Object.entries(d.tabela)){
    const tr = html("tr", tab); html("td", tr, metodo);
    valores.forEach(v => typeof v === "string" ? html("td",tr,v,"s") : html("td",tr,fmt(v)));
  }
}
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
