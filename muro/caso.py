"""Entrada do muro de flexão: campos, conferência e normalização. Nenhum valor é completado em silêncio: campo
obrigatório vazio vira erro. Só zw/zwf (sem água) e R_base (capacidade calculada) podem ficar em branco.

Profundidades z a partir do topo do muro (= terreno atrás, horizontal). x a partir da ponta da base (toe).
"""
from __future__ import annotations

SEM_AGUA = 1e3


class ErroCaso(ValueError):
    pass


# chave: (rótulo, unidade, explicação). O nome em inglês entre parênteses é o do GEO5.
CAMPOS = {
    "H": ("Altura total H", "m", "do terreno de trás até o fundo da sapata"),
    "k1": ("Espessura no topo da parede", "m", "largura da parede (stem) no topo"),
    "k2": ("Espessura na base da parede", "m", "largura da parede no encontro com a sapata; o engrossamento fica no lado da terra"),
    "ponta": ("Ponta da sapata (toe)", "m", "trecho da sapata à frente da parede"),
    "talao": ("Talão da sapata (heel)", "m", "trecho da sapata sob a terra contida"),
    "hb": ("Espessura da sapata", "m", "altura da base de concreto"),
    "hf": ("Solo na frente do muro (FF resistance)", "m", "altura de terra na frente, medida do fundo da sapata"),
    "q": ("Sobrecarga no terreno (Surcharge)", "kPa", "uniforme, atrás do muro"),
    "gamma_w": ("Peso específico da água", "kN/m³", "γw"),
    "gamma_conc": ("Peso específico do concreto", "kN/m³", "concreto armado"),
    "delta_base": ("Atrito base-solo", "°", "ângulo de atrito entre a sapata e o solo de fundação"),
    "a_base": ("Aderência base-solo", "kPa", "adesão entre a sapata e o solo de fundação"),
    "f_passivo": ("Fração do empuxo passivo", "-", "0 = despreza a terra da frente; 1 = passivo inteiro"),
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


def _f(d, k, onde):
    try:
        return float(str(d[k]).replace(",", "."))
    except (KeyError, TypeError, ValueError):
        raise ErroCaso(f"{onde}: preencha '{k}'") from None


def normalizar(d):
    c = {"nome": str(d.get("nome") or "Muro de flexão")}
    for k, (rot, _, _) in CAMPOS.items():
        c[k] = _f(d, k, rot)
    for k in ("zw", "zwf"):
        c[k] = SEM_AGUA if d.get(k) in (None, "") else _f(d, k, k)
    c["R_base"] = None if d.get("R_base") in (None, "") else _f(d, "R_base", "R_base")
    c["empuxo_parede"] = d.get("empuxo_parede")
    if c["empuxo_parede"] not in ("ativo", "repouso"):
        raise ErroCaso("Escolha o empuxo do dimensionamento da parede: ativo ou repouso")
    if not d.get("camadas"):
        raise ErroCaso("Informe pelo menos uma camada de solo")
    c["camadas"] = []
    for i, cm in enumerate(d["camadas"], 1):
        s = {k: _f(cm, k, f"camada {i}") for k in CAMADA}
        s["nome"] = str(cm.get("nome") or f"Camada {i}")
        if s["espessura"] <= 0 or not 0 <= s["phi"] < 60 or s["c"] < 0 or not 0 <= s["nu"] < .5 or s["E"] <= 0:
            raise ErroCaso(f"camada {i}: valor fora da faixa física")
        if s["gamma_sat"] <= c["gamma_w"]:
            raise ErroCaso(f"camada {i}: γsat tem de ser maior que γw")
        s["Eoed"] = s["E"] * 1e3 * (1 - s["nu"]) / ((1 + s["nu"]) * (1 - 2 * s["nu"]))
        c["camadas"].append(s)
    for k in ("H", "k1", "k2", "hb", "gamma_w", "gamma_conc", "fyk", "gamma_c", "gamma_s", "gamma_f", "phi_barra"):
        if c[k] <= 0:
            raise ErroCaso(f"{CAMPOS[k][0]}: tem de ser positivo")
    if min(c["ponta"], c["talao"], c["hf"], c["q"], c["a_base"], c["delta_base"], c["cob"], c["zw"], c["zwf"]) < 0:
        raise ErroCaso("Há medida, carga ou profundidade negativa")
    if c["k2"] < c["k1"]:
        raise ErroCaso("A espessura na base da parede tem de ser maior ou igual à do topo")
    if c["hb"] >= c["H"] or c["hf"] >= c["H"]:
        raise ErroCaso("A sapata e a terra da frente têm de ser mais baixas que H")
    if not 0 <= c["f_passivo"] <= 1:
        raise ErroCaso("A fração do passivo vai de 0 a 1")
    if not 20 <= c["fck"] <= 50:
        raise ErroCaso("fck de 20 a 50 MPa (as fórmulas usadas são as do grupo I da NBR 6118)")
    if c["zw"] < c["H"] and c["zwf"] < c["zw"]:
        raise ErroCaso("O NA na frente não pode ficar acima do NA atrás")
    if c["zwf"] < c["H"] and c["zw"] >= c["H"]:
        raise ErroCaso("Há água na frente mas não atrás: informe o NA atrás")
    c["B"] = c["ponta"] + c["k2"] + c["talao"]
    d_min = min(c["k2"], c["hb"]) - c["cob"] - c["phi_barra"] / 2000
    if d_min <= 0:
        raise ErroCaso("O cobrimento não cabe na seção de concreto")
    return c
