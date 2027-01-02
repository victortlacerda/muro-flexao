"""Geometria e modelo do muro de flexão no PLAXIS 2D.

O muro é um polígono de concreto (linear elástico, não poroso), com interfaces no contorno que toca o solo. A obra é um
reaterro: terreno natural na cota da base, muro, solo da frente, aterro em camadas, água final, sobrecarga e Safety.
Coordenadas do modelo: x do app (0 na ponta, para trás) e y = −z (0 no topo do muro).
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

from ..calculo import _x, modelo as modelo_manual
from ..caso import SEM_AGUA, ErroCaso
from .api import ErroPlaxis, achar, ativar, definir, nome_de, opcional, tentar, valor
from .entrada import MALHAS

EPS = 1e-6


def _poligonos(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-6]


def _pts(p):
    out = [(round(x, 4), round(y, 4)) for x, y in list(p.exterior.coords)[:-1]]
    return [q for i, q in enumerate(out) if q != out[i - 1]]


def _com_vertices(ps, vert):
    out = []
    for a, b in zip(ps, ps[1:] + ps[:1]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        meio = []
        for q in vert:
            u = (q[0] - a[0]) * t[0] + (q[1] - a[1]) * t[1]
            if 1e-3 < u < L - 1e-3 and abs((q[0] - a[0]) * t[1] - (q[1] - a[1]) * t[0]) < 2e-4:
                meio.append((u, q))
        out += [a] + [q for _, q in sorted(meio)]
    return out


def cotas_aterro(zt, ztopo, passo):
    """Profundidades do topo de cada camada de aterro, da base para cima. Sobra menor que 1/4 do passo junta na última."""
    zs, z = [], zt
    while z > ztopo + EPS:
        z = max(z - passo, ztopo)
        if z - ztopo < .25 * passo:
            z = ztopo
        zs.append(z)
    return zs


def niveis(c, zt):
    """NA (frente, trás) na obra, com a escavação seca, e o final. None = sem água.
    Sem NA na frente, a água sai na ponta da base, como no cálculo manual (subpressão zero na ponta)."""
    if c["zw"] >= SEM_AGUA:
        return None, None
    f = c["zwf"] if c["zwf"] < SEM_AGUA else max(zt, c["zw"])
    return (max(f, zt), max(c["zw"], zt)), (f, c["zw"])


def _partes(a, b, vert):
    """Trechos de a até b, partidos nos vértices que ficam sobre a reta (a mesma folga de _com_vertices)."""
    ps = _com_vertices([a, b, (b[0], b[1] + 1e3)], vert)
    ps = ps[ps.index(a):ps.index(b) + 1]
    return list(zip(ps, ps[1:]))


def geometria(c, p):
    """Clusters, trechos do contorno do muro com interface, cargas e água. Tudo em (x, y), y para cima."""
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import unary_union
    md = modelo_manual(c)
    H, B, zt, zd = md["zd"], md["B"], md["zt"], md["zd"]
    ter = [(md["xs"] + x, c["terreno_h"] + z) for x, z in md["pts_terreno"]]
    x0, x1 = -p["k_frente"] * H, max(B + p["k_tras"] * H, ter[-1][0] + H)
    x0, x1, fundo = round(x0, 2), round(x1, 2), round(zd + p["k_fundo"] * H, 2)
    ter.append((x1, ter[-1][1] + md["m_terreno"] * (x1 - ter[-1][0])))
    if max(z for _, z in ter) >= fundo - .1 * H:
        raise ErroCaso("O terreno atrás desce até perto do fundo do modelo; aumente o contorno abaixo da base")
    ztopo = min(z for _, z in ter)
    muro = Polygon([(x, -z) for x, z in md["pts"]])
    if not muro.is_valid:
        raise ErroCaso("O contorno do muro se cruza; confira as medidas")
    lim, ac = [], 0.0
    for i, cm in enumerate(p["camadas"]):
        b = 1e4 if i == len(p["camadas"]) - 1 else ac + c["camadas"][i]["espessura"]
        lim.append((-1e4 if i == 0 else ac, b))
        ac = b
    cl = []

    def por(g, grupo, camada=None, **k):
        for i, (a, b) in enumerate(lim):
            pc = g.intersection(box(x0 - 1, -b, x1 + 1, -a))
            for q in _poligonos(pc):
                cl.append({"grupo": grupo, "camada": i if camada is None else camada, "pts": _pts(q), **k})
    faixa = lambda a, b: box(x0, -b, x1, -a)
    abaixo_ter = Polygon([(x, -z) for x, z in ter] + [(x1, -fundo), (x0, -fundo), (x0, -c["terreno_h"])])
    # terreno natural: até a cota da base; onde o terreno final fica mais baixo, vai até ele
    natural = faixa(zt, fundo).intersection(abaixo_ter)
    plano = max(z for _, z in ter) <= zt + EPS
    obra, final = niveis(c, zt)
    if final and abs(final[0] - final[1]) > EPS:             # coluna sob a base, com o NA variando da ponta ao talão
        col = box(0, -fundo, B, -zt)
        por(natural.difference(col), "natural")
        por(natural.intersection(col).difference(muro), "natural", sob_base=True)
    else:
        por(natural.difference(muro), "natural")
    por(muro.intersection(faixa(zt, fundo)), "muro_enterrado")  # dente ou base inclinada: solo até a fase do muro
    for q in _poligonos(muro.intersection(faixa(-1e3, zt))):
        cl.append({"grupo": "muro", "camada": None, "pts": _pts(q)})
    if c["hf"] > 0:
        fr = box(x0, -zt, B, -(zt - c["hf"])).difference(muro)
        for q in _poligonos(fr):
            if q.bounds[0] < x0 + EPS:
                cl.append({"grupo": "frente", "camada": c["ff_solo"], "pts": _pts(q)})
    tras = Polygon([(x, -z) for x, z in ter] + [(x1, -zt), (0, -zt), (0, -c["terreno_h"])]) if plano else abaixo_ter.intersection(faixa(-1e3, zt))
    pecas = [q for q in _poligonos(tras.difference(muro)) if q.bounds[2] > B - EPS and q.intersects(LineString([(B, 1e3), (B, -zt)]))]
    tras = unary_union(pecas)
    cortes, za = cotas_aterro(zt, ztopo, p["passo"]), zt
    n = 0
    for z in cortes:
        antes = len(cl)
        por(tras.intersection(faixa(z, za)), "aterro", k=n)
        n += len(cl) > antes
        za = z
    cargas = []
    if c["q"] > 0:
        for (xa, z0), (xb, z1) in zip(ter, ter[1:]):
            if xb - xa < 1e-6:
                continue
            cs = [xa] + ([B] if xa + 1e-3 < B < xb - 1e-3 else []) + [xb]
            for u, v in zip(cs, cs[1:]):
                zz = lambda x: z0 + (z1 - z0) * (x - xa) / (xb - xa)
                cargas.append({"a": (round(u, 4), round(-zz(u), 4)), "b": (round(v, 4), round(-zz(v), 4)),
                               "qy": -c["q"] * (v - u) / math.hypot(v - u, zz(v) - zz(u)), "atras": u >= B - 1e-3})
    # Todo vértice que cai na aresta de um vizinho vira vértice dos dois. Sem isso, o arredondamento das coordenadas deixa
    # lascas de solo entre o tardoz inclinado e o aterro, que o PLAXIS transforma em clusters e estragam a tensão na interface.
    vert = {q for k in cl for q in k["pts"]} | {q[e] for q in cargas for e in ("a", "b")}
    for k in cl:
        k["pts"] = _com_vertices(k["pts"], vert)
    # A carga também é partida em cada vértice da superfície: um trecho que passa por cima do vértice arredondado fica
    # fora da malha, e o PLAXIS ignora a carga sem avisar.
    cargas = [dict(q, a=u, b=v) for q in cargas for u, v in _partes(q["a"], q["b"], vert)]
    # contorno do muro, anti-horário (o solo fica à direita de quem anda), partido em toda mudança de vizinho
    ps = _com_vertices(_pts(muro), vert)
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ps, ps[1:] + ps[:1])) < 0:
        ps = ps[::-1]
    pol = [(k, Polygon(k["pts"])) for k in cl if k["grupo"] in ("natural", "frente", "aterro")]
    ar = []
    for a, b in zip(ps, ps[1:] + ps[:1]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        nrm = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)          # para fora do muro
        m = Point((a[0] + b[0]) / 2 + 1e-3 * nrm[0], (a[1] + b[1]) / 2 + 1e-3 * nrm[1])
        viz = next((k for k, q in pol if q.contains(m)), None)
        ar.append({"a": a, "b": b, "grupo": viz["grupo"] if viz else None, "k": viz.get("k") if viz else None,
                   "base": bool(viz and viz["grupo"] == "natural" and nrm[1] < -.5)})
    xv = _x(md["tras"], (c["terreno_h"] + md["hs"]) / 2) - 1e-2
    linha = lambda nv: None if nv is None else ([(x0, -nv[0]), (x1, -nv[1])] if abs(nv[0] - nv[1]) < EPS else
                                                [(x0, -nv[0]), (xv, -nv[0]), (xv, -nv[1]), (x1, -nv[1])])
    agua = {"obra": linha(obra), "final": linha(final), "obra_base": None, "final_base": None}
    for k, nv in (("obra", obra), ("final", final)):
        if nv and final and abs(final[0] - final[1]) > EPS:
            agua[k + "_base"] = [(x0, -nv[0]), (0.0, -nv[0]), (B, -nv[1]), (x1, -nv[1])]
    return {"contorno": (x0, -fundo, x1, round(max(0.0, -ztopo), 3)), "clusters": cl, "arestas": ar, "cargas": cargas, "agua": agua, "niveis_final": final,
            "camadas_aterro": n, "fase_inicial": "K0 procedure" if plano else "Gravity loading", "terreno": [(x, -z) for x, z in ter],
            "muro": [(x, -z) for x, z in md["pts"]], "H": H, "B": B, "zt": zt, "zd": zd, "hs": md["hs"], "pe": md["pe"],
            "topo": (round((md["fr"][0][0] + md["tras"][0][0]) / 2, 4), -.02)}


def fases_previstas(geo):
    """[(nome, anterior, o que muda)] na ordem do cálculo; a mesma lista serve ao modelo, à memória e ao passo a passo."""
    f = [("F01_muro", "Initial phase", "concreto do muro e interfaces da base")]
    if any(k["grupo"] == "frente" for k in geo["clusters"]):
        f.append((f"F{len(f) + 1:02d}_solo_frente", f[-1][0], "solo na frente do muro"))
    for i in range(geo["camadas_aterro"]):
        f.append((f"F{len(f) + 1:02d}_aterro_{i + 1}", f[-1][0], f"camada {i + 1} do aterro atrás do muro"))
    if geo["agua"]["final"] and geo["agua"]["final"] != geo["agua"]["obra"]:
        f.append((f"F{len(f) + 1:02d}_agua_final", f[-1][0], "nível d'água final"))
    base = f[-1][0]
    if geo["cargas"]:
        for suf, txt in (("total", "sobrecarga em todo o terreno"), ("atras", "sobrecarga só atrás do talão")):
            nome = f"F{len(f) + 1:02d}_q_{suf}"
            f.append((nome, base, txt))
            f.append((f"F{len(f) + 1:02d}_safety_{suf}", nome, "redução de φ e c (Safety)"))
    else:
        f.append((f"F{len(f) + 1:02d}_safety_total", base, "redução de φ e c (Safety)"))
    return f


class MuroPlaxis:
    LADO = "neginterface"                                    # lado direito de quem anda de a para b

    def __init__(self, s_i, g_i, c, p, geo):
        self.s_i, self.g_i, self.c, self.p, self.geo = s_i, g_i, c, p, geo
        self.log, self.nomes, self.fases = [], {}, []

    def _solo(self, nome, m, hs=False, rigida=False):
        g, log, p = self.g_i, self.log, self.p
        mat = g.soilmat()
        definir(log, mat, "Identification", nome)
        if hs:
            tentar(log, "Material model HS", lambda: mat.setproperties("SoilModel", 3), lambda: mat.setproperties("SoilModel", "Hardening soil"))
        else:
            tentar(log, "Material model MC", lambda: mat.setproperties("SoilModel", 2), lambda: mat.setproperties("SoilModel", "Mohr-Coulomb"))
        definir(log, mat, "DrainageType", "Drained")
        definir(log, mat, "gammaUnsat", m["gamma"])
        definir(log, mat, "gammaSat", m["gamma_sat"])
        if hs:
            definir(log, mat, "E50ref", m["E"], ("E50Ref",))
            definir(log, mat, "EoedRef", m["E"] * p["hs_eoed"], ("Eoedref", "EOedRef"))
            definir(log, mat, "EurRef", m["E"] * p["hs_eur"], ("Eurref", "EURRef"))
            definir(log, mat, "powerm", p["hs_m"], ("m", "Powerm"))
            definir(log, mat, "nuUR", p["hs_nu_ur"], ("nu_ur", "NuUR"))
            definir(log, mat, "pRef", p["hs_pref"], ("Pref", "pref"))
        else:
            definir(log, mat, "ERef", m["E"], ("Eref",))
            definir(log, mat, "nu", m["nu"])
        definir(log, mat, "cRef", m["c"], ("cref",))
        definir(log, mat, "phi", m["phi"])
        definir(log, mat, "psi", m["psi"])
        if m["Rinter"] < 1 and not rigida:
            definir(log, mat, "InterfaceStrengthDetermination", "Manual", ("InterfaceStrength", "Strength"))
            definir(log, mat, "Rinter", m["Rinter"])
        return mat

    def _concreto(self):
        g, log = self.g_i, self.log
        mat = g.soilmat()
        definir(log, mat, "Identification", "Concreto_muro")
        tentar(log, "Material model Linear elastic", lambda: mat.setproperties("SoilModel", 1), lambda: mat.setproperties("SoilModel", "Linear elastic"))
        tentar(log, "Non-porous", lambda: definir(log, mat, "DrainageType", "Non-porous"), lambda: definir(log, mat, "DrainageType", "NonPorous"),
               lambda: definir(log, mat, "DrainageType", 4))
        definir(log, mat, "gammaUnsat", self.c["gamma_conc"])
        definir(log, mat, "ERef", self.p["Ec"], ("Eref",))
        definir(log, mat, "nu", self.p["nu_conc"])
        return mat

    def construir(self):
        g, log, c, p, geo = self.g_i, self.log, self.c, self.p, self.geo
        self.s_i.new()
        tentar(log, "Plane strain, 15-Noded", lambda: g.setproperties("ModelType", "Plane strain", "ElementType", "15-Noded"),
               lambda: (setattr(g.Project, "ModelType", "Plane strain"), setattr(g.Project, "ElementType", "15-Noded")))
        tentar(log, "unidades", lambda: g.setproperties("UnitForce", "kN", "UnitLength", "m", "UnitTime", "day", "WaterWeight", c["gamma_w"]))
        opcional(log, "título", lambda: g.setproperties("Title", c["nome"]))
        g.SoilContour.initializerectangular(*geo["contorno"])
        mats = [self._solo(f"{i + 1}_{m['nome']}", m, p["modelo_solo"] == "HS") for i, m in enumerate(p["camadas"])]
        conc = self._concreto()
        g.gotostructures()
        solos = []
        for k in geo["clusters"]:
            s = achar(g.polygon(*k["pts"]), "Soil")
            mat = conc if k["camada"] is None else mats[k["camada"]]
            tentar(log, "atribuir material", lambda: s.setproperties("Material", mat), lambda: g.setmaterial(s, mat))
            solos.append((k, s))
        self.nomes["clusters"] = [nome_de(s) for _, s in solos]
        # interface da base: φ = atrito base-solo e c = aderência; módulos da camada de apoio
        ib = {}
        self.inter = []
        for a in geo["arestas"]:
            if a["grupo"] is None:
                self.inter.append(None)
                continue
            it = achar(getattr(g, self.LADO)(a["a"], a["b"]), "Interface")
            if a["base"]:
                i = self._camada_em(a)
                if i not in ib:
                    m = p["camadas"][i]
                    ib[i] = self._solo(f"Base_muro_{i + 1}", dict(m, phi=c["delta_base"], c=max(c["a_base"], min(p["c_min"], .1)), psi=0.0), rigida=True)
                definir(log, it, "MaterialMode", "Custom")
                tentar(log, "material da interface da base", lambda: it.setproperties("Material", ib[i]), lambda: setattr(it, "Material", ib[i]))
            self.inter.append(it)
        self.nomes["interfaces"] = [nome_de(i) if i is not None else None for i in self.inter]
        self.cargas = []
        for q in geo["cargas"]:
            l = achar(g.lineload(q["a"], q["b"]), "LineLoad")
            tentar(log, "qy", lambda: definir(log, l, "qy_start", q["qy"], ("qy_start_ref", "qy")))
            opcional(log, "qy no fim", lambda: definir(log, l, "qy_end", q["qy"], ("qy_end_ref",)))
            self.cargas.append((q, l))
        self.na = {}
        if geo["agua"]["final"]:
            g.gotoflow()
            for k, pts in geo["agua"].items():
                if pts:
                    w = g.waterlevel(*pts)
                    self.na[k] = w[0] if isinstance(w, (list, tuple)) else w
        g.gotomesh()
        if p["refino"] < 1:
            for k, s in solos:
                if k["grupo"].startswith("muro"):
                    n = nome_de(s).replace("Soil", "Polygon")
                    for q in [q for q in g.Polygons if nome_de(q) == n or nome_de(q).startswith(n + "_")]:
                        opcional(log, "Coarseness factor", lambda: q.setproperties("CoarsenessFactor", p["refino"]),
                                 lambda: g.set(q.CoarsenessFactor, p["refino"]))
        tentar(log, "Mesh", lambda: g.mesh(MALHAS[p["malha"]]))
        g.gotostages()
        self._fases(solos, conc)

    def _camada_em(self, a):
        z, ac = -min(a["a"][1], a["b"][1]) + 1e-3, 0.0
        for i, cm in enumerate(self.c["camadas"][:-1]):
            ac += cm["espessura"]
            if z < ac:
                return i
        return len(self.c["camadas"]) - 1

    def _agua(self, fase, qual, sob_base):
        """sob_base: clusters sob a sapata, já com o nome do Staged construction."""
        g, log = self.g_i, self.log
        if qual not in self.na:
            return
        w, wb = self.na[qual], self.na.get(qual + "_base")

        def poe(alvo, v):
            alvo[fase] = v
        tentar(log, "Global water level", lambda: poe(g.Water.GlobalWaterLevel, w), lambda: g.setglobalwaterlevel(w, fase))
        for s in sob_base if wb is not None else ():
            def nivel():
                poe(s.WaterConditions.Conditions, "Custom level")
                poe(s.WaterConditions.Level, wb)
            tentar(log, "Custom level sob a base", nivel, lambda: g.setwaterlevel(s, fase, wb))

    def _fases(self, solos, conc):
        g, log, p, geo = self.g_i, self.log, self.p, self.geo
        fi = g.InitialPhase
        definir(log, fi, "DeformCalcType", geo["fase_inicial"], ("CalculationType",))
        vivos = list(g.Soils)
        porn = {}
        for k, s in solos:                                    # no Staged construction o cluster pode mudar de nome
            n = nome_de(s)
            porn[n] = [v for v in vivos if nome_de(v) == n or nome_de(v).startswith(n + "_")] or [s]
        acha = lambda f: [v for k, s in solos if f(k) for v in porn[nome_de(s)]]
        for v in vivos:
            opcional(log, "desativar tudo na fase inicial", lambda: g.deactivate(v, fi))
        for v in acha(lambda k: k["grupo"] in ("natural", "muro_enterrado")):
            tentar(log, "ativar o terreno natural", lambda: g.activate(v, fi))
        base = acha(lambda k: k.get("sob_base"))
        self._agua(fi, "obra", base)
        ph = {"Initial phase": fi}
        for nome, ant, _ in fases_previstas(geo):
            f = ph[nome] = g.phase(ph[ant])
            definir(log, f, "Identification", nome)
            tipo = nome.split("_")[1]
            quais = []
            if tipo == "muro":
                for v in acha(lambda k: k["grupo"] == "muro"):
                    tentar(log, "ativar o muro", lambda: g.activate(v, f))
                for v in acha(lambda k: k["grupo"] == "muro_enterrado"):
                    tentar(log, "trocar solo por concreto", lambda: g.setmaterial(v, f, conc), lambda: v.Material.__setitem__(f, conc),
                           lambda: g.set(v.Material, f, conc))
                quais = [i for i, a in enumerate(geo["arestas"]) if a["grupo"] == "natural"]
            elif tipo == "solo":
                for v in acha(lambda k: k["grupo"] == "frente"):
                    tentar(log, "ativar o solo da frente", lambda: g.activate(v, f))
                quais = [i for i, a in enumerate(geo["arestas"]) if a["grupo"] == "frente"]
            elif tipo == "aterro":
                n = int(nome.split("_")[2]) - 1
                for v in acha(lambda k: k["grupo"] == "aterro" and k["k"] == n):
                    tentar(log, "ativar camada de aterro", lambda: g.activate(v, f))
                quais = [i for i, a in enumerate(geo["arestas"]) if a["grupo"] == "aterro" and a["k"] == n]
                if n == 0:
                    tentar(log, "Reset displacements to zero", lambda: f.Deform.setproperties("ResetDisplacementsToZero", True))
            elif tipo == "agua":
                self._agua(f, "final", base)
            elif tipo == "q":
                for q, l in self.cargas:
                    if nome.endswith("total") or q["atras"]:
                        ativar(log, g, l, f, "sobrecarga")
            elif tipo == "safety":
                definir(log, f, "DeformCalcType", "Safety", ("CalculationType",))
                tentar(log, "Reset displacements to zero", lambda: f.Deform.setproperties("ResetDisplacementsToZero", True))
                opcional(log, "Max number of steps stored", lambda: f.setproperties("MaxStepsStored", p["passos_msf"]), lambda: setattr(f, "MaxStepsStored", p["passos_msf"]))
            # por último: trocar o tipo de cálculo para Safety devolve o Max steps ao padrão do PLAXIS (100)
            opcional(log, "Max steps", lambda: f.Deform.setproperties("UseDefaultIterationParams", False))
            opcional(log, "Max steps", lambda: f.Deform.setproperties("MaxSteps", p["max_passos_msf" if tipo == "safety" else "max_passos"]))
            for i in quais:
                ativar(log, g, self.inter[i], f, "interface")
            self.fases.append((nome, f))

    def calcular(self, avisar=print):
        tentar(self.log, "calcular", lambda: self.g_i.calculate())
        # LogInfo 110: os passos da Safety acabaram e o último não atingiu a precisão. O Reference Manual 2D (Calculation warnings and errors)
        # manda aumentar o Max steps. O ΣMsf só vale depois de um cálculo que termina sem esse aviso.
        passos = {}
        for nome, f in self.fases:
            n = self.p["max_passos_msf"]
            for _ in range(3):
                if "safety" not in nome or str(valor(getattr(f, "LogInfo", None))) != "110":
                    break
                n = passos[nome] = math.ceil(n * 1.5)
                avisar(f"Recalculando {nome} com Max steps = {n}: o último passo não atingiu a precisão")
                tentar(self.log, "Max steps", lambda: f.Deform.setproperties("MaxSteps", n))
                tentar(self.log, "ShouldCalculate", lambda: f.setproperties("ShouldCalculate", True), lambda: setattr(f, "ShouldCalculate", True))
                tentar(self.log, "calcular", lambda: self.g_i.calculate())
        out = []
        for nome, f in [("Initial phase", self.g_i.InitialPhase)] + self.fases:
            r = {"fase": nome, "resultado": str(valor(getattr(f, "CalculationResult", None))), "LogInfo": None}
            r["LogInfo"] = opcional(self.log, "LogInfo", lambda: str(valor(f.LogInfo)))
            if "safety" in nome:
                if nome in passos:
                    r["passos_refeita"] = passos[nome]
                r["SumMsf"] = opcional(self.log, "SumMsf", lambda: float(valor(f.Reached.SumMsf)))
            out.append(r)
        return out


def rodar(s_i, g_i, c, p, pasta, log=print):
    """Monta, salva e calcula. Grava plaxis_modelo.json. Erro de fase vira texto claro em info['erro']."""
    pasta = Path(pasta)
    geo = geometria(c, p)
    m = MuroPlaxis(s_i, g_i, c, p, geo)
    proj = str((pasta / "muro_flexao.p2dx").resolve())
    info = {"projeto": proj, "geometria": geo, "ok": False}
    try:
        log("Montando o modelo no PLAXIS")
        m.construir()
        tentar(m.log, "salvar", lambda: g_i.save(proj), lambda: s_i.save(proj))
        t0 = time.time()
        log(f"Calculando {len(m.fases)} fases")
        info["fases"] = m.calcular(log)
        info["tempo_s"] = round(time.time() - t0, 1)
        tentar(m.log, "salvar", lambda: g_i.save(proj), lambda: s_i.save(proj))
        ruins = [f for f in info["fases"] if f["resultado"] not in ("1", "OK", "True")]
        info["ok"] = not ruins
        if ruins:
            r = ruins[0]
            info["erro"] = f"A fase {r['fase']} não terminou no PLAXIS (LogInfo {r['LogInfo']})."
            if r.get("SumMsf"):
                info["erro"] += f" O ΣMsf tinha chegado a {r['SumMsf']:.2f}".replace(".", ",") + ". Ele não entra no FS, porque o cálculo parou antes do fim" + (f", mesmo refeito com Max steps = {r['passos_refeita']}" if r.get("passos_refeita") else "") + ". Abra a fase no PLAXIS e veja a curva e o mecanismo."
            if r["LogInfo"] == "111" or "101" in str(r["LogInfo"]):
                info["erro"] += " O solo rompeu nessa fase. Confira o talude, a coesão mínima (cRef) e a sobrecarga."
    except ErroPlaxis as e:
        info["erro"] = str(e)[:1500]
    finally:
        info.update(nomes=m.nomes, log_api=m.log)
        (pasta / "plaxis_modelo.json").write_text(json.dumps(info, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return info
