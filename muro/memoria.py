"""Memória de cálculo em HTML (formatação ABNT: preto no branco; croquis coloridos)."""
from __future__ import annotations

import base64
import math
from html import escape
from pathlib import Path

from . import croqui, formas
from .caso import CAMPOS, FRENTE, SEM_AGUA
from .croqui import br

CSS = """@page{size:A4;margin:3cm 2cm 2cm 3cm}body{font:12pt/1.5 Arial,sans-serif;color:#000;background:#fff;max-width:17cm;margin:2cm auto;text-align:justify}
h1{font-size:14pt;text-align:center;text-transform:uppercase}h2{font-size:12pt;text-transform:uppercase;margin-top:1.6em}h3{font-size:12pt}
table{border-collapse:collapse;width:100%;font-size:10pt;line-height:1.3;border-top:1.5px solid;border-bottom:1.5px solid}th{border-bottom:1px solid}td,th{padding:3px 6px;text-align:left}
.leg{font-size:10pt;text-align:center;margin:.8em 0 .2em}.eq{margin:.5em 0 .5em 1cm;text-align:left}figure{margin:1em 0;text-align:center;break-inside:avoid}tr{break-inside:avoid}
@media print{body{margin:0;max-width:none}}@media screen and (max-width:700px){body{margin:1em}}"""
NOMES = {"tombamento": "Tombamento (overturning)", "deslizamento": "Deslizamento (slip)", "base": "Capacidade de carga (bearing capacity)"}


class Doc:
    def __init__(self):
        self.o, self.nt, self.nf = [], 0, 0

    def h(self, s, n=2):
        self.o.append(f"<h{n}>{escape(s)}</h{n}>")

    def p(self, s):
        self.o.append(f"<p>{escape(s)}</p>")

    def eq(self, *ls):
        self.o.append('<div class="eq">' + "<br>".join(escape(s) for s in ls) + "</div>")

    def tab(self, titulo, cab, linhas):
        self.nt += 1
        self.o.append(f'<div class="leg">Tabela {self.nt} – {escape(titulo)}</div><table><tr>' + "".join(f"<th>{escape(x)}</th>" for x in cab) + "</tr>"
                      + "".join("<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in l) + "</tr>" for l in linhas) + "</table>")

    def fig(self, titulo, svg):
        self.nf += 1
        self.o.append(f'<figure>{svg}<div class="leg">Figura {self.nf} – {escape(titulo)}</div></figure>')


def _sit(ok):
    return "atende" if ok else "NÃO ATENDE"


def html(c, r, geo5=None, px=None, estudo=None):
    """px: {"p": entrada do PLAXIS, "x": resultado ou None}. Com px, a memória é a do programa do PLAXIS."""
    from .plaxis import entrada as EP
    CAMPOS, FRENTE = (EP.CAMPOS_PX, EP.FRENTE_PX) if px else (globals()["CAMPOS"], globals()["FRENTE"])
    NOMES = {k: v.split(" (")[0] if px else v for k, v in globals()["NOMES"].items()}
    ing = lambda s: "" if px else f" ({s})"
    d, e, H, B = Doc(), r["empuxos"], c["geo"]["zd"], c["geo"]["B"]
    na = lambda z: "sem água" if z >= SEM_AGUA else f"{br(z)} m"
    d.o.append(f"<h1>Memória de cálculo<br>{escape(c['nome'])}</h1>")
    d.h("1 Resultado")
    d.p("Muro de arrimo de flexão em concreto armado, verificado por metro de comprimento. "
        + ("Todas as verificações do cálculo manual atendem." if r["ok_geral"] else "Há verificação do cálculo manual que não atende; ver as tabelas."))
    if px:
        from .plaxis import memoria as MP
        MP.resumo(d, c, px)
    lim = {"tombamento": c["FS_tomb"], "deslizamento": c["FS_desl"], "base": c["FS_base"]}
    d.tab("Quadro de verificações do cálculo manual" if px else "Quadro de verificações", ("Verificação", "FS", "FS mínimo", "Situação"),
          [(NOMES[k], br(v), br(lim[k]), _sit(r["ok"][k])) for k, v in r["FS"].items()])
    d.h("2 Dados de entrada")
    un = lambda k: "" if CAMPOS[k][1] == "-" else " " + CAMPOS[k][1]
    fm, ft = formas.MUROS[c["forma"]], formas.TERRENOS[c["terreno_tipo"]]
    ln = lambda cp, v: [(cp[k][0], (f"{x:g}".replace(".", ",") + (" m" if cp[k][1] == "m" else "")) if k != "pontos" else x, cp[k][2]) for k, x in v.items()]
    d.tab(f"Muro{ing('Geometry')}: forma {c['forma']}, {fm[0]}", ("Campo", "Valor", "Significado"), ln(formas.CAMPOS, c["muro"]))
    d.tab(f"Terreno{ing('Terrain')}: forma {c['terreno_tipo']}, {ft[0]}", ("Campo", "Valor", "Significado"),
          [("Profundidade do terreno" if px else "Depth of terrain below top of wall", br(c["terreno_h"]) + " m", "profundidade do terreno abaixo do topo do muro")] + [(a, b, s.replace(", como na tabela do GEO5", "") if px else s) for a, b, s in ln(formas.CAMPOS_T, c["terreno"])])
    d.tab("Ações, resistências e materiais", ("Dado", "Valor", "Significado"),
          [(CAMPOS[k][0], f"{c[k]:g}".replace(".", ",") + un(k), CAMPOS[k][2]) for k in CAMPOS]
          + [("NA atrás do muro", na(c["zw"]), "profundidade a partir do topo"), ("NA na frente do muro", na(c["zwf"]), "profundidade a partir do topo"),
             ("Resistência na frente" + ing("FF resistance"), FRENTE[c["ff_tipo"]] + ("" if c["ff_tipo"] == "nao" else f"; h = {br(c['hf'])} m; {c['camadas'][c['ff_solo']]['nome']}"), "terra à frente da sapata"),
             ("Capacidade de carga última R", "calculada (seção 6)" if c["R_base"] is None else br(c["R_base"], 1) + " kPa", "valor último, sem dividir pelo FS"),
             ("Empuxo no dimensionamento da parede", c["empuxo_parede"], "escolhido na entrada")])
    d.tab("Solos", ("Camada", "Esp. (m)", "γ (kN/m³)", "γsat (kN/m³)", "φ (°)", "c (kPa)", "Ka", "K0"),
          [(m["nome"], br(m["espessura"]), br(m["gamma"], 1), br(m["gamma_sat"], 1), br(m["phi"], 1), br(m["c"], 1), "–" if r["quebrado"] or k["Ka"] is None else br(k["Ka"], 3), br(k["K0"], 3))
           for m, k in zip(c["camadas"], r["coef"])])
    d.fig("Seção do muro, camadas e empuxos (em escala)", croqui.secao(c, r))
    d.fig("Vista tridimensional do muro e do terreno", croqui.vista3d(c))
    d.h("3 Empuxos")
    d.p("O empuxo ativo age no plano vertical que passa pelo fim do talão. A terra sobre o talão "
        "trabalha com o muro. Onde a coesão daria tração, a tensão é tomada igual a zero.")
    if r["quebrado"]:
        d.p("O terreno atrás do muro é quebrado. O empuxo é o da maior cunha plana sobre o terreno real, testada em todas as inclinações θ, "
            f"com o φ e o c da camada de cada profundidade. A força age inclinada de δ = {br(r['beta'], 1)}°, a maior inclinação média do terreno "
            "entre uma e duas alturas do plano para trás. Também é testado o plano inclinado de 45° + φ/2 que sobe do talão para o lado do muro, "
            "com atrito φ nele e a terra entre os dois planos presa ao muro. Vale o maior empuxo. A tensão média de cada trecho é a variação do empuxo dividida pela altura do trecho.")
        d.eq("P(z) = máx [W·sen(θ − φ) − c·L·cos φ] / cos(θ − φ − δ)", "σ'a = ΔP/Δz ≥ 0", "u = γw·(z − zw)")
        if any(v["F"] < 0 for v in r["verticais"]):
            d.p("Com o terreno descendo atrás do muro, o equilíbrio da terra entre os dois planos dá um empuxo que puxa o plano vertical para cima. "
                "Essa parcela entra com sinal negativo nas forças verticais.")
        d.p("Se a parede é dimensionada em repouso, a tensão ativa da cunha sem coesão é multiplicada por K0/Ka, com K0 = (1 − sen φ)·(1 + sen β) e Ka de Rankine para o mesmo β.")
    else:
        d.eq("Ka = cos β·[cos β − √(cos²β − cos²φ)] / [cos β + √(cos²β − cos²φ)]" if r["beta"] > 1e-6 else "Ka = tan²(45° − φ/2)", "σ'v = q + Σγ·Δz − u", "σ'a = Ka·σ'v − 2c·√Ka ≥ 0", "u = γw·(z − zw)")
    d.tab("Tensões do empuxo ativo por trecho", ("De z (m)", "σ'a (kPa)", "Até z (m)", "σ'a (kPa)", "Força (kN/m)"),
          [(br(a), br(sa), br(b), br(sb), br((sa + sb) / 2 * (b - a))) for a, sa, b, sb in r["diagramas"]["ativo"]])
    nomes = {"ativo": "Empuxo ativo", "agua": "Água atrás", "agua_frente": "Água na frente", "frente": "Solo na frente"}
    d.tab("Resultantes horizontais", ("Ação", "Força (kN/m)", "Altura sobre a base (m)", "Momento (kN·m/m)"),
          [(nomes[k], br(v["F"]), br(v["y"]), br(v["M"])) for k, v in e.items() if v["F"] > 0])
    d.h("4 Forças verticais")
    d.tab("Pesos e braços em relação à ponta da base", ("Parcela", "Força (kN/m)", "Braço (m)", "Momento (kN·m/m)"),
          [(v["nome"], br(v["F"]), br(v["x"], 3), br(v["M"])) for v in r["verticais"] if v["F"]])
    d.h("5 Tombamento, deslizamento e tensões na base")
    if len(r["combinacoes"]) == 2:
        d.p("São duas situações: a sobrecarga só atrás do talão, que empurra sem ajudar no peso, e a sobrecarga em todo o terreno. Vale o menor FS.")
    for cb in r["combinacoes"]:
        if len(r["combinacoes"]) == 2:
            d.h("Sobrecarga em todo o terreno" if cb["com_q"] else "Sobrecarga só atrás do talão", 3)
        inc = abs(cb["alfa"]) > 1e-9
        L = cb["L"]
        eqs = [f"V = ΣV − U = {br(cb['W'])} − {br(cb['U'])} = {br(cb['V'])} kN/m   (U = subpressão)",
               f"FS tombamento = M_res / M_tomb = {br(cb['M_res'])} / {br(cb['M_tomb'])} = {br(cb.get('FS_vertical', cb['FS'])['tombamento'])}"]
        if inc:
            eqs += [f"H = {br(cb['Hs'])} kN/m; a base vai da ponta ao fundo no fim do talão, com α = {br(cb['alfa'], 1)}° e L = {br(L)} m",
                    f"N = V·cos α + H·sen α = {br(cb['N'])} kN/m;  T = H·cos α − V·sen α = {br(cb['T'])} kN/m"]
        else:
            eqs += [f"N = V = {br(cb['N'])} kN/m;  T = H = {br(cb['T'])} kN/m"]
        hz, plano_h = cb["horizontal"], []
        if hz:
            plano_h = ["O FS acima é o do plano inclinado até o fundo do dente. No plano horizontal da base, com o solo da frente até o fundo do dente:",
                       f"FS = (V·tan δ + a·B' + S_frente) / H = {br(hz['H_res'])} / {br(hz['T'])} = {br(hz['FS'])}",
                       f"FS deslizamento, o menor dos dois = {br(cb.get('FS_vertical', cb['FS'])['deslizamento'])}"]
        eqs += [f"H_res = N·tan δ + a·B' + S_frente = {br(cb['R_atrito'])} + {br(cb['R_adesao'])} + {br(cb['R_frente'])} = {br(cb['H_res'])} kN/m",
                f"FS deslizamento = H_res / T = {br(cb['H_res'])} / {br(max(cb['T'], 0))} = {br(cb['FS_plano_base'])}",
                *plano_h,
                f"e = {br(cb['e'], 3)} m;  |e|/B = {br(abs(cb['e']) / L, 3)}" + ("" if px else "   (GEO5, configuração Brasil: até 0,333)"),
                f"σ = N / (B − 2|e|) = {br(cb['sigma'], 1)} kPa;  FS da base = R / σ = {br(cb['R'], 1)} / {br(cb['sigma'], 1)} = {br(cb['FS']['base'])}"]
        d.eq(*eqs)
        d.fig("Tensões de contato na base", croqui.tensoes(c, cb))
    pi, fv = r["combinacoes"][-1]["plano"], r["combinacoes"][-1]["FS_vertical"]
    d.h("Segundo método: plano inclinado que sobe do talão", 3)
    d.p("O tombamento e o deslizamento, com a sobrecarga em todo o terreno, são refeitos por outro caminho. A terra que trabalha com o muro vai só até um plano "
        "que sobe do fim do talão para o lado da parede, e o empuxo de Coulomb age nesse plano com atrito φ. O ângulo do plano usa a inclinação da reta que vai do terreno "
        "junto ao muro até o ponto em que o raio a 45° + φ/2, saindo do talão para trás, encontra o terreno.")
    d.tab("Pressões no plano inclinado", ("Do z (m)", "Ao z (m)", "p no topo (kPa)", "p no pé (kPa)", "Parcela horizontal (kN/m)", "Parcela vertical (kN/m)"),
          [tuple(br(t[k]) for k in ("z0", "z1", "p0", "p1", "Fx", "Fz")) for t in pi["linhas"]])
    d.eq(f"Terra entre a parede e o plano = {br(pi['peso'])} kN/m;  empuxo = {br(pi['E'])} (horizontal) e {br(pi['Ev'])} (vertical) kN/m",
         f"N = {br(pi['N'])} kN/m;  T = {br(max(pi['T'], 0))} kN/m",
         f"FS tombamento = {br(pi['M_res'])} / {br(pi['M_tomb'])} = {br(pi['FS']['tombamento'])}",
         f"FS deslizamento = {br(pi['H_res'])} / {br(max(pi['T'], 0))} = {br(pi['FS']['deslizamento'])}")
    d.p(f"Vale o menor de cada um. Tombamento: {br(fv['tombamento'])} no plano vertical e {br(pi['FS']['tombamento'])} no inclinado. "
        f"Deslizamento: {br(fv['deslizamento'])} e {br(pi['FS']['deslizamento'])}.")
    d.h("6 Capacidade de carga da fundação")
    if c["R_base"] is not None:
        d.p(f"R = {br(c['R_base'], 1)} kPa foi informado na entrada.")
    else:
        d.p("Sapata corrida pela expressão de Vesić, com inclinação da carga e largura efetiva B' = B − 2|e|.")
        inc_f = any(cb["capacidade"].get("bq", 1.0) < 1 - 1e-9 for cb in r["combinacoes"])
        d.eq("R = c·Nc·ic·bc + q0·Nq·iq·bq + ½·γ·B'·Nγ·iγ·bγ, com bq = bγ = (1 − α·tan φ)² e bc = bq − (1 − bq)/(Nc·tan φ) (fundo inclinado de α; Vesić, 1975)"
             if inc_f else "R = c·Nc·ic + q0·Nq·iq + ½·γ·B'·Nγ·iγ")
        for cb in r["combinacoes"]:
            k = cb["capacidade"]
            if "Nc" in k:
                d.eq(f"{k['solo']}: φ = {br(k['phi'], 1)}°, c = {br(k['c'], 1)} kPa, γ = {br(k['gamma'], 1)} kN/m³, q0 = {br(k['q0'], 1)} kPa, B' = {br(k['Bl'])} m",
                     f"Nc = {br(k['Nc'])}; Nq = {br(k['Nq'])}; Nγ = {br(k['Ng'])}; ic = {br(k['ic'], 3)}; iq = {br(k['iq'], 3)}; iγ = {br(k['ig'], 3)}"
                     + (f"; bq = bγ = {br(k['bq'], 3)}; bc = {br(k['bc'], 3)}" if inc_f else ""), f"R = {br(k['R'], 1)} kPa")
    d.h("7 Dimensionamento do concreto (NBR 6118)")
    d.p(f"Os esforços são calculados na face de cada engaste. A parede recebe o empuxo {'em repouso' if c['empuxo_parede'] == 'repouso' else 'ativo'} e a água. "
        "A ponta e o talão recebem a tensão de contato menos o peso próprio e a carga de cima.")
    d.p("O nó tem de ficar em equilíbrio: o momento da parede é a soma dos momentos da ponta e do talão. Se a parede tem mais, os dois são aumentados "
        "em proporção até a soma fechar; se tem menos, a parede recebe a soma. A conta é feita com o empuxo no plano vertical e no plano inclinado do talão, "
        "e cada seção fica com o maior momento. Se a resultante cai do lado do talão, a ponta é calculada com a tensão média da base, sem o alívio.")
    d.eq("Md = γf·Mk", "As = Md / [fyd·(d − 0,4x)], com x/d ≤ 0,45", "As mín: momento 0,8·W0·fctk,sup e taxa mínima de 0,15%", "VRd1 = 0,25·fctd·k·(1,2 + 40ρ)·b·d, com k = 1,6 − d ≥ 1")
    S = r["concreto"]
    d.tab("Flexão", ("Seção", "Md (kN·m/m)", "d (m)", "x/d", "As calc. (cm²/m)", "As mín. (cm²/m)", "As adotada (cm²/m)", "Face tracionada", "Situação"),
          [(s["nome"], br(s["Md"]), br(s["d"], 3), br(s["xd"], 3), br(s["As_calc"]), br(s["As_min"]), br(s["As"]), s["face_tracionada"], _sit(s["ok_flexao"])) for k, s in S.items()])
    ab = math.pi * (c["phi_barra"] / 10) ** 2 / 4
    d.tab("Cortante sem estribo e espaçamento da barra escolhida", ("Seção", "Vd (kN/m)", "VRd1 (kN/m)", "Situação", f"Espaçamento de φ{c['phi_barra']:g} mm".replace(".", ",")),
          [(s["nome"], br(s["Vd"]), br(s["VRd1"]), _sit(s["ok_cortante"]), f"{math.floor(ab / s['As'] * 100)} cm" if s["As"] else "–") for k, s in S.items()])
    d.p("O espaçamento é o que cobre a área necessária. O limite máximo de espaçamento, as ancoragens, a armadura secundária, a fissuração, o dente e a estabilidade global não são verificados aqui.")
    d.fig("Posição das armaduras principais", croqui.armaduras(c, r))
    if px:
        MP.secoes(d, c, r, px)
    else:
        d.h("8 Conferência no GEO5 2024 (Cantilever Wall)")
    if px:
        pass
    elif geo5 is None:
        d.p("Não executada nesta memória, que contém só o cálculo manual.")
    else:
        d.p(f"Os mesmos dados foram levados ao GEO5, com a configuração Brasil. A capacidade de carga usada lá foi R = {br(geo5['R'], 1)} kPa, a do cálculo manual. "
            "A comparação é com a situação de sobrecarga em todo o terreno. O GEO5 desconta do empuxo a resistência do solo da frente; o cálculo manual "
            "a soma ao lado resistente. Empuxo, força normal, momentos e os dois FS da tabela são os do plano inclinado, o mesmo método do GEO5; "
            "excentricidade e tensão na base são as do plano vertical, e o concreto usa o maior momento entre os dois planos. Os momentos da tabela são característicos, porque o GEO5 não os majora com a configuração Brasil.")
        if c["zw"] < c["geo"]["zd"]:
            d.p("Com água atrás do muro, o GEO5 usa o peso submerso da terra sobre o talão e ainda desconta a subpressão, sem somar o peso da água "
                "que fica sobre o talão. O cálculo manual usa o peso saturado e desconta toda a subpressão. Por isso a força normal e os FS do GEO5 saem menores, e o momento no talão, maior.")
        if c["forma"] == 16:
            d.p("Nesta forma o GEO5 não verifica o talão e atribui à ponta todo o momento da parede. O cálculo manual reparte o momento entre a ponta e o talão, "
                "e por isso as duas não entram na tabela.")
        if r["quebrado"]:
            d.p("Com terreno quebrado, a tensão na base, a excentricidade e o concreto do cálculo manual usam o maior empuxo entre o plano vertical e o inclinado, "
                "e podem sair mais desfavoráveis que os do GEO5.")
        if r["combinacoes"][-1].get("plano_dente"):
            p5 = r["combinacoes"][-1]["plano_dente"]["FS"]["deslizamento"]
            d.p(f"Com o dente no fim do talão, o GEO5 verifica o deslizamento só no plano inclinado que vai da ponta ao fundo do dente. A tabela compara esse mesmo plano, em que o cálculo manual dá {br(p5)}. "
                f"O cálculo manual também verifica o plano horizontal da base e adota o menor FS, que neste caso é {br(r['FS']['deslizamento'])}.")
        if c["forma"] in (5, 6):
            d.p("No muro com console, o GEO5 aplica o empuxo deslocado do comprimento v3 para a frente do plano da cunha. Por isso o momento resistente dele sai menor.")
        d.tab("Cálculo manual e GEO5", ("Grandeza", "Manual", "GEO5", "Diferença"),
              [(x["nome"], br(x["manual"]), br(x["geo5"]), br((x["manual"] / x["geo5"] - 1) * 100, 1) + "%" if x["geo5"] else "–") for x in geo5["comparacao"]])
        arm = [k for k, s in geo5["concreto"].items() if k in r["concreto"] and s.get("barras") and s.get("MRd")]
        if arm:
            d.tab("Barras levadas ao GEO5 e momento resistente", ("Seção", "Barras por metro", "Cobrimento (mm)", "MRd no GEO5 (kN·m/m)", "Md do cálculo manual (kN·m/m)", "Situação"),
                  [(r["concreto"][k]["nome"], f"{geo5['concreto'][k]['barras'][0]:g} φ {geo5['concreto'][k]['barras'][1]:g} mm".replace(".", ","), br(geo5["concreto"][k]["barras"][2], 0),
                    br(geo5["concreto"][k]["MRd"]), br(abs(r["concreto"][k]["Md"])), _sit(geo5["concreto"][k]["MRd"] >= abs(r["concreto"][k]["Md"]))) for k in arm])
        d.tab("Forças lidas no relatório do GEO5", ("Ação", "Horizontal (kN/m)", "z (m)", "Vertical (kN/m)", "x (m)"),
              [(f["nome"], br(f["Fx"]), br(f["z"]), br(f["Fz"]), br(f["x"])) for f in geo5["forcas"]])
        for arq in [Path(geo5["pasta"]) / geo5["fotos"]["verificacao"]] if geo5["fotos"].get("verificacao") else []:
            img = base64.b64encode(arq.read_bytes()).decode()
            d.fig("Tela Verification do Cantilever Wall com o caso calculado", f'<img style="max-width:100%" alt="Tela do GEO5" src="data:image/png;base64,{img}">')
    d.h(f"{9 if not px else MP.ULTIMA} Referências")
    for s in (*(MP.REFS if px else ()), "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. NBR 6118: projeto de estruturas de concreto. Rio de Janeiro, 2023.",
              "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. NBR 11682: estabilidade de encostas. Rio de Janeiro, 2009.",
              "VESIĆ, A. S. Analysis of ultimate loads of shallow foundations. Journal of the Soil Mechanics and Foundations Division, ASCE, 1973."):
        d.p(s)
    if estudo:
        from . import otimizador
        otimizador.memoria(d, c, estudo)
    return f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Memória – {escape(c["nome"])}</title><style>{CSS}</style><body>{"".join(d.o)}</body></html>'
