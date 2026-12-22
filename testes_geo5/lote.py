"""Vários casos no Cantilever Wall: cálculo manual contra GEO5. Uso: python testes_geo5/lote.py <pasta> [nomes]"""
import json, sys, time, traceback, warnings
from pathlib import Path
AQ = Path(__file__).resolve().parent
sys.path[:0] = [str(AQ.parent)]
sys.stdout.reconfigure(encoding="utf-8")
from muro import memoria
from muro.calculo import calcular
from muro.caso import normalizar
from muro.geo5 import cantilever as K
warnings.filterwarnings("ignore")
S = AQ / sys.argv[1]
B = json.loads((AQ.parent / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
g = dict(k=.25, h=3.6, h1=1.2, h2=.3, xx=.4, z1=.1, z2=.2, v1=.7, v2=2.3, v3=.4, x1=.8, x2=.4, x3=.3, k1=.5, shank=.45, s1=20, s2=18)
from muro import formas as F
def m(n, **k): return dict(forma=n, muro={x: {**g, **k}[x] for x in F.MUROS[n][1]})
um = [{"nome": "Areia", "espessura": 20, "gamma": 18, "gamma_sat": 20, "phi": 32, "c": 0, "E": 30, "nu": .3}]
CASOS = {
    "exemplo": {}, "agua": dict(zw=2.0, zwf=3.4), "talude": dict(terreno_tipo=2, terreno={"s": 3}, camadas=um, ff_solo="Areia"),
    "sobe_desce": dict(terreno_tipo=10, terreno=dict(x1=1.5, x2=2, x3=2, z1=1, z2=1), camadas=um, ff_solo="Areia"),
    "bancada": dict(terreno_tipo=7, terreno=dict(x1=1, x2=2, x3=1.5, x4=2, z1=1, z2=1), camadas=um, ff_solo="Areia"),
    "berma_crista": dict(terreno_tipo=7, terreno=dict(x1=0, x2=1.5, x3=1.5, x4=2, z1=.75, z2=1), camadas=um, ff_solo="Areia"),
    "crista_desce": dict(terreno_tipo=6, terreno=dict(x1=0, x2=2, x3=1.5, x4=2, z1=1, z2=1), camadas=um, ff_solo="Areia"),
    "pontos": dict(terreno_tipo=11, terreno=dict(pontos="1 0; 3 -0.8; 4.5 -0.8; 6 -1.5"), camadas=um, ff_solo="Areia"),
    "desce_perto": dict(terreno_tipo=4, terreno=dict(d=1.5, s=2), camadas=um, ff_solo="Areia"),
    "desce_longe": dict(terreno_tipo=8, terreno=dict(x1=1, x2=1.5, z1=.75), camadas=um, ff_solo="Areia"),
    "degrau": dict(terreno_tipo=9, terreno=dict(x1=3.5, z1=1), camadas=um, ff_solo="Areia"),
    "dente": m(1), "console": m(6), "misula": m(14), "forma16": m(16), "em_L": m(15), "recuado": m(4), "degrau_tardoz": m(10),
}
for i, nome in enumerate(sys.argv[2:] or CASOS):
    if i:
        time.sleep(75)                     # a trava já está solta: deixa os outros apps entrarem
    try:
        p = S / nome; p.mkdir(parents=True, exist_ok=True)
        c = normalizar({**json.loads(json.dumps(B)), **CASOS[nome], "nome": nome})
        r = calcular(c)
        x = K.rodar(c, r, p, lambda t: None)
        (p / "geo5.json").write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8")
        (p / "memoria.html").write_text(memoria.html(c, r, x), encoding="utf-8")
        print(f"\n== {nome}")
        for l in x["comparacao"]:
            dif = (l["manual"] / l["geo5"] - 1) * 100 if l["geo5"] else 0
            print(f"  {l['nome']:52s}{l['manual']:9.3f}{l['geo5']:9.3f}{dif:7.1f}%")
    except Exception as e:
        print(f"\n== {nome} FALHOU: {e}"); traceback.print_exc(limit=-7, file=sys.stdout)
print("FIM")
