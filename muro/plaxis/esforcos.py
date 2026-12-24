"""Esforços no muro a partir das tensões nas interfaces do PLAXIS, por equilíbrio de corpo livre.

Em cada trecho do contorno: σ total de compressão empurra o muro para dentro e τ age ao longo do trecho. Cortando o muro
numa seção, a soma das forças do pedaço livre dá N, V e M na seção. Coordenadas (x, y) com y para cima; contorno anti-horário.
"""
from __future__ import annotations

import math


def _trapezio(a, b, pts):
    """pts: [(s, σ, τ)] ao longo do trecho. Fx, Fy e momento em torno da origem (anti-horário positivo)."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (t[1], -t[0])
    Fx = Fy = M = 0.0
    if not pts:
        return Fx, Fy, M
    pts = sorted(pts)
    if pts[0][0] > 1e-9:
        pts.insert(0, (0.0,) + tuple(pts[0][1:]))
    if pts[-1][0] < L - 1e-9:
        pts.append((L,) + tuple(pts[-1][1:]))
    for (s0, p0, q0), (s1, p1, q1) in zip(pts, pts[1:]):
        ds = s1 - s0
        for w0, w1 in ((2 / 3, 1 / 3), (1 / 3, 2 / 3)):       # integração exata do trecho linear, em dois pontos equivalentes
            s, p, q = s0 * w0 + s1 * w1, p0 / 2, q0 / 2
            if w0 < w1:
                p, q = p1 / 2, q1 / 2
            fx, fy = (-p * n[0] + q * t[0]) * ds, (-p * n[1] + q * t[1]) * ds
            x, y = a[0] + t[0] * s, a[1] + t[1] * s
            Fx, Fy, M = Fx + fx, Fy + fy, M + x * fy - y * fx
    return Fx, Fy, M


def _corta(a, b, pts, dentro):
    """Parte do trecho dentro do corpo livre (dentro(x, y) > 0, função linear), com os pontos interpolados no corte."""
    fa, fb = dentro(*a), dentro(*b)
    if fa <= 1e-9 and fb <= 1e-9:
        return None
    if fa >= -1e-9 and fb >= -1e-9:
        return a, b, pts
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    sc = L * fa / (fa - fb)
    c = (a[0] + (b[0] - a[0]) * sc / L, a[1] + (b[1] - a[1]) * sc / L)
    val = lambda s: _interp(sorted(pts), s)
    if fa > 0:
        return a, c, [q for q in pts if q[0] < sc] + ([(sc, *val(sc))] if pts else [])
    return c, b, ([(0.0, *val(sc))] if pts else []) + [(q[0] - sc, q[1], q[2]) for q in pts if q[0] > sc]


def _interp(pts, s):
    if s <= pts[0][0]:
        return pts[0][1:]
    for p, q in zip(pts, pts[1:]):
        if p[0] <= s <= q[0]:
            w = (s - p[0]) / (q[0] - p[0]) if q[0] > p[0] else 0.0
            return tuple(u + (v - u) * w for u, v in zip(p[1:], q[1:]))
    return pts[-1][1:]


def agua_livre(ar, zwf, gw, zlim):
    """Pressão da água livre na frente, nos trechos do muro sem solo encostado, abaixo do NA da frente."""
    L = math.hypot(ar["b"][0] - ar["a"][0], ar["b"][1] - ar["a"][1])
    u = lambda y: gw * max(-y - zwf, 0.0)
    n = 200
    return [(L * i / n, u(ar["a"][1] + (ar["b"][1] - ar["a"][1]) * i / n), 0.0) for i in range(n + 1)] if zwf < zlim else []


def resultante(trechos, muro, gama, dentro=None):
    """Força e momento na origem do corpo livre: contato + peso. trechos: [(a, b, pts)]."""
    from shapely.geometry import Polygon, box
    F = [0.0, 0.0, 0.0]
    pol = Polygon(muro)
    if dentro:
        g, (xa, ya, xb, yb) = dentro
        pol = pol.intersection(box(xa, ya, xb, yb))
        # o corpo livre é o lado da reta, limitado à caixa (parede, ponta, talão ou console)
        trechos = [t for t in (_corta(a, b, p, g) for a, b, p in trechos) if t and all(xa - 1e-6 <= q[0] <= xb + 1e-6 and ya - 1e-6 <= q[1] <= yb + 1e-6 for q in t[:2])]
    for a, b, p in trechos:
        for i, v in enumerate(_trapezio(a, b, p)):
            F[i] += v
    W = gama * pol.area
    F[1] -= W
    F[2] -= W * pol.centroid.x if W else 0.0
    return {"Fx": F[0], "Fy": F[1], "M0": F[2], "W": W}


def no_ponto(r, x, y):
    return r["M0"] - x * r["Fy"] + y * r["Fx"]


def secoes(c, geo):
    """Corpos livres: chave → (função do lado livre, caixa, centro da seção, nome, espessura, sinal do momento, eixo)."""
    g, (p0, p1), hs, B, zd = c["muro"], geo["pe"], geo["hs"], geo["B"], geo["zd"]
    xs = [x for x, _ in geo["muro"]]
    xa, xb = min(xs) - 1, max(xs) + 1
    m = c["geo"]
    cima = lambda z: ((lambda x, y: y + z), (xa, -z, xb, 1.0))
    out = {"parede": (*cima(hs), ((p0 + p1) / 2, -hs), "Parede, no pé", p1 - p0)}
    h1 = g.get("h1", 0)
    if h1 > c["terreno_h"] and c["forma"] in (9, 10, 13, 14, 15):
        xt = m["tras"][0][0]
        out["parede_h1"] = (*cima(h1), (xt - g["k"] / 2, -h1), "Parede, na mudança de seção", g["k"])
    topo_p = hs + (g.get("z1", 0) if c["forma"] == 16 else 0)
    if p0 > 1e-9:
        out["ponta"] = ((lambda x, y: p0 - x), (xa, -zd - 1, p0, -hs), (p0, -(hs + geo["zt"]) / 2), "Ponta", m["h_ponta"])
    if B - p1 > 1e-9:
        alt = m["h_talao"] if c["forma"] != 16 else g["xx"] + g["z1"]
        out["talao"] = ((lambda x, y: x - p1), (p1, -zd - 1, xb, -hs), (p1, -(hs + geo["zt"]) / 2), "Talão", alt)
    if c["forma"] in (5, 6) and g["v3"] > 0:
        xt = m["tras"][0][0]
        out["console"] = ((lambda x, y: x - xt), (xt, -(h1 + g["h2"]), xt + g["v3"], -h1), (xt, -(h1 + g["h2"] / 2)), "Console", g["h2"])
    return out


def calcular(c, geo, contato, com_agua_final=True):
    """contato: lista, por aresta, de [(s, σ total de compressão, τ)] lida do PLAXIS (None = sem interface)."""
    zwf = geo["niveis_final"][0] if geo["niveis_final"] and com_agua_final else 1e9
    livre = geo["zt"] - c["hf"]
    base = []
    for a, p in zip(geo["arestas"], contato):
        base.append((a["a"], a["b"], p if p is not None else agua_livre(a, zwf, c["gamma_w"], livre)))
    # o sinal de τ do PLAXIS é um só para todo o contorno: vale o que fecha o equilíbrio do muro
    cand = []
    for s in (1.0, -1.0):
        tr = [(a, b, [(u, p, s * q) for u, p, q in pts]) for a, b, pts in base]
        r = resultante(tr, geo["muro"], c["gamma_conc"])
        cand.append((math.hypot(r["Fx"], r["Fy"]) / r["W"], s, tr, r))
    erro, s, tr, tot = min(cand, key=lambda v: v[0])
    out = {"sinal_tau": s, "erro_equilibrio": erro, "secoes": {}}
    for k, (f, cx, (x, y), nome, h) in secoes(c, geo).items():
        r = resultante(tr, geo["muro"], c["gamma_conc"], (f, cx))
        M = no_ponto(r, x, y)
        if k.startswith("parede"):                           # M > 0 traciona a face da terra: o empuxo empurra para −x
            out["secoes"][k] = {"nome": nome, "h": h, "Mk": M, "Vk": -r["Fx"], "Nk": -r["Fy"]}
        else:                                                 # M > 0 traciona a face de baixo
            out["secoes"][k] = {"nome": nome, "h": h, "Mk": -M if k == "ponta" else M, "Vk": r["Fy"], "Nk": r["Fx"] if k != "ponta" else -r["Fx"]}
    # reação do solo sob a base
    B = geo["B"]
    F = [0.0, 0.0, 0.0]
    diag, frente = [], 0.0
    for a, (p, q, pts) in zip(geo["arestas"], tr):
        if a["grupo"] == "frente":
            frente += _trapezio(p, q, pts)[0]
        if a["grupo"] == "natural":                          # fundo e faces do dente: tudo o que a fundação devolve ao muro
            for i, v in enumerate(_trapezio(p, q, pts)):
                F[i] += v
        if a["base"]:
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            diag += [(p[0] + (q[0] - p[0]) * s_ / L, sg, ta) for s_, sg, ta in pts]
    xr = (F[2] - geo["zt"] * F[0]) / F[1] if F[1] > 1e-6 else None   # onde a resultante cruza o plano da base (y = −zt)
    out["base"] = {"V": F[1], "H": F[0], "frente": frente, "x": xr, "e": B / 2 - xr if xr is not None else None, "diagrama": sorted(diag)}
    return out
