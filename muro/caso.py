"""Entrada do muro de flexão: campos, conferência e normalização. Nada é completado em silêncio: campo vazio vira erro.
Só o NA (sem água) e R (capacidade calculada pelo programa) podem ficar em branco. z para baixo, a partir do topo do muro."""
from __future__ import annotations

from . import formas as F

SEM_AGUA = 1e3


class ErroCaso(ValueError):
    pass


CAMPOS = {
    "q": ("Sobrecarga no terreno (Surcharge)", "kPa", "uniforme, atrás do muro"),
    "gamma_w": ("Peso específico da água", "kN/m³", "γw"),
    "gamma_conc": ("Peso específico do muro (Unit weight of wall)", "kN/m³", "concreto armado"),
    "delta_base": ("Atrito base-solo", "°", "ângulo de atrito entre a sapata e o solo de fundação"),
    "a_base": ("Aderência base-solo", "kPa", "adesão entre a sapata e o solo de fundação"),
    "FS_tomb": ("FS mínimo ao tombamento (overturning)", "-", "exigido na verificação"),
    "FS_desl": ("FS mínimo ao deslizamento (slip)", "-", "exigido na verificação"),
    "FS_base": ("FS mínimo da capacidade de carga (Bearing cap.)", "-", "exigido na verificação"),
    "fck": ("fck do concreto", "MPa", "de 20 a 50 MPa"),
    "fyk": ("fyk do aço", "MPa", "resistência ao escoamento"),
    "gamma_c": ("Coeficiente do concreto γc", "-", "NBR 6118"),
    "gamma_s": ("Coeficiente do aço γs", "-", "NBR 6118"),
    "gamma_f": ("Coeficiente das ações γf", "-", "majora os esforços no ELU"),
    "cob": ("Cobrimento nominal", "m", "até a face da armadura principal"),
    "phi_barra": ("Diâmetro da barra principal", "mm", "usado na altura útil d"),
}
CAMADA = {"espessura": "m", "gamma": "kN/m³", "gamma_sat": "kN/m³", "phi": "°", "c": "kPa", "E": "MPa", "nu": "-"}
FRENTE = {"nao": "não considerar (not considered)", "repouso": "em repouso (at rest)", "passivo": "passivo (passive)"}
PODE_ZERO = {"h1", "h2", "z1", "z2", "v1", "v2", "v3", "x3", "k1", "s1", "s2"}


def _f(d, k, onde):
    try:
        v = float(str(d[k]).replace(",", "."))
        if v != v or abs(v) == float("inf"):
            raise ValueError
        return v
    except (KeyError, TypeError, ValueError):
        raise ErroCaso(f"{onde}: preencha com um número") from None


def _vazio(v):
    return v is None or str(v).strip() == ""


def normalizar(d):
    c = {"nome": str(d.get("nome") or "Muro de flexão")}
    for k, (rot, _, _) in CAMPOS.items():
        c[k] = _f(d, k, rot)
    try:
        c["forma"], c["terreno_tipo"] = int(d["forma"]), int(d["terreno_tipo"])
        m, t = d["muro"], d["terreno"]
        campos_m, campos_t = F.MUROS[c["forma"]][1], F.TERRENOS[c["terreno_tipo"]][1]
    except (KeyError, TypeError, ValueError):
        raise ErroCaso("Escolha a forma do muro e a do terreno") from None
    c["muro"] = {k: _f(m, k, f"Muro, campo {F.CAMPOS[k][0]}") for k in campos_m}
    for k, v in c["muro"].items():
        if v < 0 or (v == 0 and k not in PODE_ZERO):
            raise ErroCaso(f"Muro, campo {F.CAMPOS[k][0]}: valor tem de ser positivo")
    c["terreno"] = {k: _f(t, k, f"Terreno, campo {F.CAMPOS_T[k][0]}") for k in campos_t if k != "pontos"}
    if any(v < 0 for v in c["terreno"].values()) or c["terreno"].get("s", 1) == 0:
        raise ErroCaso("Terreno: as medidas não podem ser negativas, e a inclinação 1:s tem de ser maior que zero")
    if "pontos" in campos_t:
        c["terreno"]["pontos"] = str(t.get("pontos") or "")
        try:
            pts = F.pontos(c["terreno"]["pontos"])
        except ValueError as e:
            raise ErroCaso(f"Terreno: {e}") from None
        if not pts or any(b[0] < a[0] for a, b in zip([(0, 0)] + pts, pts)):
            raise ErroCaso("Terreno por pontos: informe os pontos com a distância crescente a partir do muro")
    c["terreno_h"] = _f(d, "terreno_h", "Profundidade do terreno abaixo do topo do muro")
    for k, nome in (("zw", "NA atrás"), ("zwf", "NA na frente")):
        c[k] = SEM_AGUA if _vazio(d.get(k)) else _f(d, k, nome)
    c["R_base"] = None if _vazio(d.get("R_base")) else _f(d, "R_base", "Capacidade de carga R")
    if d.get("empuxo_parede") not in ("ativo", "repouso"):
        raise ErroCaso("Escolha o empuxo que age na parede (pressure acting on the stem)")
    c["empuxo_parede"] = d["empuxo_parede"]
    if not d.get("camadas"):
        raise ErroCaso("Informe pelo menos uma camada de solo")
    c["camadas"] = []
    for i, cm in enumerate(d["camadas"], 1):
        s = {k: _f(cm, k, f"Camada {i}, {k}") for k in CAMADA}
        s["nome"] = str(cm.get("nome") or f"Camada {i}")
        if s["espessura"] <= 0 or s["gamma"] <= 0 or not 0 <= s["phi"] < 60 or s["c"] < 0 or not 0 <= s["nu"] < .5 or s["E"] <= 0:
            raise ErroCaso(f"Camada {i}: valor fora da faixa física")
        if s["gamma_sat"] <= c["gamma_w"]:
            raise ErroCaso(f"Camada {i}: γsat tem de ser maior que γw")
        s["Eoed"] = s["E"] * 1e3 * (1 - s["nu"]) / ((1 + s["nu"]) * (1 - 2 * s["nu"]))
        c["camadas"].append(s)
    if len({s["nome"] for s in c["camadas"]}) < len(c["camadas"]):
        raise ErroCaso("Dê um nome diferente a cada camada")
    c["ff_tipo"] = d.get("ff_tipo")
    if c["ff_tipo"] not in FRENTE:
        raise ErroCaso("Escolha a resistência na frente do muro (FF resistance)")
    c["hf"], c["ff_solo"] = 0.0, 0
    if c["ff_tipo"] != "nao":
        c["hf"] = _f(d, "hf", "Altura do solo na frente")
        nomes = [s["nome"] for s in c["camadas"]]
        if d.get("ff_solo") not in nomes:
            raise ErroCaso("Escolha o solo da frente do muro entre as camadas")
        c["ff_solo"] = nomes.index(d["ff_solo"])
    for k in ("gamma_w", "gamma_conc", "fyk", "gamma_c", "gamma_s", "gamma_f", "phi_barra"):
        if c[k] <= 0:
            raise ErroCaso(f"{CAMPOS[k][0]}: tem de ser positivo")
    if min(c["hf"], c["q"], c["a_base"], c["delta_base"], c["cob"], c["terreno_h"]) < 0:
        raise ErroCaso("Há medida, carga ou resistência negativa")
    if not 20 <= c["fck"] <= 50:
        raise ErroCaso("fck de 20 a 50 MPa (as fórmulas usadas são as do grupo I da NBR 6118)")
    g = c["muro"]
    if g.get("h1", 0) + g.get("h2", 0) >= g["h"]:
        raise ErroCaso("Muro: h1 (mais h2) tem de ser menor que h")
    if c["forma"] < 15 and c["forma"] % 2 and (g["x1"] < g["xx"] or g["x2"] <= 0):
        raise ErroCaso("Dente: x1 é medido do topo da sapata, então tem de ser maior ou igual a xx")
    m = F.muro(c["forma"], g)
    if g.get("x2", 0) + g.get("x3", 0) > m["B"] + 1e-9:
        raise ErroCaso("O dente não cabe na base")
    if max(x for x, _ in m["tras"]) > m["B"] + 1e-9:
        raise ErroCaso("O topo da parede (ou o console) passa do fim do talão; aumente v2")
    if m["zd"] < m["zt"] - 1e-9:
        raise ErroCaso("A base sobe para trás; o cálculo cobre só base horizontal ou que desce para trás")
    if c["terreno_h"] >= m["hs"] or c["hf"] >= m["zt"]:
        raise ErroCaso("O terreno tem de ficar acima da sapata atrás, e a terra da frente abaixo do topo do muro")
    if c["zwf"] < SEM_AGUA and c["zw"] > c["zwf"]:
        raise ErroCaso("O NA da frente não pode ficar acima do NA de trás")
    if c["zw"] < c["terreno_h"] or c["zwf"] < 0:
        raise ErroCaso("O NA fica acima do terreno ou do topo do muro")
    if min(g.get("shank", m["pe"][1] - m["pe"][0]), g["k"], g["xx"]) - c["cob"] - c["phi_barra"] / 2000 <= 0:
        raise ErroCaso("O cobrimento não cabe na seção de concreto")
    c["geo"] = m
    return c
