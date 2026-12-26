"""Adaptador do muro de flexão para o módulo slide_global (botão "Verificar estabilidade global")."""
from __future__ import annotations

import copy
import math

from . import formas as F
from .caso import CAMPOS, SEM_AGUA, _vazio, normalizar
from .calculo import modelo

DE_CAMADA = [("gamma", "γ, peso específico natural", "kN/m³"), ("phi", "φ, ângulo de atrito efetivo", "°"), ("c", "c, coesão efetiva", "kPa")]
# campos que o app exige e que o modelo do Slide não usa: vazios, recebem estes números só para o caso passar na conferência
NEUTROS = {"delta_base": 0, "a_base": 0, "FS_tomb": 1, "FS_desl": 1, "FS_base": 1, "fck": 25, "fyk": 500, "gamma_c": 1, "gamma_s": 1, "gamma_f": 1, "cob": 0, "phi_barra": 1}


def _n(v):
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return 0.0


def _com_agua(caso):
    return not _vazio(caso.get("zw")) and _n(caso["zw"]) < SEM_AGUA


def campos(caso):
    if _n(caso.get("hf")) <= 0:
        return []
    sem = caso.get("ff_tipo") == "nao"
    return [{"id": "frente", "grupo": "Projeto", "rotulo": "Solo na frente do muro", "tipo": "opcao", "padrao": "não entra" if sem else "entra",
             "opcoes": [["entra", "entra, com a altura h do projeto"], ["não entra", "não entra: terreno da frente no nível da base"]],
             "dica": "O solo da frente ajuda a segurar a ruptura. Tire-o se ele puder ser escavado ou erodido."
                     + (" O projeto não considera a resistência dele, por isso começa fora do modelo." if sem else "")}]


def pendencias(caso, respostas):
    """O que falta para o Slide. onde = "caso": a resposta vai para o formulário do app; "slide": vale só para o modelo."""
    out, cams = [], caso.get("camadas") or []
    for i, cm in enumerate(cams):
        nome = cm.get("nome") or f"Camada {i + 1}"
        lista = DE_CAMADA + ([("gamma_sat", "γsat, peso específico saturado", "kN/m³")] if _com_agua(caso) else [])
        if i < len(cams) - 1:
            lista = [("espessura", "espessura", "m")] + lista
        out += [{"id": f"camadas.{i}.{k}", "onde": "caso", "rotulo": f"{nome}: {r}", "un": un} for k, r, un in lista if _vazio(cm.get(k))]
    exigidos = ["q", "gamma_conc"] + (["gamma_w"] if _com_agua(caso) else [])
    out += [{"id": k, "onde": "caso", "rotulo": CAMPOS[k][0], "un": CAMPOS[k][1]} for k in exigidos if _vazio(caso.get(k))]
    if caso.get("ff_tipo") != "nao" and _vazio(caso.get("hf")):
        out.append({"id": "hf", "onde": "caso", "rotulo": "Altura h do solo na frente, da base da sapata para cima", "un": "m"})
    if _com_agua(caso) and _vazio(caso.get("zwf")) and "na_frente" not in respostas:
        g, n = caso.get("muro") or {}, int(caso["forma"])
        zt = F.muro(n, {k: _n(g.get(k)) for k in F.MUROS[n][1]})["zt"]
        out.append({"id": "na_frente", "onde": "slide", "rotulo": "Nível d'água na frente do muro, abaixo do topo", "un": "m", "sugestao": round(max(_n(caso["zw"]), zt), 2),
                    "dica": "O Slide precisa da linha d'água até a frente do modelo. O valor sugerido é a cota da base do muro, ou a do NA de trás se ele for mais fundo."})
    return out


def _completo(caso, op, respostas):
    c = copy.deepcopy(caso)
    for k, v in {**NEUTROS, "gamma_w": 10}.items():
        if _vazio(c.get(k)):
            c[k] = v
    for cm in c.get("camadas") or []:
        for k, v in (("espessura", 1), ("E", 1), ("nu", 0.3), ("gamma_sat", max(_n(cm.get("gamma")), _n(c["gamma_w"]) + 1))):
            if _vazio(cm.get(k)):
                cm[k] = v
    if "frente" in op:
        c["ff_tipo"] = "nao" if op["frente"] == "não entra" else "repouso"
    if "na_frente" in respostas:
        c["zwf"] = respostas["na_frente"]
    return c


def _x(linha, z):
    """x da face na cota z; em trecho horizontal ou com mais de um cruzamento, o mais à direita."""
    xs = []
    for (a, za), (b, zb) in zip(linha, linha[1:]):
        if min(za, zb) - 1e-9 <= z <= max(za, zb) + 1e-9:
            xs += [a, b] if abs(zb - za) < 1e-9 else [a + (b - a) * (z - za) / (zb - za)]
    return max(xs)


def _com_ponto(pts, p):
    """Contorno com p como vértice, se p cai em um lado. Sem isso o arredondamento abre uma fresta entre o muro e o solo no contorno do modelo."""
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        out.append(a)
        if min(math.dist(a, p), math.dist(b, p)) > 1e-9 and abs(math.dist(a, p) + math.dist(p, b) - math.dist(a, b)) < 1e-9:
            out.append(p)
    return out


def dados(caso, op, respostas):
    """O projeto no formato de slide_global/LEIA.md. Eixos: x da ponta da sapata para trás; y = −z, zero no topo do muro."""
    c = normalizar(_completo(caso, op, respostas))
    md, h, B, zt = modelo(c), c["terreno_h"], c["geo"]["B"], c["geo"]["zt"]
    frente = [*md["fr"], (0.0, zt)]                                                        # do topo da parede à ponta da base
    zf = zt - c["hf"]
    xf = _x(frente, zf) if c["hf"] > 0 else 0.0
    face = [p for p in reversed(frente) if p[1] < zf - 1e-9]                              # do terreno da frente até o topo
    alto = [p for p in md["tras"] if p[1] < h - 1e-9]                                      # tardoz acima do terreno
    ter = [(md["xs"] + x, h + z) for x, z in md["pts_terreno"]]
    ter.append((ter[-1][0] + 1.0, ter[-1][1] + md["m_terreno"]))
    sup = []
    for x, z in [(xf, zf), *face, *alto, *ter]:
        if not sup or max(abs(x - sup[-1][0]), abs(-z - sup[-1][1])) > 1e-9:
            sup.append((x, -z))
    mats = {f"S{i}": {"nome": s["nome"], "gamma": s["gamma"], "gamma_sat": s["gamma_sat"], "c": s["c"], "phi": s["phi"]} for i, s in enumerate(c["camadas"], 1)}
    mats["MURO"] = {"nome": "Muro", "gamma": c["gamma_conc"], "infinito": True, "cor": "#9AA0A8"}
    trechos, avisos, cams, z = [], [], [], 0.0
    if c["hf"] > 0:
        abaixo = [(xf, zf)] + [p for p in frente if p[1] > zf + 1e-9]
        trechos.append({"material": f"S{c['ff_solo'] + 1}", "pts": [(-1e4, -zf)] + [(x, -y) for x, y in abaixo] + [(-1e4, -zt)]})
    elif _n(caso.get("hf")) > 0:
        avisos.append("O solo da frente ficou fora do modelo: o terreno da frente está no nível da base da sapata.")
    for i, s in enumerate(c["camadas"], 1):
        z += s["espessura"]
        cams.append({"material": f"S{i}", "y_base": -z})
    na = None
    if c["zw"] < SEM_AGUA:
        xa = _x(frente, c["zwf"]) if c["zwf"] < zt else 0.0
        xb = _x(md["tras"], c["zw"]) if c["zw"] < md["tras"][-1][1] else B
        na = [(xa, -c["zwf"]), (max(xb, xa + 0.01), -c["zw"])]
    contorno = _com_ponto(_com_ponto([tuple(p) for p in md["pts"]], (xf, zf)), ter[0])
    fundo = max(y for x, y in md["pts"] if x > B - 1e-9)                                  # com o dente no fim do talão, o fundo do dente
    return {"nome": c["nome"], "avisos": avisos, "H": max(zt, c["geo"]["zd"]), "topo": 0.0, "pe": (0.0, -zt), "tras": (B, -fundo), "superficie": sup,
            "muro": [{"material": "MURO", "pts": [(x, -y) for x, y in contorno]}], "trechos": trechos, "materiais": mats, "camadas": cams, "na": na, "gamma_w": c["gamma_w"],
            "cargas": [{"nome": f"Sobrecarga q = {c['q']:g} kPa".replace(".", ","), "x1": ter[0][0], "x2": None, "q": c["q"]}], "circulo": None}
