"""Armaduras da parede, da ponta e do talão: flexão simples e cortante sem estribo (NBR 6118:2023), por metro."""
from __future__ import annotations

import math


def _esforcos_parede(c, tras, hs):
    """Momento e cortante característicos no engaste da parede: empuxo escolhido + água."""
    from .calculo import resultante
    a = resultante(tras.trechos(c["empuxo_parede"], hs), hs)
    w = resultante(tras.trechos_agua(hs), hs)
    hf = max(hs - c["zwf"], 0.0)                 # a água da frente alivia; o solo da frente é desprezado
    return a["M"] + w["M"] - c["gamma_w"] * hf ** 3 / 6, a["F"] + w["F"] - c["gamma_w"] * hf ** 2 / 2


def _tensao(t, B, x):
    """Tensão de contato (efetiva) em x, contada da ponta."""
    if t["nucleo"]:
        return t["s_ponta"] + (t["s_talao"] - t["s_ponta"]) * x / B
    a = t["contato"]
    if t["s_ponta"] > 0:
        return t["s_ponta"] * max(1 - x / a, 0.0)
    return t["s_talao"] * max(1 - (B - x) / a, 0.0)


def _esforcos_aba(c, comb, lado, carga):
    """M e V na face da parede para a ponta ou o talão; carga = peso para baixo (kPa). M > 0 traciona a face de baixo.
    A tensão é linear por trechos: integra com Simpson em cada trecho, o que é exato."""
    L = c["ponta"] if lado == "ponta" else c["talao"]
    if L <= 0 or comb["tensoes"] is None:
        return 0.0, 0.0
    B, t = c["B"], comb["tensoes"]
    corte = t["contato"] if t["s_ponta"] > 0 else B - t["contato"]
    qb = {0.0, L}
    d_corte = L - corte if lado == "ponta" else corte - (B - L)       # distância até a face
    if not t["nucleo"] and 0 < d_corte < L:
        qb.add(d_corte)
    qb = sorted(qb)

    def p(d):                                    # d: distância à face da parede
        x = L - d if lado == "ponta" else B - L + d
        u = comb["u_ponta"] + (comb["u_talao"] - comb["u_ponta"]) * x / B
        return _tensao(t, B, x) + u - carga
    M = V = 0.0
    for a, b in zip(qb, qb[1:]):
        m = (a + b) / 2
        for d, w in ((a + 1e-12, 1), (m, 4), (b - 1e-12, 1)):
            V += p(d) * (b - a) * w / 6
            M += p(d) * d * (b - a) * w / 6
    return M, V


def secao(c, h, Mk, Vk):
    fck, gc = c["fck"], c["gamma_c"]
    d = h - c["cob"] - c["phi_barra"] / 2000
    fcd = fck / gc * 1e3
    fyd = c["fyk"] / c["gamma_s"] * 1e3
    eta = 1.0 if fck <= 40 else (40 / fck) ** (1 / 3)                 # ηc, NBR 6118:2023
    Md, Vd = c["gamma_f"] * abs(Mk), c["gamma_f"] * abs(Vk)
    fctm = 0.3 * fck ** (2 / 3)
    Md_min = 0.8 * (h * h / 6) * 1.3 * fctm * 1e3                      # 0,8·W0·fctk,sup
    sc = 0.85 * eta * fcd

    def as_(M):
        r = 1 - 2 * M / (sc * d * d)
        if r < 0:
            return None, None
        x = d * (1 - math.sqrt(r)) / 0.8
        return M / (fyd * (d - 0.4 * x)) * 1e4, x / d
    As, xd = as_(Md)
    Asm = max(as_(Md_min)[0] or 0.0, 0.0015 * h * 1e4)
    ductil = xd is not None and xd <= 0.45
    adot = max(As, Asm) if As is not None else None
    k = max(1.6 - d, 1.0)
    rho = min((adot or 0.0) / 1e4 / d, 0.02)
    fctd = 0.7 * fctm / gc * 1e3
    Vrd1 = 0.25 * fctd * k * (1.2 + 40 * rho) * d
    return {"h": h, "d": d, "Mk": Mk, "Vk": Vk, "Md": Md, "Vd": Vd, "Md_min": Md_min, "xd": xd, "As_calc": As, "As_min": Asm,
            "As": adot, "k": k, "rho": rho, "VRd1": Vrd1, "ok_flexao": ductil, "ok_cortante": Vd <= Vrd1,
            "ok": ductil and Vd <= Vrd1}


def dimensionar(c, tras, frente, comb):
    hs = c["H"] - c["hb"]
    out = {"parede": secao(c, c["k2"], *_esforcos_parede(c, tras, hs))}
    pp = c["gamma_conc"] * c["hb"]
    z0 = c["H"] - c["hf"]
    c_ponta = pp + frente.peso(0, max(c["hf"] - c["hb"], 0.0)) + c["gamma_w"] * max(z0 - c["zwf"], 0.0)
    for lado in ("ponta", "talao"):
        esf = []
        for cb in comb:
            carga = c_ponta if lado == "ponta" else pp + tras.peso(0, hs) + (c["q"] if cb["com_q"] else 0.0)
            esf.append(_esforcos_aba(c, cb, lado, carga))
        M = max((m for m, _ in esf), key=abs)
        V = max((v for _, v in esf), key=abs)
        out[lado] = secao(c, c["hb"], M, V)
        out[lado]["face_tracionada"] = "inferior" if M > 0 else "superior"
    out["parede"]["face_tracionada"] = "do lado da terra"
    return out
