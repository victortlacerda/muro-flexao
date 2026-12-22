"""Confere o cálculo com contas fechadas e com o equilíbrio. Rode: python testes/teste_calculo.py"""
import json, math, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from muro.caso import normalizar, ErroCaso
from muro.calculo import calcular
base = json.loads((R / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
def caso(**k):
    d = json.loads(json.dumps(base)); d["talao"] = 1.7; d.update(k); return normalizar(d)
def perto(a, b, t=1e-6): assert abs(a - b) <= t * max(1, abs(b)), (a, b)
um = [{"nome": "A", "espessura": 20, "gamma": 18, "gamma_sat": 20, "phi": 30, "c": 0, "E": 30, "nu": .3}]

# 1. solo único seco, sem sobrecarga: Ea = Ka·γ·H²/2 em H/3
r = calcular(caso(camadas=um, q=0)); a = r["empuxos"]["ativo"]
perto(a["F"], 18 * 16 / 2 / 3); perto(a["y"], 4 / 3)
# 2. terra: talão + cunha = área × γ, com momento conferido por integração fina
V = {v["id"]: v for v in r["verticais"]}
perto(V["talao"]["F"], 18 * 3.6 * 1.7); perto(V["cunha"]["F"], 18 * .2 * 3.6 / 2)
perto(V["cunha"]["x"], .7 + .2 + 2 / 3 * .2)
# 3. FS à mão
W = sum(v["F"] for v in V.values()); M = sum(v["F"] * v["x"] for v in V.values())
perto(r["FS"]["tombamento"], M / (48 * 4 / 3)); perto(r["FS"]["deslizamento"], W * math.tan(math.radians(21.3)) / 48)
# 4. água: empuxo e subpressão; níveis iguais dos dois lados se anulam na horizontal
r = calcular(caso(camadas=um, q=0, zw=1.0, zwf=3.2)); cb = r["combinacoes"][0]
perto(r["empuxos"]["agua"]["F"], 45); perto(cb["U"], (30 + 8) / 2 * 2.8)
r = calcular(caso(camadas=um, q=0, zw=2.0, zwf=2.0)); e = r["empuxos"]; perto(e["agua"]["F"], e["agua_frente"]["F"])
# 5. equilíbrio: tensões de contato devolvem N e M; cortes da ponta e do talão equilibram a parede
for kw in ({}, {"zw": 1.5, "zwf": 3.4}, {"talao": 0.9}, {"camadas": um}):
    c = caso(**kw); r = calcular(c)
    for cb in r["combinacoes"]:
        t, n = cb["tensoes"], 4000
        from muro.concreto import _tensao, _esforcos_aba
        xs = [(i + .5) * c["B"] / n for i in range(n)]
        perto(sum(_tensao(t, c["B"], x) for x in xs) * c["B"] / n, cb["N"], 1e-3)
        perto(sum(_tensao(t, c["B"], x) * (c["B"] / 2 - x) for x in xs) * c["B"] / n, cb["N"] * cb["e"], 5e-3)
        for lado, L in (("ponta", c["ponta"]), ("talao", c["talao"])):
            f = lambda d: _tensao(t, c["B"], L - d if lado == "ponta" else c["B"] - L + d) + cb["u_ponta"] + (cb["u_talao"] - cb["u_ponta"]) * (L - d if lado == "ponta" else c["B"] - L + d) / c["B"] - 50
            ds = [(i + .5) * L / n for i in range(n)]
            m, v = _esforcos_aba(c, cb, lado, 50)
            perto(v, sum(map(f, ds)) * L / n, 1e-3); perto(m, sum(f(d) * d for d in ds) * L / n, 1e-3)
# 6. flexão: As satisfaz o equilíbrio da seção
c = caso(); s = calcular(c)["concreto"]["parede"]
x = s["xd"] * s["d"]; perto(.85 * 25e3 / 1.4 * .8 * x, s["As_calc"] / 1e4 * 500e3 / 1.15); perto(.85 * 25e3 / 1.4 * .8 * x * (s["d"] - .4 * x), s["Md"])
# 7. parede em repouso, à mão (só a camada 1 até 3 m e a 2 até 3,6 m)
k1, k2 = .5, 1 - math.sin(math.radians(32)); q3 = 10 + 54
f = k1 * (10 * 3 + 18 * 4.5) + k2 * (q3 * .6 + 19 * .18); perto(s["Vk"], f)
# 8. campo vazio é erro, nunca valor padrão
for k in ("delta_base", "FS_base", "cob"):
    try: caso(**{k: ""}); raise SystemExit("aceitou vazio: " + k)
    except ErroCaso: pass
r = calcular(caso())
print("FS", {k: round(v, 3) for k, v in r["FS"].items()}, r["ok"], "e", [round(x["e"], 3) for x in r["combinacoes"]])
for k, s in r["concreto"].items(): print(k, {a: round(b, 3) if isinstance(b, float) else b for a, b in s.items()})
print("todos os testes passaram")
