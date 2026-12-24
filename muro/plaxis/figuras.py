"""Figuras da memória do PLAXIS, em SVG e em escala: modelo por fase, tensões na base e curva da Safety."""
from __future__ import annotations

from ..croqui import SOLOS, _poli, _t, br

COR = {"muro": "#8f98a3", "muro_enterrado": "#8f98a3"}


def _abre(W, A):
    return [f'<svg viewBox="0 0 {W:.0f} {A:.0f}" width="100%" style="max-width:{W:.0f}px" font-family="Arial" xmlns="http://www.w3.org/2000/svg">']


def _grade(o, x0, y0, W, A, xs, ys, rx, ry):
    """Eixos com valores: xs, ys = (mínimo, máximo)."""
    X = lambda v: x0 + W * (v - xs[0]) / ((xs[1] - xs[0]) or 1)
    Y = lambda v: y0 + A - A * (v - ys[0]) / ((ys[1] - ys[0]) or 1)
    for i in range(5):
        vx, vy = xs[0] + (xs[1] - xs[0]) * i / 4, ys[0] + (ys[1] - ys[0]) * i / 4
        o.append(f'<path d="M{X(vx):.1f} {y0}V{y0+A}M{x0} {Y(vy):.1f}H{x0+W}" stroke="#ddd" fill="none"/>')
        o += [_t(X(vx), y0 + A + 15, br(vx, 2 if xs[1] - xs[0] < 20 else 0), tam=11), _t(x0 - 6, Y(vy) + 4, br(vy, 2 if ys[1] - ys[0] < 20 else 0), "end", tam=11)]
    o += [f'<rect x="{x0}" y="{y0}" width="{W}" height="{A}" fill="none" stroke="#222"/>', _t(x0 + W / 2, y0 + A + 34, rx), _t(x0, y0 - 9, ry, "start")]
    return X, Y


def modelo(c, geo, ate=None, titulo=None, perto=False):
    """Clusters do modelo. ate: última camada de aterro mostrada (None = tudo). perto: só a vizinhança do muro."""
    x0, y0, x1, _ = geo["contorno"]
    y1 = max([y for k in geo["clusters"] for _, y in k["pts"]])
    if perto:
        x0, x1, y0 = max(x0, -.6 * geo["H"]), min(x1, geo["B"] + 1.2 * geo["H"]), max(y0, -1.5 * geo["H"])
    k = min(600 / (x1 - x0), 400 / (y1 - y0))
    X, Y = (lambda x: 45 + k * (x - x0)), (lambda y: 34 + k * (y1 - y))
    W, A = X(x1) + 20, Y(y0) + 40
    o = _abre(W, A)
    o.append(f'<clipPath id="r{int(perto)}{ate}"><rect x="{X(x0):.1f}" y="0" width="{k*(x1-x0):.1f}" height="{Y(y0):.1f}"/></clipPath><g clip-path="url(#r{int(perto)}{ate})">')
    for q in geo["clusters"]:
        if ate is not None and q["grupo"] == "aterro" and q["k"] > ate:
            continue
        cor = COR.get(q["grupo"]) or SOLOS[q["camada"] % len(SOLOS)]
        o.append(_poli([(X(x), Y(y)) for x, y in q["pts"]], cor, 'stroke="#6b5a35" stroke-width=".6"'))
    for a in geo["arestas"]:
        if a["grupo"] and (ate is None or a["grupo"] != "aterro" or a["k"] <= ate):
            o.append(f'<line x1="{X(a["a"][0]):.1f}" y1="{Y(a["a"][1]):.1f}" x2="{X(a["b"][0]):.1f}" y2="{Y(a["b"][1]):.1f}" stroke="{"#7b2fa0" if a["base"] else "#0a7d2c"}" stroke-width="2.2"/>')
    if ate is None:
        for q in geo["cargas"]:
            (xa, ya), (xb, yb) = q["a"], q["b"]
            o.append(_poli([(X(xa), Y(ya)), (X(xb), Y(yb)), (X(xb), Y(yb) - 9), (X(xa), Y(ya) - 9)], "#f3b9a5"))
        if geo["agua"]["final"]:
            o.append(f'<polyline points="{" ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in geo["agua"]["final"])}" fill="none" stroke="#1d6fd1" stroke-width="2" stroke-dasharray="7 4"/>')
    o.append("</g>")
    if titulo:
        o.append(_t(X(x0), 16, titulo, "start"))
    o += [_t(X(x0), Y(y0) + 16, f"x = {br(x0)} m", "start", tam=11), _t(X(x1), Y(y0) + 16, f"x = {br(x1)} m", "end", tam=11), _t(X((x0 + x1) / 2), Y(y0) + 16, f"y = {br(y0)} m", tam=11)]
    return "".join(o) + "</svg>"


def base(casos, B):
    """Tensão normal total sob a base, por situação de sobrecarga."""
    smax = max([s for e in casos.values() for _, s, _ in e["base"]["diagrama"]] + [1.0]) * 1.1
    smin = min([s for e in casos.values() for _, s, _ in e["base"]["diagrama"]] + [0.0])
    o = _abre(620, 330)
    X, Y = _grade(o, 70, 30, 520, 220, (0, B), (smin, smax), "distância da ponta (m)", "tensão normal total (kPa)")
    for i, (n, e) in enumerate(casos.items()):
        cor = ("#c0392b", "#1d6fd1")[i % 2]
        o.append(f'<polyline points="{" ".join(f"{X(x):.1f},{Y(s):.1f}" for x, s, _ in e["base"]["diagrama"])}" fill="none" stroke="{cor}" stroke-width="2"/>')
        m = max(e["base"]["diagrama"], key=lambda q: q[1])
        o.append(f'<circle cx="{X(m[0]):.1f}" cy="{Y(m[1]):.1f}" r="4" fill="{cor}"/>')
        o.append(_t(70 + 260 * i, 318, f"{n}: máx {br(m[1], 0)} kPa em x = {br(m[0])} m", "start", cor, 11))
    return "".join(o) + "</svg>"


def linhas(series, rx, ry):
    """series: {nome: [(x, y)]}. Legenda abaixo do gráfico, com o máximo em valor absoluto marcado."""
    pts = [q for s in series.values() for q in s]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    f = .06 * ((max(ys) - min(ys)) or 1)
    o = _abre(620, 300 + 18 * len(series))
    X, Y = _grade(o, 70, 30, 520, 210, (min(xs), max(xs) if max(xs) > min(xs) else min(xs) + 1), (min(ys) - f, max(ys) + f), rx, ry)
    for i, (n, s) in enumerate(series.items()):
        cor = ("#c0392b", "#1d6fd1", "#0a7d2c")[i % 3]
        m = max(s, key=lambda q: abs(q[1]))
        o.append(f'<polyline points="{" ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in s)}" fill="none" stroke="{cor}" stroke-width="2"/><circle cx="{X(m[0]):.1f}" cy="{Y(m[1]):.1f}" r="4" fill="{cor}"/>')
        o.append(_t(70, 294 + 18 * i, f"{n}: máx {br(m[1])} em {br(m[0])}", "start", cor, 11))
    return "".join(o) + "</svg>"
