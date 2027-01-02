"""plxscripting falso: aceita os comandos usados em muro/plaxis e devolve tensões e deslocamentos inventados.
Só confere o fluxo (montar, calcular, ler, dimensionar, memória); os números não valem."""
import math

G = None


PASSOS_MIN = 0        # abaixo disso a Safety falsa termina com o LogInfo 110 (precisão do último passo)


class Obj:
    def __init__(self, nome, **k):
        self.__dict__.update(Name=nome, **k)

    def setproperties(self, *a):
        self.__dict__.update(zip(a[::2], a[1::2]))


class Fase(Obj):
    pass


class Entrada:
    def __init__(self):
        self.zera()

    def zera(self):
        self.n, self.Polygons, self.Soils, self.Interfaces, self.mats, self.ativo, self.ordem = {}, [], [], [], [], {}, []
        self.Project, self.SoilContour = Obj("Project"), Obj("SoilContour", initializerectangular=lambda *a: None)
        self.Water = Obj("Water", GlobalWaterLevel={})
        self.InitialPhase = self._fase("InitialPhase", None)
        self.InitialPhase.Identification = "Initial phase"
        self.Phases = [self.InitialPhase]

    def _nome(self, t):
        self.n[t] = self.n.get(t, 0) + 1
        return f"{t}_{self.n[t]}"

    def _fase(self, n, ant):
        f = Fase(n, Identification=n, Deform=Obj("Deform"), Reached=Obj("Reached", SumMsf=0.0), LogInfo="0", CalculationResult="0")
        self.ativo[n] = set(self.ativo[ant.Name]) if ant else set()
        return f

    def setproperties(self, *a): pass
    def soilmat(self):
        m = Obj(self._nome("SoilMat")); self.mats.append(m); return m
    def gotostructures(self): pass
    def gotoflow(self): pass
    def gotomesh(self): pass
    def gotostages(self): pass
    def polygon(self, *p):
        s = Obj(self._nome("Soil"), pts=p, Material={}, WaterConditions=Obj("W", Conditions={}, Level={})); self.Soils.append(s); q = Obj(self._nome("Polygon")); self.Polygons.append(q); return [q, s]
    def neginterface(self, a, b):
        i = Obj(self._nome("NegativeInterface"), a=a, b=b); self.Interfaces.append(i); return [Obj(self._nome("Line")), i]
    def lineload(self, a, b): return [Obj(self._nome("Line")), Obj(self._nome("LineLoad"), a=a, b=b)]
    def waterlevel(self, *p): return Obj(self._nome("UserWaterLevel"), pts=p)
    def setwaterlevel(self, *a): pass
    def setmaterial(self, *a): pass
    def mesh(self, f): return "ok"
    def phase(self, ant):
        f = self._fase(f"Phase_{len(self.Phases)}", ant); self.Phases.append(f); return f
    def activate(self, o, f): self.ativo[f.Name].add(o.Name)
    def deactivate(self, o, f): self.ativo[f.Name].discard(o.Name)
    def calculate(self):
        for f in self.Phases:
            f.CalculationResult, f.LogInfo = "1", "0"
            if getattr(f, "DeformCalcType", "") == "Safety":
                f.Reached.SumMsf = 1.7
                if f.Deform.MaxSteps < PASSOS_MIN:
                    f.CalculationResult, f.LogInfo = "4", "110"
    def save(self, c): open(c, "w").write("falso")
    def view(self, f): return 1


class RT:
    def __init__(self, n=""): self.n = n
    def __getattr__(self, k): return RT(f"{self.n}.{k}".strip("."))


class Grafico:
    def __init__(self): self.LegendSettings, self.feitos = Obj("L"), []
    def export(self, arq, *a):
        seg = self.ResultType.n == "Soil.dUtot"
        assert self.Step.i == (12 if seg else 20) and self.LegendSettings.Autoscale is False
        assert abs(self.LegendSettings.MaxValue - (.003 if seg else .002) * self.Step.i) < 1e-9
        open(arq, "wb").write(b"")


class Saida:
    def __init__(self, g):
        self.g, self.ResultTypes = g, RT()
        self.Phases = [Obj(f.Name, Identification=f"{f.Identification} [{f.Name}]",
                           Steps=[Obj(f"S{i}", Reached=Obj("R", SumMsf=1 + .7 * min(i / 12, 1)), i=i, fase=f.Name) for i in range(1, 21)]) for f in g.Phases]
        self.Interfaces = [Obj(i.Name + "_1", a=i.a, b=i.b, de=i.Name) for i in g.Interfaces]
        self.Plots = [Grafico()]
    def getresults(self, *a):
        if len(a) == 4:
            o, f, t, _ = a
            assert f.i == 20, "leitura fora do último passo"
            if o.de not in self.g.ativo[f.fase]: return "inativo"
            L = math.dist(o.a, o.b); r = []
            for i in range(9):
                x, y = (p + (q - p) * i / 8 for p, q in zip(o.a, o.b))
                nx, ny = (o.b[1] - o.a[1]) / L, -(o.b[0] - o.a[0]) / L
                v = {"X": x, "Y": y, "InterfaceTotalNormalStress": -abs(9 * -y * nx + 0) - abs(80 * ny if ny < 0 else 18 * -y * ny), "InterfaceShearStress": 0.0}
                r.append(v[t.n.split(".")[1]])
            return r
        f, t, _ = a
        P = [(x / 4, y / 4) for x in range(4, 60) for y in range(-20, 13)]
        return [{"X": x, "Y": y, "Uy": -.01 / (1 + x), "Utot": .002 * f.i, "dUtot": .003 * f.i}[t.n.split(".")[1]] for x, y in P]
    def getsingleresult(self, f, t, pt):
        return {"Soil.Utot": .002 * getattr(f, "i", 1), "Soil.Ux": -.01, "Soil.Uy": -.004}[t.n]


class Servidor:
    def new(self): G.zera()


def new_server(host, porta, password=None):
    global G
    assert password
    G = G or Entrada()
    return Servidor(), (Saida(G) if porta == 1 else G)
