"""As 16 formas do quadro Geometry e as 11 do quadro Terrain do GEO5 2024 Cantilever Wall, com os campos e nomes de lá.

Coordenadas: x a partir da ponta da sapata, para trás; z para baixo a partir do topo da parede. Inclinações s:1
(s na vertical para 1 na horizontal); s = 0 é face vertical, como no GEO5.
"""
from __future__ import annotations

DENTE = ("x1", "x2", "x3")
_F = (("frente inclinada", ("k", "h", "xx", "v1", "v2", "s1")), ("parede inclinada para trás", ("k", "h", "xx", "v1", "v2", "s2")),
      ("frente inclinada, com console", ("k", "h", "h1", "h2", "xx", "v1", "v2", "v3", "s1")),
      ("tardoz inclinado", ("k", "h", "xx", "v1", "v2", "s2")), ("tardoz em degrau", ("k", "h", "h1", "xx", "v1", "v2", "v3")),
      ("duas faces inclinadas", ("k", "h", "xx", "v1", "v2", "s1", "s2")),
      ("mísula na base da parede", ("k", "h", "h1", "xx", "v1", "v2", "s1", "s2")))
MUROS = {}
for i, (nome, campos) in enumerate(_F):
    MUROS[2 * i + 1] = (nome + ", com dente", campos + DENTE)
    MUROS[2 * i + 2] = (nome, campos)
MUROS[15] = ("muro em L, sem ponta", ("k", "h", "h1", "xx", "v2", "s2"))
MUROS[16] = ("parede e base inclinadas", ("k", "h", "xx", "z1", "z2", "v1", "v2", "x1", "k1", "shank"))

CAMPOS = {
    "k": ("k", "m", "espessura no topo da parede"), "h": ("h", "m", "altura da parede, do topo até a sapata"),
    "h1": ("h1", "m", "profundidade do console, do degrau ou do início da mísula"), "h2": ("h2", "m", "espessura do console"),
    "xx": ("xx", "m", "espessura da sapata (na ponta, se a base for inclinada)"),
    "z1": ("z1", "m", "queda do topo da sapata, da parede até a ponta"), "z2": ("z2", "m", "queda do topo da sapata, da parede até o talão"),
    "v1": ("v1", "m", "ponta da sapata (toe), à frente da parede"), "v2": ("v2", "m", "talão da sapata (heel), sob a terra contida"),
    "v3": ("v3", "m", "comprimento do console ou largura do degrau"),
    "x1": ("x1", "m", "altura do dente, medida do topo da sapata; na forma 16, espessura da sapata no talão"),
    "x2": ("x2", "m", "largura do dente"), "x3": ("x3", "m", "distância do dente até o fim do talão"),
    "k1": ("k1", "m", "recuo do topo da parede em relação ao pé"), "shank": ("Shank", "m", "espessura da parede junto à sapata"),
    "s1": ("s1:1", "-", "inclinação da face da frente; 0 = vertical"), "s2": ("s2:1", "-", "inclinação do tardoz; 0 = vertical"),
}
TERRENOS = {
    1: ("horizontal", ()), 2: ("inclinado sem fim", ("s",)), 3: ("sobe e fica horizontal", ("d", "s")), 4: ("desce e fica horizontal", ("d", "s")),
    5: ("horizontal, sobe e fica horizontal", ("x1", "x2", "z1")), 6: ("sobe, crista e desce", ("x1", "x2", "x3", "x4", "z1", "z2")),
    7: ("dois taludes com berma", ("x1", "x2", "x3", "x4", "z1", "z2")), 8: ("horizontal, desce e fica horizontal", ("x1", "x2", "z1")),
    9: ("degrau para baixo", ("x1", "z1")), 10: ("sobe e tem degrau para baixo", ("x1", "x2", "x3", "z1", "z2")), 11: ("por pontos", ("pontos",)),
}
CAMPOS_T = {"s": ("1:s", "-", "inclinação do talude: s na horizontal para 1 na vertical"), "d": ("d", "m", "comprimento horizontal do talude"),
            **{f"x{i}": (f"x{i}", "m", "distância horizontal do trecho") for i in range(1, 5)},
            "z1": ("z1", "m", "altura do primeiro desnível"), "z2": ("z2", "m", "altura do segundo desnível"),
            "pontos": ("x z; x z; ...", "m", "distância do muro e cota (z para baixo) de cada ponto, como na tabela do GEO5")}


def _incl(a, s):
    return a / s if s else 0.0


def muro(forma, g):
    """Contorno do muro. 'tras': do topo de trás até o fim do talão (inclui console). 'pe': (x0, x1) da parede na sapata."""
    v = {k: g.get(k, 0.0) for k in CAMPOS}
    k, h, h1, xx, a = v["k"], v["h"], v["h1"], v["xx"], v["v1"]
    par = forma - 1 + forma % 2 if forma < 15 else forma            # 1, 3, 5, ... = família
    if forma == 16:
        b, p0, p1 = a + v["shank"] + v["v2"], a, a + v["shank"]
        pts_f = [(a + v["k1"], 0.0), (a, h), (0.0, h + v["z1"]), (0.0, h + v["z1"] + xx)]
        tras = [(a + v["k1"] + k, 0.0), (p1, h), (b, h + v["z2"]), (b, h + v["z2"] + v["x1"])]
        return dict(pts=pts_f + tras[::-1], fr=pts_f[:3], tras=tras, pe=(p0, p1), B=b, zt=h + v["z1"] + xx, zd=tras[-1][1], h_ponta=xx + v["z1"],
                    h_talao=v["x1"] + v["z2"], hs=h, base=[(0.0, h + v["z1"] + xx), (b, tras[-1][1])])
    hinc = h - h1 if par in (13, 15) else h
    d1 = _incl(hinc, v["s1"]) if par in (1, 5, 11, 13) else 0.0
    d2 = _incl(hinc, v["s2"]) if par in (3, 7, 11, 13, 15) else 0.0
    if par == 15:
        a = 0.0
    if par == 3:                                                     # as duas faces paralelas
        fr, tr = [(a + d2, 0.0), (a, h)], [(a + d2 + k, 0.0), (a + k, h)]
    elif par in (13, 15):
        fr, tr = [(a + d1, 0.0), (a + d1, h1), (a, h)], [(a + d1 + k, 0.0), (a + d1 + k, h1), (a + d1 + k + d2, h)]
    elif par == 9:
        fr, tr = [(a, 0.0), (a, h)], [(a + k, 0.0), (a + k, h1), (a + k + v["v3"], h1), (a + k + v["v3"], h)]
    else:
        fr, tr = [(a + d1, 0.0), (a, h)], [(a + d1 + k, 0.0), (a + d1 + k + d2, h)]
        if par == 5:
            x, z2 = a + d1 + k, h1 + v["h2"]
            tr = [(x, 0.0), (x, h1), (x + v["v3"], h1), (x + v["v3"], z2), (x, z2), (x, h)]
    p0, p1 = fr[-1][0], tr[-1][0]
    b, zf = p1 + v["v2"], h + xx
    tras = tr + [(b, h), (b, zf)]
    base = [(0.0, zf), (b, zf)]
    if forma < 15 and forma % 2:
        xd, xe, zd = b - v["x3"], b - v["x3"] - v["x2"], h + v["x1"]
        base = [(0.0, zf), (xe, zf), (xe, zd), (xd, zd), (xd, zf), (b, zf)]
    pts = fr + [(0.0, h), (0.0, zf)] + base[1:-1] + tras[::-1]
    lim = [p for i, p in enumerate(pts) if p != pts[i - 1]]
    return dict(pts=lim, fr=fr + [(0.0, h)], tras=tras, pe=(p0, p1), B=b, zt=zf, zd=max(z for _, z in base), h_ponta=xx, h_talao=xx, hs=h, base=base)


def pontos(txt):
    out = []
    for par in str(txt or "").split(";"):
        v = par.replace(",", ".").split()
        if v:
            if len(v) != 2:
                raise ValueError(f"ponto '{par.strip()}': escreva a distância e a cota separadas por espaço")
            out.append((float(v[0]), float(v[1])))
    return out


def terreno(tipo, t):
    """Pontos (dx, dz) a partir do muro, z para baixo, e a inclinação final dz/dx."""
    v = {k: t.get(k, 0.0) for k in CAMPOS_T}
    x1, x2, x3, x4, z1, z2 = (v[k] for k in ("x1", "x2", "x3", "x4", "z1", "z2"))
    inc = 1 / v["s"] if v["s"] else 0.0
    if tipo == 2:
        return [(0.0, 0.0)], -inc
    P = {1: [], 3: [(v["d"], -v["d"] * inc)], 4: [(v["d"], v["d"] * inc)], 5: [(x1, 0.0), (x1 + x2, -z1)],
         6: [(x1, 0.0), (x1 + x2, -z1), (x1 + x2 + x3, -z1), (x1 + x2 + x3 + x4, z2 - z1)],
         7: [(x1, 0.0), (x1 + x2, -z1), (x1 + x2 + x3, -z1), (x1 + x2 + x3 + x4, -z1 - z2)],
         8: [(x1, 0.0), (x1 + x2, z1)], 9: [(x1, 0.0), (x1, z1)],
         10: [(x1, 0.0), (x1 + x2, -z1), (x1 + x2 + x3, -z1), (x1 + x2 + x3, z2 - z1)]}
    pts = pontos(v["pontos"]) if tipo == 11 else P[tipo]
    return [(0.0, 0.0)] + [p for p in pts if p != (0.0, 0.0)], 0.0


def cota(pts, m, x):
    """Profundidade do terreno na distância x do muro (no degrau, vale o lado mais alto)."""
    for (a, za), (b, zb) in zip(pts, pts[1:]):
        if x <= b:
            return min(za, zb) if b == a else za + (zb - za) * (x - a) / (b - a)
    return pts[-1][1] + m * (x - pts[-1][0])
