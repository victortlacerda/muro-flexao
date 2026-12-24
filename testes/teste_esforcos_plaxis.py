"""Equilíbrio do corpo livre com tensões conhecidas no contorno do muro. Rode: python testes/teste_esforcos_plaxis.py"""
import json, math, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from muro import formas as F
from muro.caso import normalizar
from muro.plaxis import entrada as E, esforcos as S, modelo as M
base = json.loads((R / "exemplos/exemplo_4m_plaxis.json").read_text(encoding="utf-8"))
def perto(a, b, t=2e-3): assert abs(a - b) <= t * max(1, abs(b)), (a, b)
def contato(G, campo):
    """Tensões no contorno a partir de um campo (σx, σy) de compressão; τ com o sinal trocado, para testar a escolha do sinal."""
    out = []
    for a in G["arestas"]:
        if a["grupo"] is None: out.append(None); continue
        L = math.dist(a["a"], a["b"]); t = [(q - p) / L for p, q in zip(a["a"], a["b"])]; n = (t[1], -t[0]); q = []
        for i in range(41):
            s = L * i / 40; sx, sy = campo(a, a["a"][0] + t[0] * s, a["a"][1] + t[1] * s)
            fx, fy = -sx * n[0], -sy * n[1]
            q.append((s, -(fx * n[0] + fy * n[1]), -(fx * t[0] + fy * t[1])))
        out.append(q)
    return out
g = dict(k=.25, h=4.0, h1=1.2, h2=.3, xx=.5, z1=.1, z2=.3, v1=.8, v2=2.6, v3=.5, x1=.9, x2=.4, x3=.3, k1=.9, shank=.45, s1=20, s2=15)
for f, (_, cs) in F.MUROS.items():                             # pressão uniforme no contorno inteiro não dá força nem momento
    d = json.loads(json.dumps(base)); d.update(forma=f, muro={k: g[k] for k in cs}); c = normalizar(d); G = M.geometria(c, E.normalizar(d, c))
    r = S.resultante([(a["a"], a["b"], [(0, 50, 0), (math.dist(a["a"], a["b"]), 50, 0)]) for a in G["arestas"]], G["muro"], 0)
    assert max(abs(r[k]) for k in ("Fx", "Fy", "M0")) < 1e-6, (f, r)
d = json.loads(json.dumps(base)); d["ff_tipo"] = "nao"; d["muro"]["s2"] = 0; c = normalizar(d); G = M.geometria(c, E.normalizar(d, c))
H = 3.6; L = 3.2
W = 25 * (.2 * H + L * .4) + 18 * H * 2.3; P = W / L                     # base uniforme que fecha a vertical
o = S.calcular(c, G, contato(G, lambda a, x, y: (.5 * 18 * -y, 18 * -y) if a["grupo"] == "aterro" else (.5 * 18 * 8 / L, P)))
s = o["secoes"]
perto(s["parede"]["Vk"], .5 * 18 * H * H / 2); perto(s["parede"]["Mk"], .5 * 18 * H ** 3 / 6); perto(s["parede"]["Nk"], 25 * .2 * H)
perto(s["ponta"]["Vk"], (P - 10) * .7); perto(s["ponta"]["Mk"], (P - 10) * .7 ** 2 / 2, .06)
perto(s["talao"]["Vk"], (P - 10 - 18 * H) * 2.3); assert s["talao"]["Mk"] < 0, "talão traciona em cima"
perto(o["base"]["V"], W); perto(o["base"]["e"], 0.0, 1e-3)
print({k: {a: round(b, 2) for a, b in v.items() if a != "nome"} for k, v in s.items()})
# tardoz inclinado: o τ entra na conta, e o app acha o sinal pelo equilíbrio
d["muro"]["s2"] = 18; c2 = normalizar(d); G2 = M.geometria(c2, E.normalizar(d, c2)); W2 = 25 * (.3 * H + 3.4 * .4) + 18 * H * 2.4 
o2 = S.calcular(c2, G2, contato(G2, lambda a, x, y: (.5 * 18 * -y, 18 * -y) if a["grupo"] == "aterro" else (.5 * 18 * 8 / 3.4, W2 / 3.4)))
assert o2["sinal_tau"] == -1
# a água livre na frente empurra o muro para trás
d["zw"], d["zwf"] = 2.0, 3.0; c = normalizar(d); G = M.geometria(c, E.normalizar(d, c)); con = [None] * len(G["arestas"])
f = [S.agua_livre(a, 3.0, 10, G["zt"]) for a in G["arestas"]]
r = S.resultante([(a["a"], a["b"], q) for a, q in zip(G["arestas"], f) if a["grupo"] is None], G["muro"], 0); perto(r["Fx"], 10 / 2)
print("esforços: conferem com as contas à mão")
