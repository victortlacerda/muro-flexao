"""Confere o cálculo com contas fechadas e com o equilíbrio. Rode: python testes/teste_calculo.py"""
import json, math, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from muro import formas as F
from muro.caso import normalizar, ErroCaso
from muro.calculo import calcular, modelo, area
from muro.concreto import _tensao
from muro import croqui, memoria
base = json.loads((R / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
def caso(muro=None, **k):
    d = json.loads(json.dumps(base)); d["muro"]["v2"] = 1.7; d["ff_tipo"] = "nao"; d["muro"].update(muro or {}); d.update(k); return normalizar(d)
def perto(a, b, t=1e-6): assert abs(a - b) <= t * max(1, abs(b)), (a, b)
um = [{"nome": "A", "espessura": 20, "gamma": 18, "gamma_sat": 20, "phi": 30, "c": 0, "E": 30, "nu": .3}]

# 1. solo único seco: Ea = Ka·γ·H²/2 em H/3; pesos e FS à mão
r = calcular(caso(camadas=um, q=0)); a = r["empuxos"]["ativo"]
perto(a["F"], 18 * 16 / 2 / 3); perto(a["y"], 4 / 3)
Wm = 25 * (.2 * 3.6 + .2 * 3.6 / 2 + 2.8 * .4); Wt = 18 * (3.6 * 1.7 + .2 * 3.6 / 2)
Mm = 25 * (.72 * .8 + .36 * (.9 + .2 / 3) + 1.12 * 1.4) + 18 * (3.6 * 1.7 * 1.95 + .36 * (.9 + .4 / 3))
perto(sum(v["F"] for v in r["verticais"]), Wm + Wt); perto(sum(v["M"] for v in r["verticais"]), Mm)
fv = r["combinacoes"][-1]["FS_vertical"]; perto(fv["tombamento"], Mm / (48 * 4 / 3)); perto(fv["deslizamento"], (Wm + Wt) * math.tan(math.radians(21.3)) / 48)
# 2. água
r = calcular(caso(camadas=um, q=0, zw=1.0, zwf=3.2)); cb = r["combinacoes"][0]
perto(r["empuxos"]["agua"]["F"], 45); perto(cb["U"], (30 + 8) / 2 * 2.8)
r = calcular(caso(camadas=um, q=0, zw=2.0, zwf=2.0)); e = r["empuxos"]; perto(e["agua"]["F"], e["agua_frente"]["F"])
# 3. tudo submerso: pesos submersos (Arquimedes)
r = calcular(caso(camadas=um, q=0, zw=0, zwf=0)); cb = r["combinacoes"][0]
perto(cb["V"], 15 * 1.12 + 15 * 1.08 + 10 * (3.6 * 1.7 + .36), 1e-6)
# 4. talude infinito: Rankine inclinado, a altura do plano cresce com o terreno
c = caso(camadas=um, q=0, terreno_tipo=2, terreno={"s": 3}); r = calcular(c); b = math.atan(1 / 3)
H = 4 + 1.9 / 3; cb_, cf = math.cos(b), math.cos(math.radians(30)); q_ = math.sqrt(cb_ ** 2 - cf ** 2); K = cb_ * (cb_ - q_) / (cb_ + q_)
perto(r["beta"], math.degrees(b)); perto(r["Ea"], K * 18 * H * H / 2); perto(r["empuxos"]["ativo"]["F"], r["Ea"] * cb_)
# 5. frente: repouso com γ·h²/2·K0
r = calcular(caso(camadas=um, ff_tipo="repouso", ff_solo="A", hf=.8)); perto(r["empuxos"]["frente"]["F"], .5 * 18 * .32)
perto([v for v in r["verticais"] if v["id"] == "ponta"][0]["F"], 18 * .4 * .7)
# 6. todas as formas de muro × terreno: área de terra fecha com o retângulo, equilíbrio da base
g = dict(k=.25, h=4.0, h1=1.2, h2=.3, xx=.5, z1=.1, z2=.3, v1=.8, v2=2.6, v3=.5, x1=.9, x2=.4, x3=.3, k1=.9, shank=.45, s1=20, s2=15)
t = dict(s=4, d=3, x1=1.0, x2=1.5, x3=1.0, x4=1.5, z1=.6, z2=.5, pontos="1 -0,3; 2 -0,2; 4 -0,8")
n = 0
for f, (nf, cs) in F.MUROS.items():
    for tt, (nt, ct) in F.TERRENOS.items():
        d = json.loads(json.dumps(base)); d.update(forma=f, muro={k: g[k] for k in cs}, terreno_tipo=tt, terreno={k: t[k] for k in ct}, zw=3.0, zwf=4.2)
        c = normalizar(d); md = modelo(c); r = calcular(c); n += 1; assert '</html>' in memoria.html(c, r)
        N = 4000; xs = [(i + .5) * md["B"] / N for i in range(N)]
        for cb in r["combinacoes"]:
            ts = cb["tensoes"]; perto(sum(_tensao(ts, md["B"], x) for x in xs) * md["B"] / N, cb["V"], 2e-3)
        # terra + muro (sem dente, acima da sapata do talão) + frente vazia = área sob o terreno: integra coluna a coluna
        zb = md["tras"][-2][1]
        if f not in (3, 4, 5, 6, 16):
            tr = lambda x: (md["cota"](x) if x > md["xs"] else 0.0)
            tot = 0.0; M = 1000
            for i in range(M):
                x = md["xs"] + (i + .5) * (md["B"] - md["xs"]) / M
                prof = max((z for (x0, z0), (x1, z1) in zip(md["tras"][:-1], md["tras"][1:-1]) if min(x0, x1) <= x <= max(x0, x1) and x1 != x0 for z in [z0 + (z1 - z0) * (x - x0) / (x1 - x0)]), default=zb)
                tot += (prof - tr(x)) * (md["B"] - md["xs"]) / M
            perto(area(md["solo"])[0], tot, 3e-3)
# 7. flexão: As satisfaz o equilíbrio; parede em repouso à mão
s = calcular(caso())["concreto"]["parede"]; x = s["xd"] * s["d"]
perto(.85 * 25e3 / 1.4 * .8 * x, s["As_calc"] / 1e4 * 500e3 / 1.15); perto(.85 * 25e3 / 1.4 * .8 * x * (s["d"] - .4 * x), s["Md"])
k2 = 1 - math.sin(math.radians(32)); perto(s["Vk"], .5 * (30 + 81) + k2 * (64 * .6 + 19 * .18))
# 8. campo vazio ou geometria impossível é erro
for kw in ({"delta_base": ""}, {"FS_base": ""}, {"muro": {"k": ""}}, {"terreno_tipo": 2, "terreno": {"s": 1.2}}, {"zw": 3, "zwf": 2}):
    try: calcular(caso(**kw)); raise SystemExit(f"aceitou: {kw}")
    except ErroCaso: pass
r = calcular(normalizar(base))
print("FS", {k: round(v, 3) for k, v in r["FS"].items()}, "Ea", round(r["Ea"], 2)); print(n, "combinações de muro e terreno; todos os testes passaram")
# 9. cunha com camadas, água e coesão em terreno horizontal = Rankine (abaixo da zona de tração)
from muro.cunha import Cunha
from muro.calculo import Perfil
cc = normalizar(base)["camadas"]
pf = Perfil(cc, 10, 0, 3.4, 10)
cu = Cunha([(-1e9, 3, 18), (3, 3.4, 19), (3.4, 1e9, 10)], 10, [(0.0, 0.0)], 0.0, 0.0)
for z in (1.0, 2.5, 3.2, 3.9):
    cam = pf.camada(z); f = math.radians(cam["phi"])
    s = (cu.maxima(z + .01, f, cam["c"])[0] - cu.maxima(z - .01, f, cam["c"])[0]) / .02
    perto(s, pf.bruto("ativo", z, cam), 1e-3)
# 10. o mesmo talude, uma vez sem fim e outra com a crista muito longe, dá o mesmo empuxo
a = calcular(caso(camadas=um, terreno_tipo=2, terreno={"s": 3})); b = calcular(caso(camadas=um, terreno_tipo=3, terreno={"s": 3, "d": 60}))
perto(a["Ea"], b["Ea"], 1e-3); perto(a["empuxos"]["ativo"]["y"], b["empuxos"]["ativo"]["y"], .01)
print("cunha: confere com Rankine")
# terreno que desce sobre o talão: a terra mais alta empurra, e a parcela vertical para cima tira peso
_u = [{"nome": "A", "espessura": 20, "gamma": 18, "gamma_sat": 20, "phi": 32, "c": 0, "E": 30, "nu": .3}]
_f = lambda **k: calcular(normalizar({**json.loads((Path(__file__).resolve().parent.parent / "exemplos/exemplo_4m.json").read_text(encoding="utf-8")), "camadas": _u, "ff_solo": "A", **k}))
_d = _f(terreno_tipo=8, terreno=dict(x1=1, x2=1.5, z1=.75)); _p = _f(terreno_h=.75, hf=.8)
assert _d["Ea"] > _p["Ea"] * 1.05 and any(v["F"] < 0 for v in _d["verticais"]), "terreno que desce sobre o talão"
print("terreno que desce: confere")
# plano inclinado do talão: peso da terra, força normal e FS dos relatórios do GEO5 (exemplo com q = 10 e com o terreno descendo)
_b = json.loads((R / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
for k, N, ft in (({}, 246.0, 5.41), (dict(terreno_tipo=8, terreno=dict(x1=1, x2=1.5, z1=.75), ff_solo="Areia",
    camadas=[dict(um[0], nome="Areia", phi=32)]), 222.3, 6.79)):
    p = calcular(normalizar({**_b, **k}))["combinacoes"][-1]["plano"]
    perto(p["N"], N, 2e-3); perto(p["FS"]["tombamento"], ft, 1.5e-2)
print("plano inclinado: confere com o GEO5")
# ponto a mais sobre a mesma reta do terreno não muda nada
_p = [calcular(normalizar({**_b, "terreno_tipo": 11, "terreno": {"pontos": x}}))["combinacoes"][-1]["plano"] for x in
      ("1 0; 3 -0.8; 4.5 -0.8; 6 -1.5", "0.5 0; 1 0; 2 -0.4; 3 -0.8; 4 -0.8; 4.5 -0.8; 6 -1.5; 8 -1.5")]
perto(_p[0]["M_tomb"], _p[1]["M_tomb"]); perto(_p[0]["M_res"], _p[1]["M_res"])
print("pontos alinhados: não mudam o resultado")
