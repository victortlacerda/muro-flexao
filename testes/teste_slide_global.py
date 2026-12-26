"""Botão "Verificar estabilidade global", sem abrir o Slide: grava os modelos das 16 formas de muro e 11 de terreno, lê cada arquivo de volta e
compara o Bishop simplificado feito só com o arquivo com o feito só com os dados do projeto, em círculos que passam sob o muro.
Rode: python testes/teste_slide_global.py"""
import copy, json, math, sys, tempfile
from pathlib import Path
import numpy as np
from shapely.geometry import LineString, Polygon
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf-8")
import slide_global as SG
from muro import formas as F, para_slide as PS
from muro.caso import normalizar
from muro.calculo import modelo
from slide_global import abrir, arquivo as A, modelo as M, opcoes
BASE = json.loads((R / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
TMP = Path(tempfile.mkdtemp(prefix="slide_flexao_"))


def _fs(b, sen, w, c, tg, u):
    cos, f = np.sqrt(1 - sen ** 2), 1.0
    for _ in range(300):
        n = np.sum((c * b + np.maximum(w - u * b, 0) * tg) / (cos + sen * tg / f)) / np.sum(w * sen)
        if abs(n - f) < 1e-9: break
        f = n
    return f


def do_arquivo(l, xc, yc, r, x1, x2, n):
    e = np.linspace(x1, x2, n + 1); x, b = (e[1:] + e[:-1]) / 2, (x2 - x1) / n
    yb = yc - np.sqrt(r * r - (x - xc) ** 2); zw = np.interp(x, *zip(*l["na"])) if l["na"] else np.full(n, -1e9)
    w, c, tg = np.zeros(n), np.full(n, np.nan), np.full(n, np.nan)
    for tri, s in l["celulas"]:
        P, m = np.array(tri), l["materiais"][s]; xs = P[:, 0]
        for i in np.nonzero((x > xs.min()) & (x < xs.max()))[0]:
            ys = [ya + (x[i] - xa) * (yd - ya) / (xd - xa) for (xa, ya), (xd, yd) in zip(P, np.roll(P, -1, 0)) if min(xa, xd) < x[i] < max(xa, xd)]
            if len(ys) < 2: continue
            lo, hi = min(ys), max(ys); a = max(lo, yb[i]); g = float(m["uw"]); gs = float(m.get("uwbwt", g))
            sub = max(min(hi, zw[i]) - a, 0); w[i] += (g * (max(hi - a, 0) - sub) + gs * sub) * b
            if lo <= yb[i] <= hi and m["type"] != "3": c[i], tg[i] = float(m["c"]), math.tan(math.radians(float(m["phi"])))
    for f in l["cargas"]:
        assert f["ang"] == 270
        k = (x > f["x1"]) & (x < f["x2"]); w[k] += b * f["q"] * math.hypot(f["x2"] - f["x1"], f["y2"] - f["y1"]) / (f["x2"] - f["x1"])
    assert not np.isnan(c).any(), "o círculo corta o muro ou sai do modelo"
    return _fs(b, (x - xc) / r, w, c, tg, l["gammaw"] * np.maximum(zw - yb, 0))


def do_projeto(d, frente, xc, yc, r, x1, x2, n):
    """Sem usar nada do slide_global nem do adaptador: terreno, muro, camadas e NA vêm do cálculo do app."""
    c = normalizar(d); md = modelo(c); mu = Polygon(md["pts"]).buffer(0); zt = md["zt"]; b = (x2 - x1) / n
    cam, z = [], 0.0
    for s in c["camadas"]: cam.append((z if cam else -1e4, z + s["espessura"], s)); z += s["espessura"]
    cam[-1] = (cam[-1][0], 1e4, cam[-1][2]); hf = c["hf"] if frente else 0.0
    w, co, tg, u, sen = (np.zeros(n) for _ in range(5))
    for i in range(n):
        x = x1 + (i + .5) * b; zb = -(yc - math.sqrt(r * r - (x - xc) ** 2)); sen[i] = (x - xc) / r
        v = mu.intersection(LineString([(x, -50), (x, 90)])); tm = [g.bounds[1::2] for g in getattr(v, "geoms", [v]) if not g.is_empty]
        if x >= md["xs"]: topo = c["terreno_h"] + F.cota(md["pts_terreno"], md["m_terreno"], x - md["xs"])
        else: topo = zt - hf if not tm or tm[0][0] > zt - hf else 1e4            # frente; 1e4 = só muro acima
        nas = c["zw"] if x >= md["B"] else c["zwf"] if x <= 0 else None
        if nas is None:                                                          # sob e dentro do muro: a reta do modelo
            na = PS.dados(d, {"frente": "entra" if frente else "não entra"} if d["hf"] else {}, {})["na"]; nas = 1e4 if not na else -float(np.interp(x, [p[0] for p in na], [p[1] for p in na]))
        peso = lambda g, gs, a, e: g * max(min(e, nas) - a, 0) + gs * max(e - max(a, nas), 0)
        fim_muro = 0
        for a, e in tm: w[i] += c["gamma_conc"] * (e - a) * b
        ini = min([topo] + [e for _, e in tm]) if topo > 9e3 else topo
        livre = [(ini, zb)]
        for a, e in tm: livre = [q for p, s in livre for q in ((p, min(s, a)), (max(p, e), s)) if q[1] - q[0] > 1e-9]
        for p, s in livre:
            if x < md["pe"][0] + 1e-9 or not (x >= md["xs"] or p >= zt - 1e-9):   # frente: solo escolhido até a base, perfil abaixo
                f = c["camadas"][c["ff_solo"]]; w[i] += peso(f["gamma"], f["gamma_sat"], p, min(s, zt)) * b if p < zt else 0; p = max(p, zt)
            for a, e, k in cam:
                if min(s, e) > max(p, a): w[i] += peso(k["gamma"], k["gamma_sat"], max(p, a), min(s, e)) * b
        k = next(k for a, e, k in cam if a < zb <= e) if zb > zt - 1e-9 or x > md["pe"][1] else c["camadas"][c["ff_solo"]]
        co[i], tg[i], u[i] = k["c"], math.tan(math.radians(k["phi"])), c["gamma_w"] * max(zb - nas, 0) if c["zw"] < 999 else 0
        if x >= md["xs"]: w[i] += c["q"] * b
    return _fs(b, sen, w, co, tg, u)


def rodar(nome, d, op=None, resp=None):
    op = opcoes.normalizar({"k_tras": 10, "k_frente": 5, "k_fundo": 3, **(op or {})}, PS.campos(d)); assert not PS.pendencias(d, resp or {}), (nome, PS.pendencias(d, resp or {}))
    slim, m = SG.gerar(PS, d, op, resp or {}, TMP); l = A.ler(slim); d = copy.deepcopy(d)
    if "na_frente" in (resp or {}): d["zwf"] = resp["na_frente"]
    entra = op.get("frente") == "entra"
    if not entra: d["ff_tipo"] = "nao"
    c = normalizar(d); md = modelo(c); B, zd, zt = md["B"], md["zd"], md["zt"]; ter = m["geo"]["terreno_pts"]
    # círculo sob o canto de trás e a ponta, com saída no terreno da frente
    pior = 0
    for prof, dxc in ((.3, .1), (1.0, .4)):
        xc, yc = dxc * B, 2 * zt; r = max(math.hypot(B - xc, yc + zd), math.hypot(xc, yc + zd)) + prof
        circ = LineString([(xc + r * math.cos(t), yc + r * math.sin(t)) for t in np.linspace(math.pi, 2 * math.pi, 20001)])
        cr = circ.intersection(LineString(ter)); xs = sorted(g.x for g in getattr(cr, "geoms", [cr]) if not g.is_empty)
        x1, x2 = max([x for x in xs if x < 1e-6]), min([x for x in xs if x > B - 1e-6])
        a, p = do_arquivo(l, xc, yc, r, x1, x2, 1200), do_projeto(d, entra, xc, yc, r, x1, x2, 1200); pior = max(pior, abs(a / p - 1), key=abs)
    assert not any("volta para trás" in a for a in m["avisos"]) and all(b[0] >= a[0] - 1e-9 for a, b in zip(ter, ter[1:])), (nome, ter)
    g = l["grelha"]; assert g and l["foco"][0][0] == round(B, 4) or abs(l["foco"][0][0] - B) < 1e-4
    ok = pior < .005; print(f"{'ok  ' if ok else 'ERRO'} {nome:52s} FS projeto {p:.3f}  arquivo {a:.3f}  maior diferença {100 * pior:.2f} %  {'; '.join(m['avisos'])}"); return ok


def com(**k):
    d = copy.deepcopy(BASE)
    for a, v in k.items(): d[a] = v
    return d


def main():
    ok, val = [], {"k": .3, "h": 3.6, "xx": .5, "v1": .8, "v2": 2.4, "v3": .5, "h1": 1.2, "h2": .4, "s1": 15, "s2": 15, "x1": .9, "x2": .4, "x3": 0, "z1": .1, "z2": .1, "k1": .1, "shank": .5}
    for n in F.MUROS: ok.append(rodar(f"forma {n}", com(forma=n, muro={k: val[k] for k in F.MUROS[n][1]})))
    dt = {"d": 2.0, "s": 2.5, "x1": 1.0, "x2": 2.0, "x3": .8, "x4": 2.0, "z1": .8, "z2": .6, "pontos": "1 0; 3 -1.5; 5 -1.5"}
    for n, (nome, cs) in F.TERRENOS.items(): ok.append(rodar(f"terreno {n}: {nome}", com(terreno_tipo=n, terreno={k: dt[k] for k in cs})))
    ok.append(rodar("terreno abaixo do topo, tardoz inclinado", com(terreno_h=.6)))
    ok.append(rodar("sem o solo da frente", com(), {"frente": "não entra"})); ok.append(rodar("frente não considerada no projeto", com(ff_tipo="nao")))
    ok.append(rodar("dente afastado do talão", com(forma=7, muro={**BASE["muro"], "x1": .9, "x2": .4, "x3": .5})))
    ag = com(zw=1.5); p = PS.pendencias(ag, {}); assert [q["id"] for q in p] == ["na_frente"] and p[0]["sugestao"] == 4.0
    ok.append(rodar("água atrás, NA da frente na base", ag, resp={"na_frente": 4.0})); ok.append(rodar("água atrás e na frente", com(zw=1.5, zwf=3.4)))
    ok.append(rodar("água abaixo da base", com(zw=5, zwf=5.5))); ok.append(rodar("sobrecarga alta em talude", com(q=60, terreno_tipo=2, terreno={"s": 2.5})))
    # dados que faltam: só o que o Slide usa; o resto vazio não impede
    f = com(FS_tomb="", fck=None, cob="", gamma_conc=""); f["camadas"][0].update(phi="", E="", nu=None); f["camadas"][1]["espessura"] = ""
    assert [q["id"] for q in PS.pendencias(f, {})] == ["camadas.0.phi", "gamma_conc"]
    f["camadas"][0]["phi"] = 30; f["gamma_conc"] = 25
    op = opcoes.normalizar({}, PS.campos(f)); assert M.montar(PS.dados(f, op, {}), op)["materiais"]["MURO"]["infinito"]
    chamadas, orig = [], abrir.subprocess.Popen; abrir.subprocess.Popen = lambda *a, **k: chamadas.append(a)
    try:
        exe = TMP / "Slide.exe"; exe.write_bytes(b""); q = SG.atender({"caso": BASE, "acao": "abrir", "opcoes": {"exe": str(exe)}}, PS, TMP)
        assert q["aberto"] and chamadas[0][0] == [str(exe), q["arquivo"]] and q["FS_manual"] is None
    finally: abrir.subprocess.Popen = orig
    print("pasta:", TMP); print("slide global: ok" if all(ok) else f"{ok.count(False)} com diferença"); return 0 if all(ok) else 1


if __name__ == "__main__": sys.exit(main())
