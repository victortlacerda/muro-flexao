"""Compara o empuxo do cálculo manual com a maior cunha plana sobre o terreno real (solo único, seco, sem coesão)."""
import json, math, sys
sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from muro.caso import normalizar, ErroCaso
from muro.calculo import calcular, modelo
base = json.loads((R / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))

def cunha(c, md, delta, n=900, m=400):
    B, zd, cota, q = md["B"], md["zd"], md["cota"], c["q"]
    s = c["camadas"][0]; f, g = math.radians(s["phi"]), s["gamma"]
    H = zd - md["zs"]; melhor = 0.0
    xs = [12 * H * i / 6000 for i in range(6001)]; zt = [cota(B + x) for x in xs]; dx = xs[1]
    for i in range(1, n):
        th = f + (math.pi / 2 - f) * i / n; t = math.tan(th); A = 0.0
        for x, z in zip(xs, zt):
            h = zd - x * t - z
            if h <= 0: break
            A += h * dx
        else: continue
        W = g * (A - H * dx / 2) + q * x
        cs = math.cos(th - f - delta)
        if cs > 0: melhor = max(melhor, W * math.sin(th - f) / cs)
    return melhor

if __name__ == "__main__":
    solo = [{"nome": "A", "espessura": 30, "gamma": 18, "gamma_sat": 20, "phi": 30, "c": 0, "E": 30, "nu": .3}]
    casos = [(1, {}), (2, {"s": 3}), (2, {"s": 2})]
    for s in (1.0, 1.5, 3): 
        for d in (3, 6): casos += [(3, {"d": d, "s": s}), (4, {"d": d, "s": s})]
    for x1 in (0.5, 3, 5):
        for z1 in (1, 2): casos += [(5, {"x1": x1, "x2": 1.5, "z1": z1}), (8, {"x1": x1, "x2": 1.5, "z1": z1}), (9, {"x1": x1, "z1": z1}),
                                    (6, dict(x1=x1, x2=1.5, x3=1, x4=1.5, z1=z1, z2=1)), (7, dict(x1=x1, x2=1.5, x3=1, x4=1.5, z1=z1, z2=1)),
                                    (10, dict(x1=x1, x2=1.5, x3=1, z1=z1, z2=1))]
    casos.append((11, {"pontos": "3 0; 3 -1.5; 10 -1.5"}))
    ruins = 0
    for tt, t in casos:
        for q in (0, 10):
            d = dict(base, camadas=solo, q=q, terreno_tipo=tt, terreno=t, ff_tipo="nao")
            try: c = normalizar(d); r = calcular(c)
            except ErroCaso as e: print(tt, t, "ERRO", str(e)[:70]); break
            md = modelo(c); w = cunha(c, md, md["beta"], 120)
            ruins += not .985 < r["Ea"] / w < 1.03; print(f"{'<<<' if r['Ea'] < .98 * w else '   '} {tt} {t} q={q} beta={r['beta']:.1f} manual={r['Ea']:.1f} cunha={w:.1f} razao={r['Ea'] / w:.2f}")
    print("fora da faixa:", ruins); sys.exit(bool(ruins))
