"""Seções da memória de cálculo que tratam do PLAXIS 2D."""
from __future__ import annotations

import base64
from pathlib import Path

from ..croqui import br
from . import figuras
from .entrada import MALHAS, MODELOS, PX
from .modelo import fases_previstas, geometria

ULTIMA = 12
REFS = ("SEEQUENT. PLAXIS 2D: Reference Manual; Material Models Manual; Scientific Manual. 2024.",
        "BOLTON, M. D. The strength and dilatancy of sands. Géotechnique, v. 36, n. 1, 1986.",
        "BRINKGREVE, R. B. J.; BAKKER, H. L. Non-linear finite element analysis of safety factors. Computer Methods and Advances in Geomechanics, 1991.")


def _sit(ok):
    return "não verificado" if ok is None else "atende" if ok else "NÃO ATENDE"


def resumo(d, c, px):
    p, x = px["p"], px["x"]
    if x is None:
        d.p("O modelo do PLAXIS 2D ainda não foi calculado nesta memória. As seções 8 e 9 trazem os dados de entrada e o passo a passo.")
        return
    if not x["ok_calculo"]:
        d.p("O cálculo no PLAXIS não terminou em todas as fases. " + (x["erro"] or ""))
    lin = [("FS global (ΣMsf)", br(x["FS"]), "≥ " + br(p["FS_msf"]), _sit(x["ok_FS"])),
           ("Deslocamento horizontal do topo", "–" if x["u_topo"] is None else br(abs(x["u_topo"]), 1) + " mm", "–" if p["u_max"] is None else "≤ " + br(p["u_max"], 1) + " mm", _sit(x["ok_u"]))]
    lin += [(f"{s['nome']}: flexão, com os esforços do PLAXIS", f"Md = {br(abs(s['Md']))} kN·m/m", f"As = {br(s['As'])} cm²/m", _sit(s["ok_flexao"])) for s in x["concreto"].values()]
    lin += [(f"{s['nome']}: cortante, com os esforços do PLAXIS", f"Vd = {br(s['Vd'])} kN/m", f"VRd1 = {br(s['VRd1'])} kN/m", _sit(s["ok_cortante"])) for s in x["concreto"].values()]
    d.tab("Quadro de verificações do PLAXIS 2D", ("Verificação", "Resultado", "Limite ou armadura", "Situação"), lin)
    if x["faltou"]:
        d.p("Resultados que não puderam ser lidos no PLAXIS Output: " + "; ".join(x["faltou"]) + ".")


def secoes(d, c, r, px):
    p, x = px["p"], px["x"]
    geo = x["geometria"] if x else geometria(c, p)
    x0, yb, x1, yt = geo["contorno"]
    hs = p["modelo_solo"] == "HS"
    d.h("8 Modelo no PLAXIS 2D")
    d.p("Modelo de deformação plana (Plane strain) com elementos de 15 nós. O muro é um polígono de concreto com a forma real, linear elástico e não poroso, "
        "com interfaces em todo o contorno que toca o solo. A obra é calculada como reaterro: terreno natural na cota da base, muro, solo da frente, "
        "aterro em camadas, nível d'água final e sobrecarga. A Safety reduz tan φ e c do solo e das interfaces até a ruptura; o concreto não é reduzido.")
    d.p("O FS do PLAXIS é um só, o ΣMsf, do mecanismo que rompe primeiro. Ele não se compara diretamente com os três FS do cálculo manual.")
    un = lambda k: "" if PX[k][1] in ("-", "txt") else " " + PX[k][1]
    ver = lambda k: MODELOS[p[k]] if k == "modelo_solo" else f"{p[k]} ({MALHAS[p[k]]})".replace(".", ",") if k == "malha" else "em branco" if p[k] is None else f"{p[k]:g}".replace(".", ",") + un(k)
    d.tab("Dados do modelo", ("Campo", "Valor", "Significado"), [(PX[k][0], ver(k), PX[k][2]) for k in PX if k not in ("exe", "python", "porta") and (hs or not k.startswith("hs_"))])
    if p["E_conc"] is None:
        d.eq("Módulo do concreto, NBR 6118, 8.2.8:", f"Eci = αE·5600·√fck = {br(p['alpha_E'])}·5600·√{br(c['fck'], 0)} = {br(p['Eci'] * 1e3, 0)} MPa",
             f"αi = 0,8 + 0,2·fck/80 = {br(p['alpha_i'], 3)} ≤ 1", f"ERef = Ecs = αi·Eci = {br(p['Ec'] / 1e3, 0)} MPa")
    d.tab("Materiais do solo (Material sets)", ("Camada", "gammaUnsat", "gammaSat", "E50ref (kPa)" if hs else "ERef (kPa)", "nuUR" if hs else "nu", "cRef (kPa)", "phi (°)", "psi (°)", "Rinter"),
          [(m["nome"], br(m["gamma"], 1), br(m["gamma_sat"], 1), br(m["E"], 0), br(p["hs_nu_ur"] if hs else m["nu"]), br(m["c"]), br(m["phi"], 1), br(m["psi"], 1), br(m["Rinter"])) for m in p["camadas"]])
    if any(m["psi_calc"] for m in p["camadas"]):
        d.p("Onde psi ficou em branco, foi usado ψ = φ − 30° (zero se φ ≤ 30°), como sugere Bolton (1986).")
    au = [m for m in p["camadas"] if m["c"] > m["c_ent"]]
    if au:
        d.p("Coesão aumentada para o cálculo convergir: " + "; ".join(f"{m['nome']}, de {br(m['c_ent'])} para {br(m['c'])} kPa" for m in au) + ". Isso aumenta um pouco o FS, contra a segurança.")
    d.p(f"A interface sob a base tem material próprio, com phi = {br(c['delta_base'], 1)}° e cRef = {br(max(c['a_base'], min(p['c_min'], .1)))} kPa, que são o atrito e a aderência base-solo da entrada.")
    if geo["agua"]["final"]:
        d.p("Durante a obra, a água fica no máximo na cota da base, com a escavação seca. Na fase de água final, sobe para os níveis da entrada. "
            + ("Sob a base, o nível varia em linha reta da ponta ao talão, o que dá a mesma subpressão linear do cálculo manual." if geo["agua"]["final_base"] else ""))
    if geo["cargas"]:
        d.p("A sobrecarga é informada por metro na horizontal. Nos trechos inclinados, a carga por metro de talude é qy = q·cos β.")
    if geo["fase_inicial"] != "K0 procedure":
        d.p("O terreno natural não é horizontal, então as tensões iniciais são calculadas por Gravity loading.")
    d.fig(f"Modelo completo: contorno de x = {br(x0)} a {br(x1)} m e de y = {br(yb)} a {br(yt)} m; interfaces em verde (com o solo) e roxo (base)", figuras.modelo(c, geo))
    d.fig("Vizinhança do muro, com as camadas de aterro", figuras.modelo(c, geo, perto=True))
    fs = fases_previstas(geo)
    d.h("9 Fases de cálculo e passo a passo no PLAXIS")
    res = {f["fase"]: f for f in x["fases"]} if x else {}
    ok = lambda n: "–" if n not in res else "calculada" if res[n]["resultado"] in ("1", "OK", "True") else f"não terminou (LogInfo {res[n]['LogInfo']})"
    d.tab("Fases (Staged construction)", ("Fase", "Começa em", "O que muda", "Situação"),
          [("Initial phase", "–", f"terreno natural até a cota da base; {geo['fase_inicial']}", ok("Initial phase"))] + [(a, b, t, ok(a)) for a, b, t in fs])
    for i in ([0] if geo["camadas_aterro"] > 1 else []) + [geo["camadas_aterro"] - 1]:
        d.fig(f"Situação depois da camada {i + 1} do aterro", figuras.modelo(c, geo, ate=i, perto=True))
    passos = [f"Project properties: Plane strain, 15-Noded, kN e m. Water weight = {br(c['gamma_w'], 1)} kN/m³. Contour: x de {br(x0)} a {br(x1)} m, y de {br(yb)} a {br(yt)} m.",
              f"Material sets: crie os solos da tabela, com Drainage type = Drained, e o concreto, Linear elastic, Non-porous, com gammaUnsat = {br(c['gamma_conc'], 1)} e ERef = {br(p['Ec'], 0)} kPa.",
              "Structures: desenhe o muro e as camadas de solo com Create soil polygon e atribua os materiais. O aterro é dividido em camadas.",
              "Structures: crie as interfaces nos lados do muro que tocam o solo. Na da base, Material mode = Custom, com o material da base.",
              *(["Structures: crie os Line loads sobre o terreno, com qy = −q nos trechos horizontais e qy = −q·cos β nos inclinados."] if geo["cargas"] else []),
              *(["Flow conditions: crie os níveis d'água da obra e o final (Create water level). Quando a água de trás fica mais alta que a da frente, os clusters sob a base recebem o nível inclinado em Water conditions = Custom level."] if geo["agua"]["final"] else []),
              f"Mesh: Coarseness factor = {br(p['refino'])} no muro e Element distribution = {p['malha']}.",
              "Staged construction: crie as fases da tabela, ative em cada uma só o que está na coluna O que muda, e marque Reset displacements to zero na primeira camada de aterro e nas de Safety.",
              f"Em cada fase, Numerical control parameters: Max steps = {p['max_passos']}; nas de Safety, Max steps = {p['max_passos_msf']} e Max number of steps stored = {p['passos_msf']}.",
              "Calculate. O FS é o ΣMsf (Reached values) da fase Safety. No Output, veja Incremental displacements para reconhecer o mecanismo."]
    d.p("Para repetir o modelo à mão:")
    d.eq(*[f"{i}. {t}" for i, t in enumerate(passos, 1)])
    d.h("10 Resultados do PLAXIS 2D")
    if x is None:
        d.p("Não calculado nesta memória.")
    else:
        _resultados(d, c, p, x, geo)
    d.h("11 Comparação entre o cálculo manual e o PLAXIS")
    if not x or not x["comparacao"]:
        d.p("Sem resultados do PLAXIS para comparar.")
        return
    d.p("O cálculo manual parte de um empuxo escolhido e de tensões lineares na base. O PLAXIS calcula o empuxo e a tensão na base pela rigidez do solo e do muro. "
        "Por isso os momentos podem ficar entre os do empuxo ativo e os do repouso. A excentricidade manual não conta a ajuda do solo da frente. No PLAXIS, o solo da frente e o atrito reagem já em serviço e aliviam a base e os momentos. Se esse solo puder ser retirado um dia, não conte com o alívio: ponha 0 na altura do solo da frente e calcule de novo.")
    dif = lambda q: "–" if q["plaxis"] in (None, 0) or q["manual"] is None else br(q["manual"] - q["plaxis"]) + " m" if q["nome"].startswith("Excentricidade") else br((q["manual"] / q["plaxis"] - 1) * 100, 1) + "%"
    d.tab("Cálculo manual e PLAXIS", ("Grandeza", "Manual", "PLAXIS", "Diferença"), [(q["nome"], br(q["manual"]), br(q["plaxis"]), dif(q)) for q in x["comparacao"]])


def _resultados(d, c, p, x, geo):
    for f in x["fases"]:
        if f.get("passos_refeita"):
            fim = "terminou" if f["resultado"] in ("1", "OK", "True") else "ainda assim não terminou"
            d.p(f"Com Max steps = {p['max_passos_msf']}, a fase {f['fase']} usou todos os passos e o último não atingiu a precisão (LogInfo 110). "
                f"Ela foi recalculada com mais passos e {fim} com Max steps = {f['passos_refeita']}.")
    if x["msf"]:
        pat = {True: "sim", False: "NÃO: aumente os Passos na Safety (Max steps)", None: "curva não lida"}
        d.tab("FS por redução de φ e c", ("Fase", "ΣMsf", "FS mínimo", "Curva estabilizou", "O que rompeu"),
              [(n, br(v, 3), br(p["FS_msf"]), pat[x["patamar"].get(n)], {True: "solo, longe do muro", False: "muro e solo", None: "–"}[x["local"].get(n)]) for n, v in x["msf"].items()])
        if any(x["local"].values()):
            d.p("Em " + ", ".join(n for n, v in x["local"].items() if v) + " o topo do muro parou de andar enquanto a ruptura continuou. O que rompeu foi um pedaço pequeno de solo, em geral "
                "a borda da sobrecarga sobre areia sem coesão. O ΣMsf dessa fase é o dessa ruptura local; o do muro é maior. Ele é mantido na verificação, a favor da segurança. "
                "Para ver a ruptura do muro, aumente um pouco a coesão mínima (cRef) e compare a figura do mecanismo.")
            for n, v in x["antes"].items():
                if v:
                    d.p(f"Em {n}, com o muro ainda andando, o ΣMsf chegou a {br(v)}. O valor da tabela é o do fim do cálculo, menor.")
        ate = 50 * geo["H"]                                  # mm: 5% da altura; depois disso o muro já rompeu e a curva só alonga
        cv = {n: [v for v in q if v[0] <= ate] for n, q in x["leitura"]["curvas"].items() if q and len(q) > 2}
        if cv:
            d.fig("ΣMsf × deslocamento total do topo do muro (até 5% da altura)", figuras.linhas(cv, "deslocamento (mm)", "ΣMsf"))
    ds = {n: v for n, v in x["leitura"]["deslocamentos"].items() if v}
    if ds:
        d.p("Deslocamentos contados a partir da primeira camada de aterro. ux negativo é o muro andando para a frente; uy negativo é recalque.")
        d.tab("Deslocamentos do muro por fase", ("Fase", "ux do topo (mm)", "uy do topo (mm)", "ux da base (mm)", "uy da ponta (mm)", "uy do talão (mm)", "Giro da base (°)"),
              [(n, *(br(v[a][b], 1) for a, b in (("topo", "ux"), ("topo", "uy"), ("ponta", "ux"), ("ponta", "uy"), ("talao", "uy"))), br(v["giro"], 3)) for n, v in ds.items()])
    sp = {n: v for n, v in x["leitura"]["superficie"].items() if v and len(v) > 2}
    if sp:
        d.fig("Deslocamento vertical do terreno atrás do muro", figuras.linhas(sp, "x (m)", "uy (mm)"))
    for im in x["leitura"]["imagens"]:
        arq = Path(x["pasta"]) / im["arquivo"]
        if arq.is_file():
            d.fig(im["legenda"], f'<img style="max-width:100%" alt="Tela do PLAXIS" src="data:image/png;base64,{base64.b64encode(arq.read_bytes()).decode()}">')
    if not x["casos"]:
        return
    d.p("Os esforços na parede, na ponta e no talão vêm das tensões normais e de cisalhamento lidas nas interfaces, por equilíbrio do pedaço de muro de cada lado da seção, com o peso próprio.")
    d.eq("N, V, M = Σ(σ·n + τ·t)·Δs + peso próprio do pedaço")
    d.tab("Força que não fecha no equilíbrio do muro inteiro, em relação ao peso dele", ("Situação", "Desequilíbrio"), [(n, br(e["erro_equilibrio"] * 100, 1) + "%") for n, e in x["casos"].items()])
    d.tab("Esforços característicos (por metro de muro)", ("Situação", "Seção", "M (kN·m/m)", "V (kN/m)", "N (kN/m)"),
          [(n, s["nome"], br(s["Mk"]), br(s["Vk"]), br(s["Nk"])) for n, e in x["casos"].items() for s in e["secoes"].values()])
    d.fig("Tensão normal total sob a base", figuras.base(x["casos"], geo["B"]))
    d.p(f"Dimensionamento pela NBR 6118 com o maior momento de cada seção, γf = {br(c['gamma_f'])}, do mesmo modo da seção 7. A força normal não é considerada.")
    d.tab("Armaduras com os esforços do PLAXIS", ("Seção", "Fase", "Md (kN·m/m)", "x/d", "As adotada (cm²/m)", "Face tracionada", "Vd (kN/m)", "VRd1 (kN/m)", "Situação"),
          [(s["nome"], s["caso"], br(s["Md"]), br(s["xd"], 3), br(s["As"]), s["face_tracionada"], br(s["Vd"]), br(s["VRd1"]), _sit(s["ok"])) for s in x["concreto"].values()])
