"""Geometria do modelo do PLAXIS nas 16 formas × 11 terrenos, com e sem água: sem buraco, sobreposição nem lasca. python testes/teste_geometria_plaxis.py"""
import json, math, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from shapely.geometry import Polygon
from shapely.ops import unary_union
from muro import formas as F
from muro.caso import normalizar
from muro.plaxis import entrada as E, modelo as M
base = json.loads((R / "exemplos/exemplo_4m_plaxis.json").read_text(encoding="utf-8"))
g = dict(k=.25, h=4.0, h1=1.2, h2=.3, xx=.5, z1=.1, z2=.3, v1=.8, v2=2.6, v3=.5, x1=.9, x2=.4, x3=.3, k1=.9, shank=.45, s1=20, s2=15)
t = dict(s=4, d=3, x1=1.0, x2=1.5, x3=1.0, x4=1.5, z1=.6, z2=.5, pontos="1 -0,3; 2 -0,2; 4 -0,8")
n = 0
for f, (_, cs) in F.MUROS.items():
    for tt, (_, ct) in F.TERRENOS.items():
        for zw, zwf in ((None, None), (3.0, 4.2), (3.0, None)):
            d = json.loads(json.dumps(base)); d.update(forma=f, muro={k: g[k] for k in cs}, terreno_tipo=tt, terreno={k: t[k] for k in ct}, zw=zw, zwf=zwf)
            c = normalizar(d); G = M.geometria(c, E.normalizar(d, c)); ps = [Polygon(k["pts"]) for k in G["clusters"]]; n += 1
            assert all(q.is_valid and q.area > .005 for q in ps), (f, tt)
            U = unary_union(ps); assert abs(U.area - sum(q.area for q in ps)) < 1e-7 and U.geom_type == "Polygon" and not U.interiors, (f, tt, "sobreposição ou buraco")
            # toda aresta é igual nos dois vizinhos, ou está na borda: o PLAXIS não cria clusters extras
            ar = {}
            for k in G["clusters"]:
                for a, b in zip(k["pts"], k["pts"][1:] + k["pts"][:1]):
                    ar[frozenset((a, b))] = ar.get(frozenset((a, b)), 0) + 1; assert math.dist(a, b) > 9e-4, (f, tt, a, b)
            solto = sum(math.dist(*e) for e, v in ar.items() if v == 1); assert abs(solto - U.exterior.length) < 1e-6, (f, tt, solto, U.exterior.length)
            for a in G["arestas"]: assert ar.get(frozenset((a["a"], a["b"])), 0) == (2 if a["grupo"] else 1), (f, tt, a)
            for q in G["cargas"]: assert ar.get(frozenset((q["a"], q["b"])), 0) == 1, (f, tt, "carga fora da superfície", q)
            assert abs(sum(q["b"][0] - q["a"][0] for q in G["cargas"]) - (G["contorno"][2] - G["terreno"][0][0])) < 2e-4, (f, tt, "carga incompleta")
            # o Line load é por metro da linha: a força total tem de ser q × largura horizontal
            larg = sum(q["b"][0] - q["a"][0] for q in G["cargas"]); assert abs(-sum(q["qy"] * math.dist(q["a"], q["b"]) for q in G["cargas"]) - c["q"] * larg) < 1e-3 * c["q"] * larg, (f, tt, "força da sobrecarga")
print(n, "modelos: geometria sem lascas")
