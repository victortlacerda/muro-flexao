"""Estabilidade externa do muro de flexão, por metro de comprimento.

Modelo: a terra sobre o talão trabalha com o muro; o empuxo ativo (Rankine, terreno horizontal) age no plano
vertical virtual que passa pelo fim do talão. Pesos totais (γsat abaixo do NA), e a água entra à parte: empuxo
atrás e na frente e subpressão linear sob a sapata.
"""
from __future__ import annotations

import math

from .caso import SEM_AGUA

EPS = 1e-9


class Perfil:
    """Perfil vertical; z a partir da superfície deste lado."""

    def __init__(self, camadas, q, zw, gw):
        self.q, self.zw, self.gw, self.cams, z = q, zw, gw, [], 0.0
        for i, cm in enumerate(camadas):
            b = z + cm["espessura"] if i < len(camadas) - 1 else 1e9
            s = math.sin(math.radians(cm["phi"]))
            self.cams.append(dict(cm, z0=z, z1=b, Ka=(1 - s) / (1 + s), Kp=(1 + s) / (1 - s), K0=1 - s))
            z = b

    def camada(self, z):
        return next((c for c in self.cams if z < c["z1"] - 1e-12), self.cams[-1])

    def peso(self, za, zb):
        """Peso total por m² de coluna de solo entre za e zb."""
        s = 0.0
        for c in self.cams:
            a, b = max(za, c["z0"]), min(zb, c["z1"])
            if b > a:
                seco = max(0.0, min(b, self.zw) - a)
                s += c["gamma"] * seco + c["gamma_sat"] * (b - a - seco)
        return s

    def u(self, z):
        return self.gw * max(z - self.zw, 0.0)

    def sv(self, z):
        return self.q + self.peso(0, z) - self.u(z)

    def bruto(self, tipo, z, cam):
        v = self.sv(z)
        if tipo == "ativo":
            return cam["Ka"] * v - 2 * cam["c"] * math.sqrt(cam["Ka"])
        if tipo == "passivo":
            return cam["Kp"] * v + 2 * cam["c"] * math.sqrt(cam["Kp"])
        return cam["K0"] * v

    def trechos(self, tipo, z1):
        """Trechos lineares (za, σa, zb, σb), sem tração."""
        zs = sorted({0.0, z1} | {c["z1"] for c in self.cams if c["z1"] < z1} | ({self.zw} if 0 < self.zw < z1 else set()))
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

    def trechos_agua(self, z1):
        return [(self.zw, 0.0, z1, self.u(z1))] if self.zw < z1 else []


def resultante(trechos, z1):
    """Força e momento em torno da profundidade z1."""
    F = M = 0.0
    for a, sa, b, sb in trechos:
        f = (sa + sb) / 2 * (b - a)
        if f > 0:
            F += f
            M += f * (z1 - (a + (b - a) * (sa + 2 * sb) / (3 * (sa + sb))))
    return {"F": F, "M": M, "y": M / F if F > EPS else 0.0}


def perfis(c):
    tras = Perfil(c["camadas"], c["q"], c["zw"], c["gamma_w"])
    z0 = c["H"] - c["hf"]                       # superfície do solo da frente
    cams, z = [], 0.0
    for i, cm in enumerate(c["camadas"]):
        b = z + cm["espessura"] if i < len(c["camadas"]) - 1 else 1e9
        if b > z0 + EPS:
            cams.append(dict(cm, espessura=b - max(z, z0)))
        z = b
    zwf = SEM_AGUA if c["zwf"] >= SEM_AGUA else c["zwf"] - z0      # negativo: lâmina d'água acima do solo
    return tras, Perfil(cams, 0.0, max(zwf, 0.0), c["gamma_w"]), z0


def _sapata(N, e, B):
    """Tensões (total) na ponta e no talão; fora do núcleo central, diagrama triangular sem tração."""
    if abs(e) <= B / 6 + EPS:
        return {"s_ponta": N / B * (1 + 6 * e / B), "s_talao": N / B * (1 - 6 * e / B), "contato": B, "nucleo": True}
    a = 3 * (B / 2 - abs(e))
    s = 2 * N / a if a > 0 else math.inf
    return {"s_ponta": s if e > 0 else 0.0, "s_talao": 0.0 if e > 0 else s, "contato": max(a, 0.0), "nucleo": False}


def capacidade(c, tras, N, T, e):
    """Capacidade de carga última da sapata corrida (Vesić, com inclinação e B' = B − 2e)."""
    solo = tras.camada(c["H"] + EPS)
    Bl = c["B"] - 2 * abs(e)
    if Bl <= 0 or N <= 0:
        return {"R": 0.0, "Bl": max(Bl, 0.0), "solo": solo["nome"]}
    f, coes = math.radians(solo["phi"]), solo["c"]
    na = min(c["zwf"], c["zw"])                  # NA mais alto dos dois lados, a favor da segurança
    g_nat, g_sub = solo["gamma"], solo["gamma_sat"] - c["gamma_w"]
    d = min(max(na - c["H"], 0.0), Bl)
    g = g_sub + (g_nat - g_sub) * d / Bl
    _, fr, _ = perfis(c)
    q0 = fr.sv(c["hf"])                          # tensão efetiva na cota da base, do lado da frente
    if solo["phi"] > 0:
        Nq = math.exp(math.pi * math.tan(f)) * math.tan(math.pi / 4 + f / 2) ** 2
        Nc, Ng = (Nq - 1) / math.tan(f), 2 * (Nq + 1) * math.tan(f)
        r = max(1 - T / (N + Bl * coes / math.tan(f)), 0.0)
        iq, ig = r ** 2, r ** 3                  # m = 2 (sapata corrida)
        ic = max(iq - (1 - iq) / (Nc * math.tan(f)), 0.0)
    else:
        Nq, Nc, Ng, iq, ig = 1.0, math.pi + 2, 0.0, 1.0, 1.0
        ic = max(1 - 2 * T / (Bl * coes * Nc), 0.0) if coes > 0 else 0.0
    R = coes * Nc * ic + q0 * Nq * iq + g * Bl * Ng * ig / 2
    return {"R": R, "Bl": Bl, "solo": solo["nome"], "phi": solo["phi"], "c": coes, "gamma": g, "q0": q0, "Nc": Nc, "Nq": Nq,
            "Ng": Ng, "ic": ic, "iq": iq, "ig": ig}


def _verificar(c, V, emp, tras, com_q):
    H, B = c["H"], c["B"]
    vert = [v for v in V if com_q or v["id"] != "q"]
    W = sum(v["F"] for v in vert)
    Mr = sum(v["F"] * v["x"] for v in vert)
    # subpressão linear entre as pressões da frente e de trás
    ut, up = tras.u(H), c["gamma_w"] * max(H - c["zwf"], 0.0)
    U = (ut + up) / 2 * B
    MU = up * B * B / 2 + (ut - up) * B * B / 3
    N = W - U
    Ma = emp["ativo"]["M"] + emp["agua"]["M"] + MU
    Mres = Mr + emp["agua_frente"]["M"] + emp["passivo"]["M"]
    Hat = emp["ativo"]["F"] + emp["agua"]["F"] - emp["agua_frente"]["F"]
    Rat = max(N, 0) * math.tan(math.radians(c["delta_base"]))
    # e pela resultante de todas as forças, sem contar o passivo (a favor da segurança)
    e = B / 2 - (Mr + emp["agua_frente"]["M"] - Ma) / N if N > 0 else math.inf
    contato = min(max(B - 2 * abs(e), 0.0), B)
    Rad = c["a_base"] * contato
    Hres = Rat + Rad + emp["passivo"]["F"]
    T = max(Hat - emp["passivo"]["F"], 0.0)
    cap = capacidade(c, tras, N, T, e) if math.isfinite(e) else {"R": 0.0, "Bl": 0.0}
    R = c["R_base"] if c["R_base"] is not None else cap["R"]
    s = N / contato if contato > 0 else math.inf
    fs = {"tombamento": Mres / Ma if Ma > EPS else math.inf, "deslizamento": Hres / Hat if Hat > EPS else math.inf,
          "base": R / s if s > 0 else math.inf}
    lim = {"tombamento": c["FS_tomb"], "deslizamento": c["FS_desl"], "base": c["FS_base"]}
    return {"com_q": com_q, "W": W, "U": U, "MU": MU, "N": N, "M_res": Mres, "M_tomb": Ma, "H_at": Hat, "R_atrito": Rat,
            "R_adesao": Rad, "H_res": Hres, "e": e, "tensoes": _sapata(N, e, B) if N > 0 else None, "sigma": s,
            "R": R, "capacidade": cap, "FS": fs, "ok": {k: fs[k] >= lim[k] for k in fs}, "u_talao": ut, "u_ponta": up}


def calcular(c):
    H, hs = c["H"], c["H"] - c["hb"]
    tras, frente, z0 = perfis(c)
    x1 = c["ponta"]                              # face da frente (vertical)
    dk = c["k2"] - c["k1"]
    gc = c["gamma_conc"]
    V = [{"id": "parede1", "nome": "Parede, parte retangular", "F": gc * c["k1"] * hs, "x": x1 + c["k1"] / 2},
         {"id": "parede2", "nome": "Parede, parte triangular", "F": gc * dk * hs / 2, "x": x1 + c["k1"] + dk / 3},
         {"id": "sapata", "nome": "Sapata", "F": gc * c["B"] * c["hb"], "x": c["B"] / 2},
         {"id": "talao", "nome": "Terra sobre o talão", "F": tras.peso(0, hs) * c["talao"],
          "x": c["B"] - c["talao"] / 2}]
    # cunha de terra sobre a face inclinada da parede, por integração exata em cada trecho (peso linear por trecho)
    F = M = 0.0
    zs = sorted({0.0, hs} | {k["z1"] for k in tras.cams if k["z1"] < hs} | ({tras.zw} if 0 < tras.zw < hs else set()))
    for a, b in zip(zs, zs[1:]):
        g = tras.peso(a, b) / (b - a)
        w = lambda z: dk * (1 - z / hs)          # largura de terra entre a face inclinada e o início do talão
        for z, p in ((a, 1), ((a + b) / 2, 4), (b, 1)):      # Simpson: exato para polinômio até o 3º grau
            dF = g * w(z) * (b - a) * p / 6
            F += dF
            M += dF * (x1 + c["k2"] - w(z) / 2)
    V.append({"id": "cunha", "nome": "Terra sobre a face inclinada", "F": F, "x": M / F if F > EPS else x1 + c["k2"]})
    hp = max(c["hf"] - c["hb"], 0.0)
    ha = max(z0 - c["zwf"], 0.0)                 # lâmina d'água livre na frente
    V.append({"id": "ponta", "nome": "Terra (e água) sobre a ponta",
              "F": (frente.peso(0, hp) + c["gamma_w"] * ha) * c["ponta"], "x": c["ponta"] / 2})
    V.append({"id": "q", "nome": "Sobrecarga sobre o talão e a face", "F": c["q"] * (c["talao"] + dk),
              "x": c["B"] - (c["talao"] + dk) / 2})
    for v in V:
        v["M"] = v["F"] * v["x"]
    pas = resultante(frente.trechos("passivo", c["hf"]), c["hf"]) if c["hf"] > 0 else {"F": 0.0, "M": 0.0, "y": 0.0}
    pas = {"F": pas["F"] * c["f_passivo"], "M": pas["M"] * c["f_passivo"], "y": pas["y"]}
    hw = max(H - c["zwf"], 0.0)
    emp = {"ativo": resultante(tras.trechos("ativo", H), H), "agua": resultante(tras.trechos_agua(H), H),
           "agua_frente": {"F": c["gamma_w"] * hw ** 2 / 2, "M": c["gamma_w"] * hw ** 3 / 6, "y": hw / 3}, "passivo": pas}
    # duas situações: sobrecarga só no empuxo (fora do talão, a pior para tombar e deslizar) e em todo o terreno
    comb = [_verificar(c, V, emp, tras, cq) for cq in ((False, True) if c["q"] > 0 else (True,))]
    pior = {k: min(x["FS"][k] for x in comb) for k in ("tombamento", "deslizamento", "base")}
    from .concreto import dimensionar
    r = {"verticais": V, "empuxos": emp, "combinacoes": comb, "FS": pior,
         "ok": {k: all(x["ok"][k] for x in comb) for k in pior},
         "coef": [{k: cm[k] for k in ("nome", "phi", "c", "Ka", "K0", "Kp")} for cm in tras.cams],
         "diagramas": {"ativo": tras.trechos("ativo", H), "agua": tras.trechos_agua(H)}}
    r["concreto"] = dimensionar(c, tras, frente, comb)
    r["ok_geral"] = all(r["ok"].values()) and all(s["ok"] for s in r["concreto"].values())
    return r
