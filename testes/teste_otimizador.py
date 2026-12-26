"""Confere o otimizador com o cálculo do app, uma opção de cada vez. Rode: python testes/teste_otimizador.py"""
import json, math, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R))
from muro import otimizador as O, memoria
from muro.caso import normalizar, ErroCaso
from muro.calculo import calcular, area


def principal():
    base = json.loads((R / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
    fx = lambda a, b, p="": {"min": a, "max": b, "passo": p}
    pede = lambda faixas, **k: {**base, "otimizador": {"faixas": faixas, **k}}
    def erro(d, trecho):
        try:
            O.preparar(d)
        except ErroCaso as e:
            assert trecho in str(e), e
        else:
            raise AssertionError(trecho)

    # 1. faixas: o máximo entra mesmo fora do passo; erros claros
    assert O.faixa({"v1": fx("0,4", "1", "0,25")}, "v1") == [.4, .65, .9, 1.0] and O.faixa({}, "v1") is None
    erro(pede({}), "pelo menos uma medida"); erro(pede({"v1": fx(1, .5, .1)}), "mínimo"); erro(pede({"v1": fx(.5, 1, 0)}), "passo")
    erro(pede({"v1": fx(.4, 1, .1)}, precos={"aco": 9}), "três preços"); erro(pede({"v1": fx(.4, 1, .1)}, dente="comparar"), "faixa de x1")
    erro(pede({"v1": fx(.1, 5, .001), "v2": fx(.1, 5, .01)}), "combinações")

    # 2. consumo de um caso simples, à mão (concreto, forma e aço)
    c = normalizar({**base, "muro": {**base["muro"], "s2": 0}}); r = calcular(c); q = O.consumo(c, r); m = c["muro"]
    B = m["v1"] + m["k"] + m["v2"]
    assert math.isclose(q["concreto"], m["k"] * m["h"] + B * m["xx"]) and math.isclose(q["m2_forma"], 2 * (m["h"] + m["xx"]))
    S = r["concreto"]
    assert math.isclose(q["aco"], .785 * (S["parede"]["As"] * (m["h"] + m["xx"]) + (S["ponta"]["As"] * (m["v1"] + m["k"]) + S["talao"]["As"] * (m["v2"] + m["k"]))), rel_tol=1e-9)

    # 3. a busca bate com o cálculo do app em cada combinação, e as opções são as anunciadas
    d = pede({"xx": fx(.3, .5, .1), "v1": fx(.4, 1.2, .4), "v2": fx(1.4, 2.8, .2), "x1": fx(.7, .9, .2), "x2": fx(.4, .4), "x3": fx(0, 0)}, dente="comparar")
    e = O.buscar(d, processos=1)
    zt0, todos = normalizar(base)["geo"]["zt"], []
    for forma, muro in O.preparar(d)[2]:
        v = O.variante(base, zt0, forma, muro); c = normalizar(v); r = calcular(c)
        assert math.isclose(c["geo"]["zt"] - c["hf"], zt0 - normalizar(base)["hf"], abs_tol=1e-6)     # terreno da frente na mesma cota
        if r["ok_geral"]:
            todos.append((area(c["geo"]["pts"])[0], min(O.folgas(c, r).values()), c["geo"]["B"]))
    assert e["combinacoes"] == 216 and e["passam"] == len(todos)
    p = {k: x for x in e["opcoes"] for k in x["papeis"]}
    assert set(p) == set(O.PAPEIS)
    assert math.isclose(p["economica"]["concreto"], min(t[0] for t in todos)) and math.isclose(p["conservadora"]["folga"], max(t[1] for t in todos), abs_tol=1e-9)
    assert math.isclose(p["menor_base"]["B"], min(t[2] for t in todos))
    cv = [x for x in e["opcoes"] if x["papeis"] != ["menor_base"]]
    assert all(a["concreto"] <= b["concreto"] and a["folga"] < b["folga"] for a, b in zip(cv, cv[1:]))
    assert not any(t[0] < x["concreto"] - 1e-9 and t[1] > x["folga"] + 1e-9 for t in todos for x in cv)          # ninguém ganha nos dois
    a, b = cv[0], cv[-1]
    acima = lambda x: (x["folga"] - a["folga"]) / (b["folga"] - a["folga"]) - (x["concreto"] - a["concreto"]) / (b["concreto"] - a["concreto"])
    assert acima(p["equilibrada"]) == max(map(acima, cv)) > 0

    # 4. em paralelo dá o mesmo; preços, folga mínima, largura e núcleo são respeitados
    f = O.buscar(d, processos=3); assert f["opcoes"] == e["opcoes"] and f["reprovas"] == e["reprovas"]
    x = O.buscar({**d, "otimizador": {**d["otimizador"], "folga_min": 15, "B_max": "3,5", "nucleo": True, "precos": {"concreto": 700, "aco": 9, "forma": 80}}}, processos=1)
    assert x["opcoes"] and all(o["folga"] >= .15 and o["B"] <= 3.5 + 1e-9 and math.isclose(o["custo"], 700 * o["concreto"] + 9 * o["aco"] + 80 * o["m2_forma"]) for o in x["opcoes"])
    assert x["reprovas"]["largura"] and x["reprovas"]["folga"]
    try:
        O.buscar(d, parar=lambda: True, processos=1); raise AssertionError("não parou")
    except O.Parado:
        pass

    # 5. as opções aplicadas ao projeto não mudam a chave; outra sobrecarga muda
    o = p["conservadora"]; novo = {**base, "forma": o["forma"], "muro": o["muro"], "hf": o["hf"]}
    assert O.chave(novo) == e["chave"] != O.chave({**novo, "q": 15}) and O.chave({**base, "q": "10,0"}) == e["chave"]

    # 6. a memória só muda com o estudo, e o apêndice não cita programa nenhum
    c = normalizar(novo); r = calcular(c); sem, com = memoria.html(c, r), memoria.html(c, r, estudo=e)
    ap = com[com.index("Apêndice A"):]
    assert "Apêndice" not in sem and "Conservadora (adotada)" in ap and not any(w in ap for w in ("GEO5", "PLAXIS", "Slide"))
    assert com.startswith(sem[:sem.index("</body>")])

    # 7. todas as formas passam pela busca
    casos = json.loads((R / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
    from muro import formas as F
    val = {"k": .3, "h": 3.6, "xx": .5, "v1": .8, "v2": 2.4, "s1": 0, "s2": 0, "x1": .9, "x2": .4, "x3": 0}
    for n in F.MUROS:
        mu = {k: val.get(k, base["muro"].get(k, .3)) for k in F.MUROS[n][1]}
        try:
            normalizar({**casos, "forma": n, "muro": mu})
        except ErroCaso as ex:
            print("forma", n, "sem medidas de teste:", ex); continue
        z = O.buscar({**casos, "forma": n, "muro": mu, "otimizador": {"faixas": {"v2": fx(1.6, 3.2, .4)}}}, processos=1)
        assert z["combinacoes"] == 5 and not z["invalidas"], (n, z["invalidas"])
        assert all(math.isfinite(v) and v > 0 for v in (z["atual"]["concreto"], z["atual"]["aco"], z["atual"]["m2_forma"])), n
    print("otimizador: ok")


if __name__ == "__main__":
    principal()
