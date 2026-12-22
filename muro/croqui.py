"""Croquis em SVG, em escala: seção do muro com solo, água e empuxos; tensões na base; posição das armaduras."""
from __future__ import annotations

from html import escape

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


def secao(c, r=None):
    H, B, hs, z0 = c["H"], c["B"], c["H"] - c["hb"], c["H"] - c["hf"]
    esq, dir_ = 0.35 * H, 0.75 * H
    k = min(560 / (B + esq + dir_), 360 / (1.3 * H))
    W, A = k * (B + esq + dir_) + 40, k * 1.25 * H + 110
    X = lambda x: 20 + k * (x + esq)
    Y = lambda z: 55 + k * z
    fundo = 1.25 * H
    o = [f'<svg viewBox="0 0 {W:.0f} {A:.0f}" width="100%" style="max-width:{W:.0f}px" font-family="Arial" xmlns="http://www.w3.org/2000/svg">']
    z = 0.0
    for i, cm in enumerate(c["camadas"]):
        b = z + cm["espessura"] if i < len(c["camadas"]) - 1 else 1e9
        a1, b1 = z, min(b, fundo)
        cor = SOLOS[i % len(SOLOS)]
        if a1 < fundo:
            o.append(_poli([(X(c["ponta"]), Y(a1)), (X(B + dir_), Y(a1)), (X(B + dir_), Y(b1)), (X(c["ponta"]), Y(b1))], cor))
            a2 = max(a1, z0)
            if b1 > a2:
                o.append(_poli([(X(-esq), Y(a2)), (X(c["ponta"]), Y(a2)), (X(c["ponta"]), Y(b1)), (X(-esq), Y(b1))], cor))
            o.append(_t(X(B + dir_) - 5, Y(a1) + 15, cm["nome"], "end", "#5b4a2a", 11))
        z = b
    xf = c["ponta"]
    o.append(_poli([(X(xf), Y(0)), (X(xf + c["k1"]), Y(0)), (X(xf + c["k2"]), Y(hs)), (X(B), Y(hs)), (X(B), Y(H)), (X(0), Y(H)),
                    (X(0), Y(hs)), (X(xf), Y(hs))], "#b8bec6", 'stroke="#222" stroke-width="1.5"'))
    for zw, x0, x1 in ((c["zw"], xf + c["k2"], B + dir_), (c["zwf"], -esq, xf)):
        if zw < min(SEM_AGUA, fundo):
            o.append(f'<line x1="{X(x0):.1f}" x2="{X(x1):.1f}" y1="{Y(zw):.1f}" y2="{Y(zw):.1f}" stroke="#1d6fd1" stroke-width="2" stroke-dasharray="7 4"/>')
            o.append(_t(X(x1) - 4 if x0 > 0 else X(x0) + 4, Y(zw) - 4, "NA", "end" if x0 > 0 else "start", "#1d6fd1"))
    if c["q"] > 0:
        o.append(f'<rect x="{X(xf + c["k1"]):.1f}" y="{Y(0) - 14:.1f}" width="{X(B + dir_) - X(xf + c["k1"]):.1f}" height="12" fill="#f3b9a5"/>')
        o.append(_t((X(xf) + X(B + dir_)) / 2, Y(0) - 19, f"q = {br(c['q'], 1)} kPa", cor="#a63b17"))
    if r:                                         # empuxos no plano virtual
        smax = max([t[3] for d in r["diagramas"].values() for t in d] + [t[1] for d in r["diagramas"].values() for t in d] + [1e-6])
        for tipo, cor in (("ativo", "#c0392b"), ("agua", "#1d6fd1")):
            for a, sa, b, sb in r["diagramas"][tipo]:
                f = 0.4 * H / smax
                o.append(_poli([(X(B), Y(a)), (X(B + sa * f), Y(a)), (X(B + sb * f), Y(b)), (X(B), Y(b))], cor, f'fill-opacity=".25" stroke="{cor}"'))
        for j, (tipo, rot, cor) in enumerate((("ativo", "Ea", "#c0392b"), ("agua", "U", "#1d6fd1"))):
            e = r["empuxos"][tipo]
            if e["F"] > 0:
                y = Y(H - e["y"])
                o.append(f'<line x1="{X(B) + 75}" x2="{X(B) + 6}" y1="{y:.1f}" y2="{y:.1f}" stroke="{cor}" stroke-width="2.5"/>'
                         + _poli([(X(B), y), (X(B) + 9, y - 5), (X(B) + 9, y + 5)], cor))
                o.append(_t(X(B) + 78, y + 4, f"{rot} = {br(e['F'], 1)} kN/m", "start", cor))
    yc = Y(fundo) + 18
    for a, b, rot in ((0, xf, "ponta"), (xf, xf + c["k2"], "k2"), (xf + c["k2"], B, "talão")):
        if b > a:
            o.append(f'<line x1="{X(a):.1f}" x2="{X(b):.1f}" y1="{yc}" y2="{yc}" stroke="#111"/>'
                     f'<line x1="{X(a):.1f}" x2="{X(a):.1f}" y1="{yc-4}" y2="{yc+4}" stroke="#111"/>'
                     f'<line x1="{X(b):.1f}" x2="{X(b):.1f}" y1="{yc-4}" y2="{yc+4}" stroke="#111"/>')
            o.append(_t(X((a + b) / 2), yc + 15, br(b - a), tam=11))
    o.append(_t(X(B / 2), yc + 30, f"B = {br(B)} m"))
    xc = X(-esq) + 12
    o.append(f'<line x1="{xc:.1f}" x2="{xc:.1f}" y1="{Y(0):.1f}" y2="{Y(H):.1f}" stroke="#111"/>' + _t(xc + 5, Y(H * .3), f"H = {br(H)} m", "start"))
    o.append(_t(X(xf + c["k1"] / 2), Y(0) - 32, f"k1 = {br(c['k1'])}", tam=11) + "</svg>")
    return "".join(o)


def tensoes(c, cb):
    t, B = cb["tensoes"], c["B"]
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
            + _t(250, 18, f"N = {br(cb['N'], 1)} kN/m, e = {br(cb['e'], 3)} m") + "</svg>")


def armaduras(c, r):
    B, H, hs, xf, cob = c["B"], c["H"], c["H"] - c["hb"], c["ponta"], c["cob"]
    k = min(420 / B, 330 / H)
    X, Y, cc = (lambda x: 90 + k * x), (lambda z: 20 + k * z), r["concreto"]
    L = lambda a, b: f'<line x1="{X(a[0]):.1f}" y1="{Y(a[1]):.1f}" x2="{X(b[0]):.1f}" y2="{Y(b[1]):.1f}" stroke="#c0392b" stroke-width="3"/>'
    o = [f'<svg viewBox="0 0 {k*B+270:.0f} {k*H+70:.0f}" width="100%" style="max-width:{k*B+270:.0f}px" font-family="Arial" xmlns="http://www.w3.org/2000/svg">',
         _poli([(X(xf), Y(0)), (X(xf + c["k1"]), Y(0)), (X(xf + c["k2"]), Y(hs)), (X(B), Y(hs)), (X(B), Y(H)), (X(0), Y(H)), (X(0), Y(hs)), (X(xf), Y(hs))],
               "#e3e6ea", 'stroke="#222"'), L((xf + c["k1"] - cob, cob), (xf + c["k2"] - cob, H - cob)),
         _t(X(xf + c["k2"]) + 8, Y(hs / 2), f"parede: {br(cc['parede']['As'])} cm²/m", "start", "#c0392b")]
    for lado, a, b in (("ponta", 0, xf), ("talao", xf + c["k2"], B)):
        if b - a > 2 * cob:
            z = H - cob if cc[lado]["face_tracionada"] == "inferior" else hs + cob
            a1, b1 = (a + cob, b + c["k2"]) if lado == "ponta" else (a - c["k2"] + cob, b - cob)
            o.append(L((a1, z), (b1, z)))
            o.append(_t(X(0) if lado == "ponta" else X(B), Y(H) + (18 if lado == "ponta" else 36), f"{'ponta' if lado == 'ponta' else 'talão'}: {br(cc[lado]['As'])} cm²/m",
                        "start" if lado == "ponta" else "end", "#c0392b"))
    return "".join(o) + "</svg>"
