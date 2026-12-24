"""Campos que só existem no PLAXIS, com o nome do PLAXIS junto da explicação. Campo vazio vira erro, menos os que dizem
que podem ficar em branco."""
from __future__ import annotations

import math

from ..caso import CAMPOS, FRENTE, ErroCaso, _f, _vazio

MALHAS = {"very coarse": 0.1, "coarse": 0.067, "medium": 0.05, "fine": 0.035, "very fine": 0.025}
MODELOS = {"MC": "Mohr-Coulomb", "HS": "Hardening soil"}
GRUPOS = (("Concreto do muro (Linear elastic, Non-porous)", ("E_conc", "alpha_E", "nu_conc")),
          ("Solo no PLAXIS (Material model)", ("modelo_solo", "c_min", "c_min_talude")),
          ("Hardening soil (só usado com este modelo)", ("hs_eoed", "hs_eur", "hs_m", "hs_pref", "hs_nu_ur")),
          ("Fases, contorno e malha (Staged construction, Model contour, Mesh)", ("passo", "k_frente", "k_tras", "k_fundo", "malha", "refino", "max_passos", "max_passos_msf", "passos_msf")),
          ("Critérios", ("FS_msf", "u_max")),
          ("Instalação do PLAXIS", ("exe", "python", "porta")))
# chave: (rótulo, unidade, explicação, mínimo, máximo, pode ficar em branco)
PX = {
    "E_conc": ("Módulo do concreto (ERef)", "GPa", "em branco = Ecs da NBR 6118, calculado com o fck e αE", 1, 100, True),
    "alpha_E": ("αE do agregado", "-", "NBR 6118, 8.2.8: basalto 1,2; granito 1,0; calcário 0,9; arenito 0,7", .5, 1.5, False),
    "nu_conc": ("Poisson do concreto (nu)", "-", "NBR 6118, 8.2.9: 0,2", 0, .49, False),
    "modelo_solo": ("Modelo do solo (Material model)", "-", "Mohr-Coulomb usa ERef = E; Hardening soil usa E50ref = E", None, None, False),
    "c_min": ("Coesão mínima, terreno horizontal (cRef)", "kPa", "as camadas com c menor entram com este valor, porque o PLAXIS converge mal com c = 0", 0, 5, False),
    "c_min_talude": ("Coesão mínima, terreno não horizontal (cRef)", "kPa", "o mesmo, com talude ou degrau atrás. A coesão a mais aumenta o FS, contra a segurança", 0, 5, False),
    "hs_eoed": ("EoedRef / E50ref", "-", "relação entre os módulos", .1, 5, False), "hs_eur": ("EurRef / E50ref", "-", "relação entre os módulos", 1, 20, False),
    "hs_m": ("Expoente m (powerm)", "-", "variação da rigidez com a tensão", 0, 1, False), "hs_pref": ("Tensão de referência (pRef)", "kPa", "tensão em que valem os módulos", 1, 1000, False),
    "hs_nu_ur": ("Poisson de descarga (nuUR)", "-", "descarga e recarga", 0, .49, False),
    "passo": ("Altura de cada camada de aterro", "m", "cada camada lançada atrás do muro é uma fase", .1, 20, False),
    "k_frente": ("Contorno à frente da ponta", "× H", "distância da ponta até a borda, em alturas do muro. Curta demais, prende a ruptura e aumenta o FS", .5, 20, False),
    "k_tras": ("Contorno atrás do talão", "× H", "distância do talão até a borda, em alturas do muro", .5, 20, False),
    "k_fundo": ("Contorno abaixo da base", "× H", "profundidade da borda de baixo, em alturas do muro", .3, 20, False),
    "malha": ("Malha (Element distribution)", "-", "mais fina é mais precisa e mais lenta", None, None, False),
    "refino": ("Refino junto ao muro (Coarseness factor)", "-", "1 = sem refino; menor que 1 deixa os elementos do muro menores", .03, 1, False),
    "max_passos": ("Passos por fase (Max steps)", "-", "limite de passos de cálculo de cada fase", 50, 10000, False),
    "max_passos_msf": ("Passos na Safety (Max steps)", "-", "limite de passos da redução de φ e c. Se a curva ΣMsf ainda sobe no fim, aumente; o tempo cresce na mesma proporção", 30, 10000, False),
    "passos_msf": ("Passos guardados na Safety (Max number of steps stored)", "-", "pontos da curva ΣMsf × deslocamento. Cada passo ocupa cerca de 2,5 MB no disco", 5, 250, False),
    "FS_msf": ("FS mínimo global (ΣMsf)", "-", "exigido na redução de φ e c (Safety)", 1, 5, False),
    "u_max": ("Deslocamento máximo do topo", "mm", "em branco = só informa o valor, sem verificar", 0, 1000, True),
    "exe": ("Programa PLAXIS 2D Input", "txt", "caminho do Plaxis2DXInput.exe", None, None, False),
    "python": ("Pasta site-packages do PLAXIS", "txt", "onde está o pacote plxscripting", None, None, False),
    "porta": ("Porta do servidor de scripts", "-", "se estiver ocupada, o app usa a seguinte livre", 1024, 65000, False),
}
OPCOES = {"modelo_solo": MODELOS, "malha": {k: f"{k} ({str(v).replace('.', ',')})" for k, v in MALHAS.items()}}
ROTULOS = {
    "q": ("Sobrecarga no terreno (Line load, qy)", "kPa", "por metro na horizontal; no talude, qy = q·cos β"),
    "gamma_w": ("Peso específico da água (Water weight)", "kN/m³", "γw"),
    "gamma_conc": ("Peso específico do concreto (gammaUnsat)", "kN/m³", "concreto armado"),
    "delta_base": ("Atrito base-solo (phi da interface da base)", "°", "ângulo de atrito entre a sapata e o solo de fundação"),
    "a_base": ("Aderência base-solo (cRef da interface da base)", "kPa", "adesão entre a sapata e o solo de fundação"),
    "FS_tomb": ("FS mínimo ao tombamento", "-", "só no cálculo manual"), "FS_desl": ("FS mínimo ao deslizamento", "-", "só no cálculo manual"),
    "FS_base": ("FS mínimo da capacidade de carga", "-", "só no cálculo manual"),
}
CAMPOS_PX = {k: ROTULOS.get(k, v) for k, v in CAMPOS.items()}
FRENTE_PX = {k: v.split(" (")[0] for k, v in FRENTE.items()}


def normalizar(d, c):
    """d: entrada da tela; c: caso já normalizado (caso.normalizar). Devolve os dados do PLAXIS com os calculados."""
    e, p = d.get("plaxis") or {}, {}
    for k, (rot, un, _, lo, hi, branco) in PX.items():
        if k in OPCOES:
            if e.get(k) not in OPCOES[k]:
                raise ErroCaso(f"{rot}: escolha uma opção")
            p[k] = e[k]
        elif un == "txt":
            if _vazio(e.get(k)):
                raise ErroCaso(f"{rot}: preencha o caminho")
            p[k] = str(e[k]).strip()
        elif branco and _vazio(e.get(k)):
            p[k] = None
        else:
            v = _f(e, k, rot)
            if not lo <= v <= hi:
                raise ErroCaso(f"{rot}: use um valor de {lo:g} a {hi:g}".replace(".", ","))
            p[k] = v
    p["porta"], p["max_passos"] = int(p["porta"]), int(p["max_passos"])
    p["passos_msf"], p["max_passos_msf"] = int(p["passos_msf"]), int(p["max_passos_msf"])
    p["horizontal"] = c["terreno_tipo"] == 1
    cm = p["c_min"] if p["horizontal"] else p["c_min_talude"]
    p["camadas"] = []
    for i, (s, ent) in enumerate(zip(c["camadas"], d["camadas"]), 1):
        psi = max(s["phi"] - 30, 0.0) if _vazio(ent.get("psi")) else _f(ent, "psi", f"Camada {i}, psi")
        r = _f(ent, "Rinter", f"Camada {i}, Rinter")
        if not 0 <= psi <= s["phi"] or not .01 <= r <= 1:
            raise ErroCaso(f"Camada {i}: psi vai de 0 a phi, e Rinter de 0,01 a 1")
        p["camadas"].append({"nome": s["nome"], "gamma": s["gamma"], "gamma_sat": s["gamma_sat"], "phi": s["phi"], "c_ent": s["c"], "c": max(s["c"], cm),
                             "psi": psi, "psi_calc": _vazio(ent.get("psi")), "E": s["E"] * 1e3, "nu": s["nu"], "Rinter": r})
    fck = c["fck"]                                        # NBR 6118, 8.2.8, grupo I
    p["alpha_i"], p["Eci"] = min(.8 + .2 * fck / 80, 1.0), p["alpha_E"] * 5.6 * math.sqrt(fck)
    p["Ec"] = (p["E_conc"] or p["alpha_i"] * p["Eci"]) * 1e6   # kPa
    return p
