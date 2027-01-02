"""Estabilidade externa do muro de flexão, por metro, para qualquer forma de muro e de terreno.

* A terra entre o tardoz e o plano vertical que passa pelo fim do talão trabalha com o muro.
* O empuxo ativo age nesse plano. Terreno horizontal ou de inclinação única: Rankine. Terreno quebrado: maior cunha
  plana sobre o terreno real (cunha.py).
* Pesos totais (γsat abaixo do NA); a água entra à parte, com empuxos e subpressão linear.
* Base com dente ou inclinada: a base de cálculo é a reta da ponta até o fundo no fim do talão.
"""
from __future__ import annotations

import math

from . import formas as F
from .caso import SEM_AGUA, ErroCaso
from .cunha import Cunha
from .plano import resolver

EPS = 1e-9


def area(p):
    """Área e centroide (x, z) de um polígono."""
    A = X = Z = 0.0
    for (x0, z0), (x1, z1) in zip(p, p[1:] + p[:1]):
        w = x0 * z1 - x1 * z0
        A += w
        X += (x0 + x1) * w
        Z += (z0 + z1) * w
    return (abs(A) / 2, X / (3 * A), Z / (3 * A)) if abs(A) > 1e-12 else (0.0, 0.0, 0.0)


def faixa(p, za, zb):
    """Parte do polígono entre as profundidades za e zb."""
    for z0, sinal in ((za, 1), (zb, -1)):
        out = []
        for a, b in zip(p, p[1:] + p[:1]):
            da, db = sinal * (a[1] - z0), sinal * (b[1] - z0)
            if da >= 0:
                out.append(a)
            if da * db < 0:
                out.append((a[0] + (b[0] - a[0]) * da / (da - db), z0))
        p = out
        if len(p) < 3:
            return []
    return p


class Perfil:
    """Coluna de solo abaixo da superfície z0 (cota absoluta). beta: inclinação do terreno e do empuxo.
    quebrado: (pontos com x = 0 na coluna, inclinação final) se o terreno atrás não for um plano só."""

    def __init__(self, camadas, q, z0, zw, gw, beta=0.0, quebrado=None, esq=None):
        if quebrado:                                         # δ do plano não passa do menor φ
            beta = min(beta, *(math.radians(cm["phi"]) for cm in camadas))
        self.quebrado, self.esq, self._tr = quebrado, esq, {}
        self.q, self.z0, self.zw, self.gw, self.beta = q, z0, zw, gw, beta
        self.cams, z, cb = [], 0.0, math.cos(beta)
        for i, cm in enumerate(camadas):
            b = z + cm["espessura"] if i < len(camadas) - 1 else 1e9
            f = math.radians(cm["phi"])
            r = cb * cb - math.cos(f) ** 2
            if r < -1e-12:
                Ka = None                                    # talude mais íngreme que φ
            else:
                r = math.sqrt(max(r, 0.0))
                Ka = cb * (cb - r) / (cb + r)
            self.cams.append(dict(cm, z0=-1e9 if i == 0 else z, z1=b, Ka=Ka, Kp=math.tan(math.pi / 4 + f / 2) ** 2,
                                  K0=(1 - math.sin(f)) * (1 + math.sin(beta))))
            z = b

    def camada(self, z):
        return next((c for c in self.cams if z < c["z1"] - 1e-12), self.cams[-1])

    def peso(self, za, zb):
        s = 0.0
        for c in self.cams:
            a, b = max(za, c["z0"]), min(zb, c["z1"])
            if b > a:
                seco = max(0.0, min(b, self.zw) - a)
                s += c["gamma"] * seco + c["gamma_sat"] * (b - a - seco)
        return s

    def u(self, z):
        return self.gw * max(z - max(self.zw, self.z0), 0.0)

    def sv(self, z):
        return self.q + self.peso(self.z0, z) - self.u(z)

    def bruto(self, tipo, z, cam):
        v = self.sv(z)
        if tipo == "ativo":
            if cam["Ka"] is None:
                raise ErroCaso(f"O terreno (β = {math.degrees(self.beta):.1f}°) é mais íngreme que φ da camada {cam['nome']}")
            return cam["Ka"] * v - 2 * cam["c"] * math.sqrt(cam["Ka"])
        if tipo == "passivo":
            return cam["Kp"] * v + 2 * cam["c"] * math.sqrt(cam["Kp"])
        return cam["K0"] * v

    def trechos(self, tipo, z1):
        """Trechos lineares (za, σa, zb, σb) da superfície até z1, sem tração."""
        if self.quebrado and tipo != "passivo":
            return self._trechos_cunha(tipo, z1)
        a0 = self.z0
        zs = sorted({a0, z1} | {c["z1"] for c in self.cams if a0 < c["z1"] < z1} | ({self.zw} if a0 < self.zw < z1 else set()))
        out = []
        for a, b in zip(zs, zs[1:]):
            cam = self.camada((a + b) / 2)
            sa, sb = self.bruto(tipo, a, cam), self.bruto(tipo, b, cam)
            if sa * sb < 0:
                zr = a + (b - a) * sa / (sa - sb)
                out += [(a, max(sa, 0), zr, 0.0), (zr, 0.0, b, max(sb, 0))]
            else:
                out.append((a, max(sa, 0), b, max(sb, 0)))
        return out

    def _cunha(self):
        faixas = []
        for c in self.cams:
            corte = min(max(self.zw, c["z0"]), c["z1"])
            faixas += [(c["z0"], corte, c["gamma"]), (corte, c["z1"], c["gamma_sat"] - self.gw)]
        return Cunha([f for f in faixas if f[1] > f[0]], self.q, self.quebrado[0], self.quebrado[1], self.beta, self.esq)

    def subida(self, z):
        """tan δ negativo do empuxo no plano, com o terreno descendo atrás do muro (0 nos outros casos)."""
        if not self.quebrado:
            return 0.0
        cam = self.camada(z - EPS)
        return self._cunha().subida(z, math.radians(cam["phi"]), cam["c"])

    def _trechos_cunha(self, tipo, z1, n=10):
        """Terreno quebrado. Repouso: a tensão ativa da cunha sem coesão vezes K0/Ka, os dois com o β do plano.
        Com terreno de inclinação única dá K0·(1 + sen β)·σ'v, a mesma regra do terreno que não é quebrado."""
        if (tipo, z1) in self._tr:
            return self._tr[tipo, z1]
        cu = self._cunha()
        zs = sorted({self.z0, z1} | {c["z1"] for c in self.cams if self.z0 < c["z1"] < z1} | ({self.zw} if self.z0 < self.zw < z1 else set()))
        out = []
        for a, b in zip(zs, zs[1:]):
            cam = self.camada((a + b) / 2)
            f = math.radians(cam["phi"])
            coes, k = (cam["c"], 1.0) if tipo == "ativo" else (0.0, cam["K0"] / cam["Ka"])
            nos = [a + (b - a) * i / n for i in range(n + 1)]
            P = [cu.maxima(z, f, coes)[0] for z in nos]     # tensão média do trecho = ΔP/Δz: a soma é o empuxo da cunha
            for za, zb, pa, pb in zip(nos, nos[1:], P, P[1:]):
                sg = max(k * (pb - pa) / (zb - za), 0.0)
                out.append((za, sg, zb, sg))
        self._tr[tipo, z1] = out
        return out

    def trechos_agua(self, z1):
        a = max(self.zw, self.z0)
        return [(a, 0.0, z1, self.u(z1))] if a < z1 else []


def resultante(trechos, zp):
    """Força e momento em torno da profundidade zp (positivo se a força fica acima dela)."""
    f_ = m_ = 0.0
    for a, sa, b, sb in trechos:
        f = (sa + sb) / 2 * (b - a)
        if f > 0:
            f_ += f
            m_ += f * (zp - (a + (b - a) * (sa + 2 * sb) / (3 * (sa + sb))))
    return {"F": f_, "M": m_, "y": m_ / f_ if f_ > EPS else 0.0}


def _x(linha, z):
    for (x0, z0), (x1, z1) in zip(linha, linha[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return x0 + (x1 - x0) * (z - z0) / (z1 - z0)
    return linha[-1][0]


def beta_eq(cota, x, H):
    """β equivalente visto do ponto x: maior secante até os pontos entre H e 2H para trás; descida conta como 0."""
    z = cota(x)
    return max(0.0, max(math.atan2(z - cota(x + H * (1 + i / 50)), H * (1 + i / 50)) for i in range(51)))


def modelo(c):
    """Geometria do problema: contorno, terreno absoluto, terra sobre o talão, perfis atrás e na parede."""
    g, ht = c["geo"], c["terreno_h"]
    pts, m = F.terreno(c["terreno_tipo"], c["terreno"])
    xs = _x(g["tras"], ht)
    B = g["B"]
    cota = lambda x: ht + F.cota(pts, m, max(x - xs, 0.0))
    zs = cota(B)
    topo_talao = g["tras"][-2][1]
    if max([zs] + [ht + z for x, z in pts if xs + x < B]) >= min(topo_talao, g["hs"]):
        raise ErroCaso("O terreno desce abaixo da sapata antes do fim do talão")
    ter = [(xs + x, ht + z) for x, z in pts if xs + x < B - EPS] + [(B, zs)]
    abaixo = [p for p in g["tras"][:-1] if p[1] > ht + EPS]
    if g["tras"][-2][0] < B - EPS:
        abaixo.append((B, topo_talao))
    solo = ter + abaixo[::-1]

    def atras(x, z0, H):
        """(β, terreno quebrado ou None) visto da vertical x."""
        r = [(0.0, z0)] + [(xs + a - x, ht + b) for a, b in pts if xs + a > x + EPS]
        if len(r) == 1:
            return math.atan(-m), None
        if all(abs(b - z0) < EPS for _, b in r) and abs(m) < EPS:
            return 0.0, None
        return beta_eq(cota, x, H), (r, m)
    beta, qb = atras(B, zs, g["zd"] - zs)
    if qb is None and beta >= -EPS and abs(m) < EPS and any(z < zs - EPS for _, z in ter):
        qb = ([(0.0, zs)], 0.0)                              # plano atrás do talão, mas a terra sobre o talão é mais alta: ela também empurra
    beta_p, qb_p = atras(xs, ht, g["hs"] - ht)
    plano = Perfil(c["camadas"], c["q"], zs, c["zw"], c["gamma_w"], beta, qb, [(B - x, z) for x, z in ter[::-1]])
    return dict(g, xs=xs, zs=zs, cota=cota, ter=ter, solo=solo, beta=plano.beta, pts_terreno=pts, m_terreno=m, plano=plano,
                parede=Perfil(c["camadas"], c["q"], ht, c["zw"], c["gamma_w"], beta_p, qb_p))


def _sapata(N, e, B):
    """Tensões na ponta e no talão; fora do núcleo central, diagrama triangular sem tração."""
    if abs(e) <= B / 6 + EPS:
        return {"s_ponta": N / B * (1 + 6 * e / B), "s_talao": N / B * (1 - 6 * e / B), "contato": B, "nucleo": True}
    a = 3 * (B / 2 - abs(e))
    if a <= 0:
        return None
    s = 2 * N / a
    return {"s_ponta": s if e > 0 else 0.0, "s_talao": 0.0 if e > 0 else s, "contato": a, "nucleo": False}


def fundo_inclinado(phi, alfa, Nc=None):
    """Fatores de inclinação do fundo de Vesić (1975), com α (rad) entre o fundo e a horizontal:
    bq = bγ = (1 − α·tan φ)² e bc = bq − (1 − bq)/(Nc·tan φ); com φ = 0, bc = 1 − 2α/(π + 2)."""
    a, t = abs(alfa), math.tan(math.radians(phi))
    if t <= 1e-12:
        return 1.0, max(1 - 2 * a / (math.pi + 2), 0.0)
    bq = max(1 - a * t, 0.0) ** 2
    return bq, max(bq - (1 - bq) / (Nc * t), 0.0)


def capacidade(c, md, N, T, Bl, alfa=0.0):
    """Capacidade de carga última da sapata corrida (Vesić, com inclinação da carga, largura efetiva B' e fundo inclinado
    de alfa, rad; N e T são as forças normal e paralela ao fundo)."""
    solo = md["plano"].camada(md["zd"] + EPS)
    if Bl <= 0 or N <= 0:
        return {"R": 0.0, "Bl": max(Bl, 0.0), "solo": solo["nome"]}
    f, coes = math.radians(solo["phi"]), solo["c"]
    g_nat, g_sub = solo["gamma"], solo["gamma_sat"] - c["gamma_w"]
    g = g_sub + (g_nat - g_sub) * min(max(min(c["zw"], c["zwf"]) - md["zt"], 0.0), Bl) / Bl
    fr = c["camadas"][c["ff_solo"]]
    z0 = md["zt"] - c["hf"]
    sub = max(md["zt"] - max(min(c["zwf"], c["zw"]), z0), 0.0)
    q0 = fr["gamma"] * (c["hf"] - sub) + (fr["gamma_sat"] - c["gamma_w"]) * sub
    if solo["phi"] > 0:
        Nq = math.exp(math.pi * math.tan(f)) * math.tan(math.pi / 4 + f / 2) ** 2
        Nc, Ng = (Nq - 1) / math.tan(f), 2 * (Nq + 1) * math.tan(f)
        r = max(1 - T / (N + Bl * coes / math.tan(f)), 0.0)
        iq, ig = r ** 2, r ** 3                              # m = 2 (sapata corrida)
        ic = max(iq - (1 - iq) / (Nc * math.tan(f)), 0.0)
    else:
        Nq, Nc, Ng, iq, ig = 1.0, math.pi + 2, 0.0, 1.0, 1.0
        ic = max(1 - 2 * T / (Bl * coes * Nc), 0.0) if coes > 0 else 0.0
    bq, bc = fundo_inclinado(solo["phi"], alfa, Nc)
    return {"R": coes * Nc * ic * bc + q0 * Nq * iq * bq + g * Bl * Ng * ig * bq / 2, "bq": bq, "bc": bc, "Bl": Bl, "solo": solo["nome"], "phi": solo["phi"], "c": coes,
            "gamma": g, "q0": q0, "Nc": Nc, "Nq": Nq, "Ng": Ng, "ic": ic, "iq": iq, "ig": ig}


def _verificar(c, md, V, emp, com_q):
    B, dz = md["B"], md["zd"] - md["zt"]
    al, L = math.atan2(dz, B), math.hypot(B, dz)
    vert = [v for v in V if com_q or v["id"] != "q"]
    W, Mr = sum(v["F"] for v in vert), sum(v["F"] * v["x"] for v in vert)
    up, ut = c["gamma_w"] * max(md["zt"] - c["zwf"], 0.0), md["plano"].u(md["zd"])
    if c["zwf"] >= SEM_AGUA:
        up = 0.0
    um = (up + ut) / 2
    U, Uh, MU = um * B, um * dz, L * L * (up / 2 + (ut - up) / 3)
    P = W - U
    Mt = emp["ativo"]["M"] + emp["agua"]["M"] + MU
    Hs = emp["ativo"]["F"] + emp["agua"]["F"] - emp["agua_frente"]["F"] - Uh
    N, T = P * math.cos(al) + Hs * math.sin(al), Hs * math.cos(al) - P * math.sin(al)
    # resultante na base: a terra da frente não entra na excentricidade (a favor da segurança)
    s = (Mr + emp["agua_frente"]["M"] - Mt) / N if N > 0 else 0.0
    e = L / 2 - s
    contato = min(max(L - 2 * abs(e), 0.0), L)
    Rat = max(N, 0.0) * math.tan(math.radians(c["delta_base"]))
    Rad, Ep = c["a_base"] * contato, emp["frente"]["F"] * math.cos(al)
    cap = capacidade(c, md, N, max(T - Ep, 0.0), contato, al)
    R = c["R_base"] if c["R_base"] is not None else cap["R"]
    sig = N / contato if contato > 0 and N > 0 else math.inf
    Mres = Mr + emp["agua_frente"]["M"] + emp["frente"]["M"]
    # com dente, o muro também pode deslizar no plano horizontal da base, com o solo da frente até o fundo do dente
    hor = None
    if len(md["base"]) > 2:
        eh = emp["horizontal"]
        Th, Rh = eh["T"], max(P, 0.0) * math.tan(math.radians(c["delta_base"])) + c["a_base"] * min(contato, B) + eh["frente"]
        hor = {"T": Th, "R_frente": eh["frente"], "H_res": Rh, "FS": Rh / Th if Th > EPS else math.inf}
    fs = {"tombamento": Mres / Mt if Mt > EPS else math.inf, "deslizamento": (Rat + Rad + Ep) / T if T > EPS else math.inf,
          "base": R / sig if sig > 0 else 0.0}
    fs_inc = fs["deslizamento"]
    if hor:
        fs["deslizamento"] = min(fs_inc, hor["FS"])
    lim = {"tombamento": c["FS_tomb"], "deslizamento": c["FS_desl"], "base": c["FS_base"]}
    return {"horizontal": hor, "FS_plano_base": fs_inc, "com_q": com_q, "W": W, "U": U, "Uh": Uh, "MU": MU, "V": P, "Hs": Hs, "alfa": math.degrees(al), "L": L, "N": N, "T": T, "M_res": Mres, "M_tomb": Mt,
            "R_atrito": Rat, "R_adesao": Rad, "R_frente": Ep, "H_res": Rat + Rad + Ep, "e": e, "sigma": sig, "R": R, "capacidade": cap,
            "tensoes": _sapata(P, B / 2 - s * math.cos(al), B) if P > 0 else None, "FS": fs, "ok": {k: fs[k] >= lim[k] for k in fs},
            "u_talao": ut, "u_ponta": up}


def _plano_inclinado(c, md, V, emp, cb, ate_o_dente=False):
    """Segundo método, o do GEO5: a terra que trabalha com o muro vai só até o plano que sobe do talão para o lado da parede.
    Sobrecarga em todo o terreno. cb: a mesma situação no plano vertical, de onde vêm a água, a subpressão e a base.
    ate_o_dente: base inclinada da ponta ao fundo do dente, em vez do plano horizontal (só com dente)."""
    pl = resolver(c, dict(md, tras=[*md["tras"][:-1], (md["B"], md["zd"])]) if ate_o_dente else md)      # o empuxo vai até o fundo do dente
    B, zt = md["B"], md["zt"]
    fv = [(v["F"], v["x"]) for v in V if v["id"] in ("muro", "ponta", "agua")]
    peso, n0 = 0.0, len(fv)
    for pol in pl["cunhas"]:
        for cm in md["plano"].cams:
            for za, zb, g in ((cm["z0"], min(cm["z1"], c["zw"]), cm["gamma"]), (max(cm["z0"], c["zw"]), cm["z1"], cm["gamma_sat"])):
                p = faixa(pol, za, zb) if zb > za else []
                a, x, _ = area(p) if p else (0.0, 0.0, 0.0)
                if a > 1e-9:
                    fv.append((g * a, x))
                    peso += g * a
    fv += [(t["Fz"], t["x"]) for t in pl["pressoes"]] + pl["agua"]
    if c["q"] > 0 and pl["largura"] > 0:
        fv.append((c["q"] * pl["largura"], md["xs"] + pl["largura"] / 2))
    sobre_talao = fv[n0:]                                    # terra, empuxo e sobrecarga que descem sobre o talão
    W, Mr = sum(f for f, _ in fv), sum(f * x for f, x in fv)
    E = sum(t["Fx"] for t in pl["pressoes"])
    Me = sum(t["Fx"] * (zt - t["z"]) for t in pl["pressoes"])
    ag, dente = emp["agua"], len(md["base"]) > 2 and not ate_o_dente
    if dente:                                                # plano horizontal da base; água até a base
        ag = resultante(md["plano"].trechos_agua(zt), zt)
    al = 0.0 if dente else math.radians(cb["alfa"])
    P, Uh = W - cb["U"], cb["Uh"] if not dente else 0.0
    Hs = E + ag["F"] - emp["agua_frente"]["F"] - Uh
    N, T = P * math.cos(al) + Hs * math.sin(al), Hs * math.cos(al) - P * math.sin(al)
    Mt = Me + emp["agua"]["M"] + cb["MU"]
    Mres = Mr + emp["agua_frente"]["M"] + emp["frente"]["M"]
    L = B if dente else cb["L"]
    s = (Mr + emp["agua_frente"]["M"] - Mt) / N if N > 0 else 0.0
    contato = min(max(L - 2 * abs(L / 2 - s), 0.0), L)
    Hr = max(N, 0.0) * math.tan(math.radians(c["delta_base"])) + c["a_base"] * contato + (emp["horizontal"]["frente"] if dente else emp["frente"]["F"] * math.cos(al))
    return {"V": N, "u_ponta": cb["u_ponta"], "u_talao": cb["u_talao"], "sobre_talao": sobre_talao,
            "tensoes": _sapata(N, B / 2 - s * math.cos(al), B) if N > 0 else None,
            "peso": peso, "E": E, "Ev": sum(t["Fz"] for t in pl["pressoes"]), "Hs": Hs, "N": N, "T": T, "M_res": Mres, "M_tomb": Mt, "H_res": Hr,
            "FS": {"tombamento": Mres / Mt if Mt > EPS else math.inf, "deslizamento": Hr / T if T > EPS else math.inf},
            "linhas": [{k: t[k] for k in ("z0", "z1", "p0", "p1", "Fx", "Fz")} for t in pl["pressoes"]]}


def calcular(c, concreto=True, n=2000):
    """concreto=False devolve só a estabilidade; n: fatias da integração na ponta e no talão."""
    md = modelo(c)
    B, zt, zd, gw = md["B"], md["zt"], md["zd"], c["gamma_w"]
    A, xg, _ = area(md["pts"])
    V = [{"id": "muro", "nome": "Peso do muro", "F": c["gamma_conc"] * A, "x": xg}]
    for cm in md["plano"].cams:                              # terra entre o tardoz e o plano, por camada
        fx = [(cm["z0"], min(cm["z1"], c["zw"]), cm["gamma"], ""), (max(cm["z0"], c["zw"]), cm["z1"], cm["gamma_sat"], " (saturada)")]
        for za, zb, g, suf in fx:
            p = faixa(md["solo"], za, zb) if zb > za else []
            a, x, _ = area(p) if p else (0.0, 0.0, 0.0)
            if a > 1e-6:
                V.append({"id": "terra", "nome": f"Terra atrás: {cm['nome']}{suf}", "F": g * a, "x": x})
    z0 = zt - c["hf"]                                        # superfície do solo da frente

    def sobre_ponta(z):
        """Região sobre a ponta, da profundidade z até a sapata."""
        fr = md["fr"]
        if z >= fr[-1][1] or fr[-1][0] >= fr[-2][0] - EPS:
            return []
        return [(0.0, z), (_x(fr[:-1], z), z)] + [p for p in fr if p[1] > z]
    if c["hf"] > 0:
        s = c["camadas"][c["ff_solo"]]
        na = c["zwf"]
        for za, zb, g in ((z0, na, s["gamma"]), (max(na, z0), 1e9, s["gamma_sat"])):
            p = faixa(sobre_ponta(z0), za, zb) if zb > za and sobre_ponta(z0) else []
            a, x, _ = area(p) if p else (0.0, 0.0, 0.0)
            if a > 1e-6:
                V.append({"id": "ponta", "nome": "Terra sobre a ponta", "F": g * a, "x": x})
    if c["zwf"] < z0 and sobre_ponta(c["zwf"]):
        p = faixa(sobre_ponta(c["zwf"]), c["zwf"], z0)
        a, x, _ = area(p) if p else (0.0, 0.0, 0.0)
        if a > 1e-6:
            V.append({"id": "agua", "nome": "Água sobre a ponta", "F": gw * a, "x": x})
    tr = md["plano"].trechos("ativo", zd)
    ea = resultante(tr, zt)
    cb, sb = math.cos(md["beta"]), math.sin(md["beta"])
    if sb > EPS:
        V.append({"id": "eav", "nome": "Parcela vertical do empuxo ativo", "F": ea["F"] * sb, "x": B})
    sobe = ea["F"] * cb * md["plano"].subida(zd) if sb <= EPS else 0.0
    if sobe < -EPS:
        V.append({"id": "eav", "nome": "Parcela vertical do empuxo (para cima)", "F": sobe, "x": B})
    if c["q"] > 0:
        V.append({"id": "q", "nome": "Sobrecarga sobre a terra do talão", "F": c["q"] * (B - md["xs"]), "x": (B + md["xs"]) / 2})
    for v in V:
        v["M"] = v["F"] * v["x"]
    frente, frente_d = {"F": 0.0, "M": 0.0, "y": 0.0}, 0.0
    if c["hf"] > 0:
        s = dict(c["camadas"][c["ff_solo"]], espessura=1e9)
        pf = Perfil([s], 0.0, z0, c["zwf"], gw)
        if c["zwf"] < z0:                                    # lâmina d'água livre não pesa no esqueleto do solo
            pf.zw = z0
        frente = resultante(pf.trechos(c["ff_tipo"], zt), zt)
        frente_d = resultante(pf.trechos(c["ff_tipo"], zd), zt)["F"]
    hw = max(zt - c["zwf"], 0.0)
    emp = {"ativo": {"F": ea["F"] * cb, "M": ea["M"] * cb, "y": ea["y"]}, "agua": resultante(md["plano"].trechos_agua(zd), zt),
           "agua_frente": {"F": gw * hw ** 2 / 2, "M": gw * hw ** 3 / 6, "y": hw / 3}, "frente": frente}
    # plano horizontal da base (muro com dente): empuxos até a base
    emp["horizontal"] = {"frente": frente_d, "T": resultante(md["plano"].trechos("ativo", zt), zt)["F"] * cb
                         + resultante(md["plano"].trechos_agua(zt), zt)["F"] - gw * hw ** 2 / 2}
    # duas situações: sobrecarga só atrás do talão (a pior para tombar e deslizar) e em todo o terreno
    comb = [_verificar(c, md, V, emp, cq) for cq in ((False, True) if c["q"] > 0 else (True,))]
    ult = comb[-1]
    pi = ult["plano"] = _plano_inclinado(c, md, V, emp, ult)
    if len(md["base"]) > 2 and max(z for x, z in md["pts"] if x > B - 1e-9) > zt + EPS:
        # dente no fim do talão: o GEO5 usa a base inclinada até o fundo dele. Só para a comparação; o FS adotado é o menor, no plano horizontal
        ult["plano_dente"] = _plano_inclinado(c, md, V, emp, ult, ate_o_dente=True)
    ult["FS_vertical"] = dict(ult["FS"])
    for k, v in pi["FS"].items():
        ult["FS"][k] = min(ult["FS"][k], v)
        ult["ok"][k] = ult["FS"][k] >= {"tombamento": c["FS_tomb"], "deslizamento": c["FS_desl"]}[k]
    pior = {k: min(x["FS"][k] for x in comb) for k in ("tombamento", "deslizamento", "base")}
    from .concreto import dimensionar
    r = {"verticais": V, "empuxos": {k: v for k, v in emp.items() if k != "horizontal"}, "Ea": ea["F"], "beta": math.degrees(md["beta"]), "quebrado": bool(md["plano"].quebrado), "combinacoes": comb, "FS": pior,
         "ok": {k: all(x["ok"][k] for x in comb) for k in pior},
         "coef": [{k: cm[k] for k in ("nome", "phi", "c", "Ka", "K0", "Kp")} for cm in md["plano"].cams],
         "diagramas": {"ativo": tr, "agua": md["plano"].trechos_agua(zd)}}
    if not concreto:
        return r
    r["concreto"] = dimensionar(c, md, comb, ea["F"] * sb, n)
    r["ok_geral"] = all(r["ok"].values()) and all(s["ok"] for s in r["concreto"].values())
    return r
