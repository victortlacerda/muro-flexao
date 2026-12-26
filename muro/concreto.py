"""Armaduras da parede, da ponta e do talão: flexão simples e cortante sem estribo (NBR 6118:2023), por metro."""
from __future__ import annotations

import math


def _esforcos_parede(c, md, z):
    """Momento e cortante característicos na seção da parede à profundidade z: empuxo escolhido (horizontal) + água.
    Desprezados, a favor da segurança: a terra da frente, o peso próprio e o alívio do console."""
    from .calculo import resultante
    p = md["parede"]
    a, w = resultante(p.trechos(c["empuxo_parede"], z), z), resultante(p.trechos_agua(z), z)
    cb, hf = math.cos(p.beta), max(z - c["zwf"], 0.0)
    return a["M"] * cb + w["M"] - c["gamma_w"] * hf ** 3 / 6, a["F"] * cb + w["F"] - c["gamma_w"] * hf ** 2 / 2


def _tensao(t, B, x):
    """Tensão de contato (efetiva) em x, contada da ponta."""
    if t["nucleo"]:
        return t["s_ponta"] + (t["s_talao"] - t["s_ponta"]) * x / B
    a = t["contato"]
    if t["s_ponta"] > 0:
        return t["s_ponta"] * max(1 - x / a, 0.0)
    return t["s_talao"] * max(1 - (B - x) / a, 0.0)


def _esforcos_aba(md, comb, lado, carga, n=2000):
    """M e V na face da parede para a ponta ou o talão. carga(x): peso para baixo (kPa). M > 0 traciona a face de baixo."""
    B, t = md["B"], comb["tensoes"]
    x0, x1 = (0.0, md["pe"][0]) if lado == "ponta" else (md["pe"][1], B)
    L = x1 - x0
    if L <= 1e-9 or t is None:
        return 0.0, 0.0
    M = V = 0.0
    for i in range(n):
        x = x0 + (i + 0.5) * L / n
        d = x1 - x if lado == "ponta" else x - x0
        p = _tensao(t, B, x) + comb["u_ponta"] + (comb["u_talao"] - comb["u_ponta"]) * x / B - carga(x)
        V += p * L / n
        M += p * d * L / n
    return M, V


def _tensao_na_ponta(comb, B):
    """Resultante do lado do talão: a ponta fica com a tensão média, sem o alívio. O empuxo pode crescer do ativo, usado na base,
    para o de repouso, usado na parede, e isso leva a resultante de volta para a ponta. O GEO5 faz o mesmo."""
    t = comb["tensoes"]
    if not t or t["s_ponta"] >= t["s_talao"]:
        return comb
    s = comb["V"] / B
    return dict(comb, tensoes={"s_ponta": s, "s_talao": s, "contato": B, "nucleo": True})


def _equilibrar(abas, Mpar):
    """Equilíbrio do nó: o momento da parede é a soma dos da ponta e do talão (o GEO5 faz o mesmo ajuste).
    abas: {lado: (M, V)}. Devolve {lado: (M ajustado, V, M antes do ajuste)} e a soma das duas."""
    no = {k for k, (M, _) in abas.items() if (M > 0) == (k == "ponta")}
    soma = sum(abs(abas[k][0]) for k in no)
    f = abs(Mpar) / soma if soma > 1e-9 and abs(Mpar) > soma else 1.0
    return {k: (M * (f if k in no else 1.0), V, M) for k, (M, V) in abas.items()}, soma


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


def dimensionar(c, md, comb, Eav, n=2000):
    gc, gw, g = c["gamma_conc"], c["gamma_w"], c["muro"]
    h, hs = md["pe"][1] - md["pe"][0], md["hs"]
    out = {"parede": dict(secao(c, h, *_esforcos_parede(c, md, hs)), z=hs, face_tracionada="do lado da terra", nome="Parede, no pé")}
    if g.get("h1", 0) > c["terreno_h"] and c["forma"] in (9, 10, 13, 14, 15):
        out["parede_h1"] = dict(secao(c, g["k"], *_esforcos_parede(c, md, g["h1"])), z=g["h1"], face_tracionada="do lado da terra",
                                nome="Parede, na mudança de seção")
    if c["forma"] in (5, 6) and g["v3"] > 0:
        p = md["parede"].peso(c["terreno_h"], g["h1"]) + c["q"] + gc * g["h2"]
        out["console"] = dict(secao(c, g["h2"], p * g["v3"] ** 2 / 2, p * g["v3"]), face_tracionada="superior", nome="Console")
    # ponta: só o peso próprio e a água (a terra da frente pode ser retirada, e o GEO5 também a despreza); talão: terra até o terreno, sobrecarga e a parcela vertical do empuxo no fim do talão
    v1, v2 = md["pe"][0], md["B"] - md["pe"][1]
    za = md["zt"] - g["xx"]                                  # topo da sapata na ponta
    q_ponta = gw * max(za - c["zwf"], 0.0) + gc * (md["h_ponta"] + g["xx"]) / 2
    zb = md["tras"][-2][1]
    esp = md["zd"] - zb if c["forma"] == 16 else g["xx"]
    maior = lambda q: (max((m for m, _ in q), key=abs), max((v for _, v in q), key=abs))
    Mpar, grupos = out["parede"]["Mk"], [{}]
    if v1 > 1e-9:                                            # plano vertical no fim do talão
        grupos[0]["ponta"] = maior([_esforcos_aba(md, _tensao_na_ponta(cb, md["B"]), "ponta", lambda x: q_ponta, n) for cb in comb])
    if v2 > 1e-9:
        esf = []
        for cb in comb:
            qs = c["q"] if cb["com_q"] else 0.0
            M, V = _esforcos_aba(md, cb, "talao", lambda x: md["plano"].peso(md["cota"](x), zb) + qs + gc * esp, n)
            esf.append((M - Eav * v2, V - Eav))
        grupos[0]["talao"] = maior(esf)
    pi = comb[-1].get("plano_dente") or comb[-1].get("plano")
    if pi and pi["tensoes"] and v1 > 1e-9 and v2 > 1e-9 and c["forma"] != 16:      # plano que sobe do talão, o do GEO5
        M, V = _esforcos_aba(md, pi, "talao", lambda x: gc * esp, n)
        cargas = pi["sobre_talao"]
        grupos.append({"ponta": _esforcos_aba(md, _tensao_na_ponta(pi, md["B"]), "ponta", lambda x: q_ponta, n),
                       "talao": (M - sum(F * (x - md["pe"][1]) for F, x in cargas), V - sum(F for F, _ in cargas))})
    ajust = [_equilibrar(q, Mpar) for q in grupos]
    for lado, alt_s, nome in (("ponta", md["h_ponta"], "Ponta"), ("talao", md["h_talao"] if c["forma"] != 16 else g["xx"] + g["z1"], "Talão")):
        op = [q[lado] for q, _ in ajust if lado in q]
        if not op:
            continue
        M, _, M0 = max(op, key=lambda q: abs(q[0]))          # cada plano fecha o seu equilíbrio; vale o maior de cada seção
        out[lado] = dict(secao(c, alt_s, M, max((q[1] for q in op), key=abs)), face_tracionada="inferior" if M > 0 else "superior", nome=nome)
        if abs(M - M0) > 1e-9:
            out[lado]["Mk0"] = M0
    soma = max(q for _, q in ajust)
    if soma > abs(Mpar):
        out["parede"].update(secao(c, out["parede"]["h"], math.copysign(soma, Mpar), out["parede"]["Vk"]), Mk0=Mpar)
    return out
