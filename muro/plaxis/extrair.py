"""Lê no Output: tensões nas interfaces, deslocamentos do muro e do terreno por fase, curva ΣMsf e imagens."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

from .api import conectar, nome_de, opcional, tentar, valor


def _lista(x):
    x = valor(x)
    if isinstance(x, str):                                   # objeto inativo na fase: o Output devolve texto
        raise ValueError(f"sem resultado numérico ({x[:40]!r})")
    try:
        return [float(valor(v)) for v in x]
    except TypeError:
        return [float(x)]


def nome_fase(f):
    return str(valor(f.Identification)).split(" [")[0].strip()


def _fim(fase):
    """Último passo da fase. Pedida pela fase, a leitura pode devolver outro passo que esteja carregado no Output."""
    ps = list(fase.Steps)
    return ps[-1] if ps else fase


class Leitor:
    def __init__(self, g_o, log):
        self.g, self.log, self.RT, self._t, self.mecanismo = g_o, log, g_o.ResultTypes, {}, {}

    def tipo(self, grupo, *nomes):
        if (grupo, nomes) not in self._t:
            G = getattr(self.RT, grupo)
            self._t[grupo, nomes] = tentar(self.log, f"{grupo}.{nomes[0]}", *[lambda n=n: getattr(G, n) for n in nomes])
        return self._t[grupo, nomes]

    def ler(self, obj, fase, tipo):
        if obj is None:
            return _lista(self.g.getresults(fase, tipo, "node"))
        return _lista(tentar(self.log, "getresults", lambda: self.g.getresults(obj, fase, tipo, "node"), lambda: self.g.getresults(obj, fase, tipo)))

    def ponto(self, fase, tipo, pt):
        v = float(self.g.getsingleresult(fase, tipo, pt))
        if math.isnan(v):
            raise ValueError("ponto fora do modelo")
        return v


def contato(L, fase, geo, nomes):
    """Por aresta do contorno: [(s, σ total de compressão, τ)] com nós repetidos na média; None onde não há interface."""
    objs = list(L.g.Interfaces)
    tX, tY = L.tipo("Interface", "X"), L.tipo("Interface", "Y")
    tN = L.tipo("Interface", "InterfaceTotalNormalStress", "TotalNormalStress", "SigmaNTotal")
    tS = L.tipo("Interface", "InterfaceShearStress", "ShearStress", "Tau1", "Tau")
    out = []
    for a, n in zip(geo["arestas"], nomes):
        if n is None:
            out.append(None)
            continue
        meus = [o for o in objs if nome_de(o) == n or nome_de(o).startswith(n + "_")]
        if not meus:
            raise RuntimeError(f"interface {n} não está no Output")
        Lg = math.dist(a["a"], a["b"])
        t = ((a["b"][0] - a["a"][0]) / Lg, (a["b"][1] - a["a"][1]) / Lg)
        soma = {}
        for o in meus:
            for x, y, p, q in zip(L.ler(o, fase, tX), L.ler(o, fase, tY), L.ler(o, fase, tN), L.ler(o, fase, tS)):
                s = round((x - a["a"][0]) * t[0] + (y - a["a"][1]) * t[1], 4)
                v = soma.setdefault(s, [0, 0.0, 0.0])
                v[0], v[1], v[2] = v[0] + 1, v[1] - p, v[2] + q
        out.append([(s, v[1] / v[0], v[2] / v[0]) for s, v in sorted(soma.items())])
    return out


def deslocamentos(L, fase, geo):
    """Topo, ponta e talão (dentro do concreto) em mm. ux < 0: o muro anda para a frente."""
    tx, ty = L.tipo("Soil", "Ux"), L.tipo("Soil", "Uy")
    d = 1e-2
    zb = -geo["zt"] + d
    zt = -geo["zd"] + d if geo["zd"] > geo["zt"] and geo["muro"] and max(-y for x, y in geo["muro"] if x > geo["B"] - 1e-6) > geo["zt"] + 1e-6 else zb
    r = {}
    for k, pt in (("topo", tuple(geo["topo"])), ("ponta", (d, zb)), ("talao", (geo["B"] - d, zt))):
        r[k] = {"ux": L.ponto(fase, tx, pt) * 1e3, "uy": L.ponto(fase, ty, pt) * 1e3}
    r["giro"] = math.degrees((r["talao"]["uy"] - r["ponta"]["uy"]) / 1e3 / (geo["B"] - 2 * d))
    return r


def superficie(L, fase, geo):
    """Deslocamento vertical dos nós sobre o terreno atrás do muro (mm)."""
    X, Y, U = (L.ler(None, fase, L.tipo("Soil", n)) for n in ("X", "Y", "Uy"))
    t, out = geo["terreno"], {}
    for x, y, u in zip(X, Y, U):
        for (xa, ya), (xb, yb) in zip(t, t[1:]):
            if xb > xa and xa - 1e-6 <= x <= xb + 1e-6 and abs(y - ya - (yb - ya) * (x - xa) / (xb - xa)) < 2e-3:
                out[round(x, 3)] = u * 1e3
                break
    return sorted(out.items())


def _guardados(passos, pasta):
    """O PLAXIS lista todos os passos, mas só guarda alguns (arquivos data.NNN); nos outros a leitura falha."""
    tem = {int(q.suffix[1:]) for d in Path(pasta).glob("*.p2dxdat") for q in d.glob("data.*") if q.suffix[1:].isdigit()}
    num = lambda st: int(str(valor(st.Name)).rsplit("_", 1)[1])
    return [st for st in passos if num(st) in tem] if tem else passos


def curva_msf(L, fase, geo, pasta):
    """ΣMsf × deslocamento total do topo do muro, por passo guardado."""
    tu, c, t0, falhas = L.tipo("Soil", "Utot"), [], time.time(), 0
    passos = list(fase.Steps)
    passos = opcional(L.log, "passos guardados", lambda: _guardados(passos, pasta)) or passos
    # o fim da curva vem primeiro: é ele que mostra se o ΣMsf estabilizou
    n = max(len(passos) - 6, 0)                              # os outros vêm espalhados: se o tempo acabar, a curva fica inteira
    for i in [*range(len(passos) - 1, n - 1, -1), *range(0, n, 3), *range(1, n, 3), *range(2, n, 3)]:
        st = passos[i]
        dt = time.time() - t0                                # com o computador lento, insiste até ter pontos que mostrem a curva
        if falhas > 4 or dt > 90 and len(c) >= 14 or dt > 600:
            L.log.append(f"curva ΣMsf interrompida com {len(c)} de {len(passos)} passos")
            break
        try:
            c.append((i, L.ponto(st, tu, tuple(geo["topo"])) * 1e3, float(valor(tentar(L.log, "ΣMsf do passo", lambda: st.Reached.SumMsf, lambda: st.Info.SumMsf)))))
            falhas = 0
        except Exception:  # noqa: BLE001 - passo não guardado
            falhas += 1
    c.sort()
    k = len(c) - 1                                           # início do patamar: daí ao fim o ΣMsf fica a até 1% do valor final
    while k > 0 and abs(c[k - 1][2] / c[-1][2] - 1) <= .01:
        k -= 1
    if c:
        L.mecanismo[nome_fase(fase)] = passos[c[k][0]]
    return [q[1:] for q in c]


def _escala(L, plot, passo, rt):
    """Escala de cores do valor deste passo. A automática guarda a de outra fase e estraga a figura."""
    v = _lista(L.g.getresults(passo, rt, "node"))
    if max(v) > 0:
        q = plot.LegendSettings
        q.Autoscale, q.MinValue, q.MaxValue = False, 0.0, max(v)


def imagens(L, fases, pasta):
    """Telas do próprio Output: deslocamento total nas fases principais e mecanismo na Safety."""
    g, log = L.g, L.log
    plot = opcional(log, "gráfico do Output", lambda: g.Plots[-1], lambda: list(g.Plots)[0])
    if plot is None:
        return []
    nomes = list(fases)
    aterro = [n for n in nomes if "aterro" in n]
    alvo = [(n, ("Utot",), "deslocamento total |u|") for n in ([aterro[-1]] if aterro else []) + [n for n in nomes if "_q_" in n]]
    alvo += [(n, ("dUtot", "IncrementalUtot", "Utot"), "mecanismo de ruptura, no começo do patamar do ΣMsf (incremento de deslocamento)") for n in nomes if "safety" in n]
    out = []
    for n, tipos, leg in alvo:
        arq = Path(pasta) / f"plaxis_{n}.png"

        def um():
            tentar(log, "fase do gráfico", lambda: setattr(plot, "Phase", fases[n]), lambda: plot.setproperties("Phase", fases[n]))
            passo = L.mecanismo.get(n) or _fim(fases[n])      # na Safety, o começo do patamar: depois o muro anda metros
            opcional(log, "passo do gráfico", lambda: setattr(plot, "Step", passo))
            rt = L.tipo("Soil", *tipos)
            tentar(log, "resultado do gráfico", lambda: setattr(plot, "ResultType", rt), lambda: plot.setproperties("ResultType", rt))
            opcional(log, "escala de cores", lambda: _escala(L, plot, passo, rt))
            tentar(log, "exportar imagem", lambda: plot.export(str(arq), 1600, 1000), lambda: plot.export(str(arq)))
            return arq.exists()
        if opcional(log, f"imagem {n}", um):
            out.append({"arquivo": arq.name, "legenda": f"PLAXIS 2D Output, fase {n}: {leg}"})
    return out


def extrair(g_i, senha, info, pasta, log=print):
    geo, nomes, reg = info["geometria"], info["nomes"], []
    ok = [f for f in g_i.Phases if str(valor(getattr(f, "CalculationResult", ""))) in ("1", "OK", "True")]
    if not ok:
        raise RuntimeError("nenhuma fase calculada")
    porta = int(valor(g_i.view(ok[-1])))
    _, g_o = conectar(porta, senha)
    L = Leitor(g_o, reg)
    calculadas = {nome_fase(f) for f in ok}
    fases = {nome_fase(f): f for f in g_o.Phases if nome_fase(f) in calculadas}
    r = {"deslocamentos": {}, "contato": {}, "curvas": {}, "faltou": []}

    def bloco(rot, fn):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - uma leitura que falha não derruba as outras
            r["faltou"].append(f"{rot}: {str(e)[:250]}")
            return None
    log("Lendo os resultados no Output")
    for n, f in fases.items():
        if n.lower().startswith("initial"):
            continue
        if "safety" in n:
            r["curvas"][n] = bloco(f"curva ΣMsf {n}", lambda: curva_msf(L, f, geo, pasta))
            continue
        r["deslocamentos"][n] = bloco(f"deslocamentos {n}", lambda: deslocamentos(L, _fim(f), geo))
    finais = [n for n in fases if "_q_" in n] or [n for n in fases if "safety" not in n][-1:]
    for n in finais:
        r["contato"][n] = bloco(f"interfaces {n}", lambda: contato(L, _fim(fases[n]), geo, nomes["interfaces"]))
    r["superficie"] = {n: bloco(f"superfície {n}", lambda: superficie(L, _fim(fases[n]), geo)) for n in finais}
    r["imagens"] = bloco("imagens", lambda: imagens(L, fases, pasta)) or []
    r["log_api"] = reg
    (Path(pasta) / "plaxis_leitura.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return r
