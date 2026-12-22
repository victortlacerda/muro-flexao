"""Croquis em SVG, em escala: seção do muro com solo, água e empuxos; tensões na base; posição das armaduras."""
from __future__ import annotations

import math
from html import escape

from . import formas as F
from .caso import SEM_AGUA

SOLOS = ("#e9d8b4", "#d9c39a", "#cbb48c", "#dccfb8", "#c7b79b")


def br(v, n=2):
    if v is None:
        return "–"
    if v in (float("inf"), float("-inf")):
        return "∞"
    return f"{v:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _poli(p, fill, extra=""):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in p)}" fill="{fill}" {extra}/>'


def _t(x, y, s, anc="middle", cor="#111", tam=12):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anc}" font-size="{tam}" fill="{cor}">{escape(s)}</text>'


def _cota(o, a, b, rot, campo=None, valor=None, lado=0):
    """Cota entre dois pontos da tela. Com campo, o grupo leva data-campo e data-valor para a edição no desenho."""
    (x0, y0), (x1, y1) = a, b
    cor = "#0a7d2c" if campo else "#111"
    at = f' class="cota" data-campo="{campo}" data-valor="{valor}"' if campo else ""
    vert = abs(x1 - x0) < 1e-6
    t = (4, 0) if vert else (0, 4)
    o.append(f'<g{at}><line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{cor}"/>'
             + "".join(f'<line x1="{x-t[0]:.1f}" y1="{y-t[1]:.1f}" x2="{x+t[0]:.1f}" y2="{y+t[1]:.1f}" stroke="{cor}"/>' for x, y in (a, b))
             + (_t(x0 + (lado or -5), (y0 + y1) / 2 + 4, rot, "start" if lado > 0 else "end", cor, 11) if vert
                else _t((x0 + x1) / 2, y0 + (lado or 14), rot, "middle", cor, 11)) + "</g>")


def _x_linha(linha, z):
    for (xa, za), (xb, zb) in zip(linha, linha[1:]):
        if za <= z <= zb and zb > za:
            return xa + (xb - xa) * (z - za) / (zb - za)
    return linha[-1][0]


def secao(c, r=None, cotas=True):
    from .calculo import faixa, modelo
    md, g = modelo(c), c["muro"]
    H, B = md["zd"], md["B"]
    x0, x1 = -0.30 * H, B + 0.85 * H
    fundo = 1.22 * H
    ter = [(md["xs"] + x, c["terreno_h"] + z) for x, z in md["pts_terreno"]]
    if ter[-1][0] < x1:
        ter.append((x1, ter[-1][1] + md["m_terreno"] * (x1 - ter[-1][0])))
    topo = min([0.0] + [z for x, z in ter if x <= x1] + [md["cota"](x1)])
    k = min(600 / (x1 - x0), 430 / (fundo - topo))
    X, Y = (lambda x: 104 + k * (x - x0)), (lambda z: 84 + k * (z - topo))
    W, A = X(x1) + 20, Y(fundo) + 90
    o = [f'<svg viewBox="0 0 {W:.0f} {A:.0f}" width="100%" style="max-width:{W:.0f}px" font-family="Arial" xmlns="http://www.w3.org/2000/svg">']
    lim = []                                      # terreno cortado em x1
    for (xa, za), (xb, zb) in zip(ter, ter[1:]):
        lim.append((xa, za))
        if xb >= x1:
            lim.append((x1, za + (zb - za) * (x1 - xa) / (xb - xa) if xb > xa else zb))
            break
    else:
        lim.append(ter[-1])
    z0 = md["zt"] - c["hf"]
    # massa de solo: atrás (até a cota do fundo do desenho) e, na frente, só se informada; sem frente, na cota da base
    xf0 = _x_linha(md["fr"][:-1] if len(md["fr"]) > 2 else md["fr"], z0)
    pol = lim + [(x1, fundo), (x0, fundo), (x0, z0), (xf0 if z0 < md['zt'] - g['xx'] else 0.0, z0)] + [p for p in md["fr"] if p[1] > z0] + [(0.0, md["zt"]), (md["B"], md["zt"])] + [p for p in md["tras"][:-1] if p[1] > c["terreno_h"]][::-1]
    z = -1e9
    ac = 0.0
    for i, cm in enumerate(c["camadas"]):
        ac += cm["espessura"]
        b = ac if i < len(c["camadas"]) - 1 else 1e9
        p = faixa(pol, z, b)
        if len(p) >= 3:
            o.append(_poli([(X(x), Y(v)) for x, v in p], SOLOS[i % len(SOLOS)]))
            o.append(_t(X(x1) - 5, Y(max(z, md["cota"](x1))) + 15, cm["nome"], "end", "#5b4a2a", 11))
        z = b
    o.append(f'<polyline points="{" ".join(f"{X(x):.1f},{Y(v):.1f}" for x, v in lim)}" fill="none" stroke="#c0392b" stroke-width="2"/>')
    o.append(f'<line x1="{X(x0):.1f}" x2="{X(xf0 if z0 < md['zt'] - g['xx'] else 0.0):.1f}" y1="{Y(z0):.1f}" y2="{Y(z0):.1f}" stroke="#c0392b" stroke-width="2"/>')
    o.append(_poli([(X(x), Y(v)) for x, v in md["pts"]], "#b8bec6", 'stroke="#222" stroke-width="1.5"'))
    for zw, xa, xb, anc in ((c["zw"], B, x1, "end"), (c["zwf"], x0, 0.0, "start")):
        if zw < min(SEM_AGUA, fundo):
            o.append(f'<line x1="{X(xa):.1f}" x2="{X(xb):.1f}" y1="{Y(zw):.1f}" y2="{Y(zw):.1f}" stroke="#1d6fd1" stroke-width="2" stroke-dasharray="7 4"/>')
            o.append(_t(X(xb) - 4, Y(zw) - 4, "NA", "end", "#1d6fd1"))
    if c["q"] > 0:                                # sobrecarga acompanha o terreno
        up = [(X(x), Y(v)) for x, v in lim]
        o.append(_poli(up + [(x, y - 11) for x, y in up[::-1]], "#f3b9a5", 'fill-opacity=".8"'))
        o.append(_t(X(x1) - 5, up[-1][1] - 16, f"q = {br(c['q'], 1)} kPa", "end", "#a63b17"))
    if r:                                         # empuxos no plano vertical do fim do talão
        ds = r["diagramas"]
        smax = max([max(t[1], t[3]) for d_ in ds.values() for t in d_] + [1e-6])
        f = 0.35 * H / smax
        for tipo, cor in (("ativo", "#c0392b"), ("agua", "#1d6fd1")):
            for a, sa, b, sb in ds[tipo]:
                o.append(_poli([(X(B), Y(a)), (X(B + sa * f), Y(a)), (X(B + sb * f), Y(b)), (X(B), Y(b))], cor, f'fill-opacity=".22" stroke="{cor}"'))
        for tipo, rot, cor in (("ativo", "Ea", "#c0392b"), ("agua", "U", "#1d6fd1")):
            e = r["empuxos"][tipo]
            if e["F"] > 0:
                y = Y(md["zt"] - e["y"])
                tg = math.tan(math.radians(r["beta"])) if tipo == "ativo" else 0.0
                F_ = r["Ea"] if tipo == "ativo" else e["F"]
                o.append(f'<line x1="{X(B) + 78:.1f}" x2="{X(B) + 6:.1f}" y1="{y - 78 * tg:.1f}" y2="{y - 6 * tg:.1f}" stroke="{cor}" stroke-width="2.5"/>'
                         + _poli([(X(B), y), (X(B) + 9, y - 5 - 9 * tg), (X(B) + 9, y + 5 - 9 * tg)], cor))
                o.append(_t(X(B) + 82, y - 78 * tg + 4, f"{rot} = {br(F_, 1)} kN/m", "start", cor))
    if cotas:
        p0, p1, hs, f = md["pe"][0], md["pe"][1], md["hs"], c["forma"]
        tr, fr = md["tras"], md["fr"]
        m = lambda n: ("muro." + n, g[n])
        def hz(xa, xb, y, n, lado=0):
            if n in g:
                _cota(o, (X(xa), y), (X(xb), y), f"{F.CAMPOS[n][0]} = {br(g[n])}", *m(n), lado=lado)
        def vt(x, za, zb, n, lado=0):
            if n in g:
                _cota(o, (x, Y(za)), (x, Y(zb)), f"{F.CAMPOS[n][0]} = {br(g[n])}", *m(n), lado=lado)
        def rotulo(x, y, n, anc):
            if n in g:
                o.append(f'<g class="cota" data-campo="muro.{n}" data-valor="{g[n]}">' + _t(x, y, f"{br(g[n], 1)}:1", anc, "#0a7d2c", 11) + "</g>")
        yb, xt, xf = Y(H) + 16, tr[0][0], tr[0][0] - g["k"]
        hz(0.0, p0, yb, "v1")
        hz(p1, B, yb, "v2")
        _cota(o, (X(0), yb + 26), (X(B), yb + 26), f"B = {br(B)}")
        hz(xf, xt, Y(0) - 10, "k", -6)
        xe = X(x0) + 4
        vt(xe, 0.0, hs, "h", 6)
        vt(xe if f != 16 else X(0) - 8, md["zt"] - g["xx"], md["zt"], "xx", -6)
        xm = X(min(p0, xf)) - 14
        vt(xm, 0.0, g.get("h1", 0), "h1")
        if f in (5, 6):
            vt(X(xt + g["v3"]) + 12, g["h1"], g["h1"] + g["h2"], "h2", 6)
            hz(xt, xt + g["v3"], Y(g["h1"]) - 7, "v3", -5)
        elif "v3" in g:
            hz(p1 - g["v3"], p1, Y(g["h1"]) - 7, "v3", -5)
        if f == 16:
            vt(X(0) - 8, hs, hs + g["z1"], "z1")
            vt(X(B) + 10, hs, hs + g["z2"], "z2", 6)
            vt(X(B) + 10, hs + g["z2"], md["zd"], "x1", 6)
            hz(p0, xf, Y(0) - 28, "k1", -6)
            hz(p0, p1, Y(hs) - 8, "shank", -5)
        elif "x1" in g:
            vt(X(B) + 10, hs, md["zd"], "x1", 6)
            hz(B - g["x3"] - g["x2"], B - g["x3"], yb + 44, "x2")
            hz(B - g["x3"], B, yb + 62, "x3")
        zi = g.get("h1", 0) if f in (13, 14, 15) else 0.0
        zc = (zi + hs) / 2
        rotulo(X(_x_linha(fr[:-1] if len(fr) > 2 else fr, zc)) - 5, Y(zc) + 26, "s1", "end")
        rotulo(X(_x_linha([(xt, 0.0), (p1, hs)] if f in (5, 6) else tr[:-2], zc)) + 5, Y(zc) + 26, "s2", "start")
        if md["zd"] > md["zt"]:
            _cota(o, (X(x0) - 62, Y(0)), (X(x0) - 62, Y(md["zd"])), f"{br(md['zd'])}", lado=5)
        t, tt = c["terreno"], c["terreno_tipo"]          # terreno: trechos na horizontal e desníveis na vertical
        yt = Y(min(z for _, z in lim)) - 30
        ini = md["xs"]
        for n in ("d", "x1", "x2", "x3", "x4"):
            if n in t:
                if ini < x1:
                    _cota(o, (X(ini), yt), (X(min(ini + t[n], x1)), yt), f"{n} = {br(t[n])}", f"terreno.{n}", t[n], -5)
                ini += t[n]
        za = c["terreno_h"]
        P_ = md["pts_terreno"]
        for n, i in (("z1", 2 if tt != 9 else 2), ("z2", 4)):
            if n in t and i < len(P_) + 0:
                xz, zf = md["xs"] + P_[i][0], za + P_[i][1]
                zp = za + P_[i - 1][1]
                if xz < x1:
                    _cota(o, (X(xz) + 6, Y(zp)), (X(xz) + 6, Y(zf)), f"{n} = {br(t[n])}", f"terreno.{n}", t[n], 6)
        if "s" in t:
            xz = min(md["xs"] + (t.get("d", x1) / 2), (md["xs"] + x1) / 2 + 0.1 * H)
            o.append(f'<g class="cota" data-campo="terreno.s" data-valor="{t["s"]}">' + _t(X(xz), Y(md["cota"](xz)) + 16, f"1:{br(t['s'], 1)}", "middle", "#0a7d2c", 11) + "</g>")
    return "".join(o) + "</svg>"


def tensoes(c, cb):
    t, B = cb["tensoes"], c["geo"]["B"]
    if t is None:
        return ""
    s = max(t["s_ponta"], t["s_talao"], 1e-6)
    X, y0 = (lambda x: 50 + 400 * x / B), 45
    Yt = lambda v: y0 + 90 * v / s
    if t["nucleo"]:
        p = [(X(0), y0), (X(B), y0), (X(B), Yt(t["s_talao"])), (X(0), Yt(t["s_ponta"]))]
    elif t["s_ponta"] > 0:
        p = [(X(0), y0), (X(t["contato"]), y0), (X(0), Yt(t["s_ponta"]))]
    else:
        p = [(X(B), y0), (X(B - t["contato"]), y0), (X(B), Yt(t["s_talao"]))]
    return ('<svg viewBox="0 0 520 170" width="100%" style="max-width:520px" font-family="Arial" xmlns="http://www.w3.org/2000/svg">'
            f'<rect x="50" y="{y0-16}" width="400" height="16" fill="#b8bec6" stroke="#222"/>' + _poli(p, "#7fb77e", 'fill-opacity=".6" stroke="#2f6b2e"')
            + _t(50, 160, f"ponta: {br(t['s_ponta'], 1)} kPa") + _t(450, 160, f"talão: {br(t['s_talao'], 1)} kPa")
            + _t(250, 18, f"V = {br(cb['V'], 1)} kN/m, e = {br(cb['e'], 3)} m") + "</svg>")


def armaduras(c, r):
    from .calculo import modelo
    md, cob, cc = modelo(c), c["cob"], r["concreto"]
    B, H, hs = md["B"], md["zd"], md["hs"]
    k = min(420 / B, 330 / H)
    X, Y = (lambda x: 90 + k * x), (lambda z: 20 + k * z)
    L = lambda *p: f'<polyline points="{" ".join(f"{X(x):.1f},{Y(z):.1f}" for x, z in p)}" fill="none" stroke="#c0392b" stroke-width="3"/>'
    o = [f'<svg viewBox="0 0 {k*B+270:.0f} {k*H+70:.0f}" width="100%" style="max-width:{k*B+270:.0f}px" font-family="Arial" xmlns="http://www.w3.org/2000/svg">',
         _poli([(X(x), Y(z)) for x, z in md["pts"]], "#e3e6ea", 'stroke="#222"')]
    p0, p1 = md["pe"]
    con = c["forma"] in (5, 6)
    tr = [(md["tras"][0][0] - cob, cob), (p1 - cob, hs)] if con or c["forma"] < 9 else [(x - cob, z + (cob if i == 0 else 0)) for i, (x, z) in enumerate(md["tras"][:-2])]
    if c["forma"] in (9, 10):
        tr = [(p1 - cob, c["muro"]["h1"] + cob), (p1 - cob, hs)]
        o.append(L((md["tras"][0][0] - cob, cob), (md["tras"][0][0] - cob, min(2 * c["muro"]["h1"], hs))))
    zi = md["zt"] - cob
    o.append(L(*tr, (p1 - cob, zi)))
    if con and "console" in cc:
        g = c["muro"]
        o.append(L((md["tras"][0][0] - g["k"] + cob, g["h1"] + cob), (md["tras"][0][0] + g["v3"] - cob, g["h1"] + cob)))
    if "ponta" in cc:
        inf = cc["ponta"]["face_tracionada"] == "inferior"
        dz = md["base"][-1][1] - md["zt"] if c["forma"] == 16 else 0.0
        z = lambda x: (zi + dz * x / B) if inf else (hs + cob + (c["muro"].get("z1", 0) * (1 - x / p0) if p0 else 0))
        o.append(L((cob, z(cob)), (p1, z(p1 if inf else p0))))
    if "talao" in cc:
        inf = cc["talao"]["face_tracionada"] == "inferior"
        zb = md["tras"][-2][1]
        if inf:
            dz = md["base"][-1][1] - md["zt"] if c["forma"] == 16 else 0.0
            o.append(L((p0, zi + dz * p0 / B), (B - cob, zi + dz)))
        else:
            o.append(L((p0 + cob, hs + cob), (p1, hs + cob), (B - cob, zb + cob)))
    y = 18
    for s in cc.values():
        o.append(_t(X(B) + 18, 20 + y, f"{s['nome']}: {br(s['As'])} cm²/m", "start", "#c0392b", 11))
        y += 18
    return "".join(o).replace(f"0 0 {k*B+270:.0f}", f"0 0 {k*B+330:.0f}", 1) + "</svg>"


def cena(c):
    """Dados da vista 3D: contorno do muro, terreno e camadas (x para trás, z para baixo)."""
    from .calculo import modelo
    md = modelo(c)
    H, x1 = md["zd"], md["B"] + 0.8 * md["zd"]
    ter = [(md["xs"] + x, c["terreno_h"] + z) for x, z in md["pts_terreno"]]
    cor, ac = [], 0.0
    for i, cm in enumerate(c["camadas"]):
        ac += cm["espessura"]
        cor.append({"ate": ac if i < len(c["camadas"]) - 1 else 1e9, "cor": SOLOS[i % len(SOLOS)]})
    fim = md["m_terreno"]
    if ter[-1][0] < x1:
        ter.append((x1, ter[-1][1] + fim * (x1 - ter[-1][0])))
    else:
        ter = [p for p in ter if p[0] < x1] + [(x1, md["cota"](x1))]
    ce = {"muro": md["pts"], "tras": md["tras"], "frente": md["fr"], "terreno": ter, "camadas": cor, "z_frente": md["zt"] - c["hf"], "x0": -0.35 * H,
            "zt": md["zt"], "fundo": 1.15 * H, "comprimento": 1.0 * H}
    ce["solo"] = solo3d(ce)
    ce["lados"] = lados3d([([tuple(q) for q in ce["muro"]], "#b8bec6")] + ce["solo"])
    return ce


def figura_forma(n):
    """Figura do botão da forma de muro n, desenhada pelo mesmo contorno do cálculo."""
    d = dict(k=.5, h=5, h1=1.7, h2=.5, xx=.7, z1=.2, z2=.4, v1=1.1, v2=1.7, v3=.9, x1=1.4, x2=.6, x3=.4, k1=1.2, shank=.6, s1=8, s2=6)
    p = F.muro(n, d)["pts"]
    lx, ux = min(x for x, _ in p), max(x for x, _ in p)
    k = 34 / 6.6
    return ('<svg viewBox="0 0 44 44" width="44" height="44">'
            + _poli([(22 + k * (x - (lx + ux) / 2), 5 + k * z) for x, z in p], "#aab0b8", 'stroke="#222"') + "</svg>")


def figura_terreno(n):
    d = {"s": 2, "d": 2, "x1": .7, "x2": .9, "x3": .7, "x4": .9, "z1": 1, "z2": .8, "pontos": "0.7 -0.8; 1.4 -0.3; 2.2 -1.4; 3 -0.6"}
    pts, m = F.terreno(n, d)
    if pts[-1][0] < 4:
        pts = pts + [(4, pts[-1][1] + m * (4 - pts[-1][0]))]
    X, Y = (lambda x: 14 + 8 * x), (lambda z: 19 + 8 * z)
    t = [(X(x), Y(z)) for x, z in pts]
    return ('<svg viewBox="0 0 48 44" width="48" height="44">' + _poli(t + [(46, 42), (14, 42)], "#fbe27a")
            + f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in t)}" fill="none" stroke="#d33" stroke-width="1.8"/>'
            + '<path d="M10 19h4v17h10v4H4v-4h6z" fill="#aab0b8" stroke="#222"/></svg>')


def _dentro(p, x, z):
    r = False
    for (xa, za), (xb, zb) in zip(p, p[1:] + p[:1]):
        if (za > z) != (zb > z) and x < xa + (xb - xa) * (z - za) / (zb - za):
            r = not r
    return r


def lados3d(pecas):
    """Arestas de cada peça (0 = muro, demais = solo) com a normal para fora, partidas onde outra peça encosta.
    'oculta' diz se há outra peça do lado de fora: face interna, que não se vê."""
    vert = [q for p, _ in pecas for q in p]
    out = []
    for i, (p, cor) in enumerate(pecas):
        ar = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))
        p = p if ar > 0 else p[::-1]
        for a, b in zip(p, p[1:] + p[:1]):
            dx, dz = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dz * dz
            if L2 < 1e-12:
                continue
            ts = {0.0, 1.0}
            for x, z in vert:
                t = ((x - a[0]) * dx + (z - a[1]) * dz) / L2
                if 1e-6 < t < 1 - 1e-6 and abs((x - a[0]) * dz - (z - a[1]) * dx) < 1e-6 * L2 ** .5:
                    ts.add(t)
            ts, n = sorted(ts), (dz / L2 ** .5, -dx / L2 ** .5)
            for t0, t1 in zip(ts, ts[1:]):
                xm, zm = a[0] + dx * (t0 + t1) / 2 + 1e-4 * n[0], a[1] + dz * (t0 + t1) / 2 + 1e-4 * n[1]
                out.append({"a": (a[0] + dx * t0, a[1] + dz * t0), "b": (a[0] + dx * t1, a[1] + dz * t1), "n": n, "cor": cor, "muro": i == 0,
                            "oculta": any(_dentro(q, xm, zm) for j, (q, _) in enumerate(pecas) if j != i)})
    return out


def solo3d(ce):
    """Polígonos do solo atrás e na frente, por camada, encostados no muro."""
    from .calculo import faixa
    x1, fundo, zt = ce["terreno"][-1][0], ce["fundo"], ce["zt"]
    tras = [tuple(p) for p in ce["tras"]]
    ini = ce["terreno"][0]
    desce = [ini] + [p for p in tras if p[1] > ini[1] + 1e-9]
    muro = [tuple(p) for p in ce["muro"]]
    B = tras[-1][0]
    base = []                                       # contorno de baixo do muro, do fim do talão até a ponta
    i = muro.index(tras[-1]) if tras[-1] in muro else 0
    k = muro.index((0.0, zt))
    passo = -1
    j = i
    while True:
        base.append(muro[j])
        if j == k:
            break
        j = (j + passo) % len(muro)
    fr = [tuple(p) for p in ce["frente"]]
    zf = ce["z_frente"]
    alto = [p for p in fr if p[1] > zf]
    xf = _x_linha(fr[:-1] if len(fr) > 2 else fr, zf) if zf < fr[-1][1] else 0.0
    sobe = [(0.0, zt)] + ([(0.0, zf)] if zf >= fr[-1][1] else [(0.0, fr[-1][1])] + alto[::-1][1:] + [(xf, zf)])
    pol = [tuple(p) for p in ce["terreno"]] + [(x1, fundo), (ce["x0"], fundo), (ce["x0"], zf)] + sobe[::-1] + base[::-1][1:] + desce[::-1][1:]
    limpo = [p for i, p in enumerate(pol) if p != pol[i - 1]]
    out, z = [], -1e9
    for cm in ce["camadas"]:
        p = faixa(limpo, z, min(cm["ate"], fundo))
        z = cm["ate"]
        if len(p) >= 3:
            out.append((p, cm["cor"]))
        if z >= fundo:
            break
    return out


def vista3d(c, yaw=-35, pitch=22):
    """Vista axonométrica fixa para a memória (a da tela gira, em interface/vista3d.js, com a mesma cena)."""
    ce = cena(c)
    L = ce["comprimento"]
    faces = [([(x, z, w) for x, z in p], (0, 0, 1 if w else -1), cor) for w in (0.0, L) for p, cor in [(ce["muro"], "#b8bec6")] + ce["solo"]]
    for q in ce["lados"]:
        if not q["oculta"]:
            (xa, za), (xb, zb) = q["a"], q["b"]
            faces.append(([(xa, za, 0.0), (xb, zb, 0.0), (xb, zb, L), (xa, za, L)], (*q["n"], 0), q["cor"]))
    return _desenha3d(faces, yaw, pitch)


def _desenha3d(faces, yaw, pitch, W=620, A=430):
    cy, sy, cp, sp = (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), math.cos(math.radians(pitch)), math.sin(math.radians(pitch)))

    def pr(p):
        x, z, w = p
        u, v = x * cy + w * sy, -x * sy + w * cy
        return u, -z * cp - v * sp, -z * sp + v * cp
    vis = []
    for pts, n, cor in faces:
        if pr(n)[2] <= 1e-9:
            continue
        q = [pr(p) for p in pts]
        vis.append((sum(v[2] for v in q) / len(q), q, cor))
    vis.sort(key=lambda f: f[0])
    us, vs = [v[0] for f in vis for v in f[1]], [v[1] for f in vis for v in f[1]]
    k = min((W - 20) / (max(us) - min(us)), (A - 20) / (max(vs) - min(vs)))
    X, Y = (lambda u: 10 + k * (u - min(us))), (lambda v: 10 + k * (max(vs) - v))
    o = [f'<svg viewBox="0 0 {W} {A}" width="100%" style="max-width:{W}px" xmlns="http://www.w3.org/2000/svg">']
    for _, q, cor in vis:
        o.append(_poli([(X(v[0]), Y(v[1])) for v in q], cor, 'stroke="#4a4a4a" stroke-width=".6" stroke-linejoin="round"'))
    return "".join(o) + "</svg>"
