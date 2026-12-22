"""Memória de cálculo em HTML (formatação ABNT: preto no branco; croquis coloridos)."""
from __future__ import annotations

import math
from html import escape

from . import croqui
from .caso import CAMPOS, SEM_AGUA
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


def html(c, r, geo5=None):
    d, e, H, B = Doc(), r["empuxos"], c["H"], c["B"]
    na = lambda z: "sem água" if z >= SEM_AGUA else f"{br(z)} m"
    d.o.append(f"<h1>Memória de cálculo<br>{escape(c['nome'])}</h1>")
    d.h("1 Resultado")
    d.p("Muro de arrimo de flexão em concreto armado, verificado por metro de comprimento. "
        + ("Todas as verificações do cálculo manual atendem." if r["ok_geral"] else "Há verificação que não atende; ver as tabelas."))
    lim = {"tombamento": c["FS_tomb"], "deslizamento": c["FS_desl"], "base": c["FS_base"]}
    d.tab("Quadro de verificações", ("Verificação", "FS", "FS mínimo", "Situação"),
          [(NOMES[k], br(v), br(lim[k]), _sit(r["ok"][k])) for k, v in r["FS"].items()])
    d.h("2 Dados de entrada")
    un = lambda k: "" if CAMPOS[k][1] == "-" else " " + CAMPOS[k][1]
    d.tab("Geometria, ações e materiais", ("Dado", "Valor", "Significado"),
          [(CAMPOS[k][0], f"{c[k]:g}".replace(".", ",") + un(k), CAMPOS[k][2]) for k in CAMPOS]
          + [("NA atrás do muro", na(c["zw"]), "profundidade a partir do topo"), ("NA na frente do muro", na(c["zwf"]), "profundidade a partir do topo"),
             ("Capacidade de carga última R", "calculada (seção 6)" if c["R_base"] is None else br(c["R_base"], 1) + " kPa", "valor último, sem dividir pelo FS"),
             ("Empuxo no dimensionamento da parede", c["empuxo_parede"], "escolhido na entrada")])
    d.tab("Solos", ("Camada", "Esp. (m)", "γ (kN/m³)", "γsat (kN/m³)", "φ (°)", "c (kPa)", "Ka", "K0"),
          [(m["nome"], br(m["espessura"]), br(m["gamma"], 1), br(m["gamma_sat"], 1), br(m["phi"], 1), br(m["c"], 1), br(k["Ka"], 3), br(k["K0"], 3))
           for m, k in zip(c["camadas"], r["coef"])])
    d.fig("Seção do muro, camadas e empuxos (em escala)", croqui.secao(c, r))
    d.h("3 Empuxos")
    d.p("O empuxo ativo é o de Rankine, com terreno horizontal, no plano vertical que passa pelo fim do talão. A terra sobre o talão "
        "trabalha com o muro. Onde a coesão daria tração, a tensão é tomada igual a zero.")
    d.eq("Ka = tan²(45° − φ/2)", "σ'v = q + Σγ·Δz − u", "σ'a = Ka·σ'v − 2c·√Ka ≥ 0", "u = γw·(z − zw)")
    d.tab("Tensões do empuxo ativo por trecho", ("De z (m)", "σ'a (kPa)", "Até z (m)", "σ'a (kPa)", "Força (kN/m)"),
          [(br(a), br(sa), br(b), br(sb), br((sa + sb) / 2 * (b - a))) for a, sa, b, sb in r["diagramas"]["ativo"]])
    nomes = {"ativo": "Empuxo ativo", "agua": "Água atrás", "agua_frente": "Água na frente", "passivo": "Passivo na frente (fração adotada)"}
    d.tab("Resultantes horizontais", ("Ação", "Força (kN/m)", "Altura sobre a base (m)", "Momento (kN·m/m)"),
          [(nomes[k], br(v["F"]), br(v["y"]), br(v["M"])) for k, v in e.items() if v["F"] > 0])
    d.h("4 Forças verticais")
    d.tab("Pesos e braços em relação à ponta da base", ("Parcela", "Força (kN/m)", "Braço (m)", "Momento (kN·m/m)"),
          [(v["nome"], br(v["F"]), br(v["x"], 3), br(v["M"])) for v in r["verticais"] if v["F"] > 0])
    d.h("5 Tombamento, deslizamento e tensões na base")
    if len(r["combinacoes"]) == 2:
        d.p("São duas situações: a sobrecarga só atrás do talão, que empurra sem ajudar no peso, e a sobrecarga em todo o terreno. Vale o menor FS.")
    for cb in r["combinacoes"]:
        if len(r["combinacoes"]) == 2:
            d.h("Sobrecarga em todo o terreno" if cb["com_q"] else "Sobrecarga só atrás do talão", 3)
        d.eq(f"N = ΣV − U = {br(cb['W'])} − {br(cb['U'])} = {br(cb['N'])} kN/m   (U = subpressão)",
             f"FS tombamento = M_res / M_tomb = {br(cb['M_res'])} / {br(cb['M_tomb'])} = {br(cb['FS']['tombamento'])}",
             f"H_res = N·tan δ + a·B' + Ep = {br(cb['R_atrito'])} + {br(cb['R_adesao'])} + {br(e['passivo']['F'])} = {br(cb['H_res'])} kN/m",
             f"FS deslizamento = H_res / H_at = {br(cb['H_res'])} / {br(cb['H_at'])} = {br(cb['FS']['deslizamento'])}",
             f"e = B/2 − ΣM/N = {br(cb['e'], 3)} m   (B/6 = {br(B / 6, 3)} m)", f"σ = N / (B − 2|e|) = {br(cb['sigma'], 1)} kPa",
             f"FS da base = R / σ = {br(cb['R'], 1)} / {br(cb['sigma'], 1)} = {br(cb['FS']['base'])}")
        d.fig("Tensões de contato na base", croqui.tensoes(c, cb))
    d.h("6 Capacidade de carga da fundação")
    if c["R_base"] is not None:
        d.p(f"R = {br(c['R_base'], 1)} kPa foi informado na entrada.")
    else:
        d.p("Sapata corrida pela expressão de Vesić, com inclinação da carga e largura efetiva B' = B − 2|e|.")
        d.eq("R = c·Nc·ic + q0·Nq·iq + ½·γ·B'·Nγ·iγ")
        for cb in r["combinacoes"]:
            k = cb["capacidade"]
            if "Nc" in k:
                d.eq(f"{k['solo']}: φ = {br(k['phi'], 1)}°, c = {br(k['c'], 1)} kPa, γ = {br(k['gamma'], 1)} kN/m³, q0 = {br(k['q0'], 1)} kPa, B' = {br(k['Bl'])} m",
                     f"Nc = {br(k['Nc'])}; Nq = {br(k['Nq'])}; Nγ = {br(k['Ng'])}; ic = {br(k['ic'], 3)}; iq = {br(k['iq'], 3)}; iγ = {br(k['ig'], 3)}", f"R = {br(k['R'], 1)} kPa")
    d.h("7 Dimensionamento do concreto (NBR 6118)")
    d.p(f"Os esforços são calculados na face de cada engaste. A parede recebe o empuxo {'em repouso' if c['empuxo_parede'] == 'repouso' else 'ativo'} e a água. "
        "A ponta e o talão recebem a tensão de contato menos o peso próprio e a carga de cima.")
    d.eq("Md = γf·Mk", "As = Md / [fyd·(d − 0,4x)], com x/d ≤ 0,45", "As mín: momento 0,8·W0·fctk,sup e taxa mínima de 0,15%", "VRd1 = 0,25·fctd·k·(1,2 + 40ρ)·b·d, com k = 1,6 − d ≥ 1")
    pt = {"parede": "Parede", "ponta": "Ponta", "talao": "Talão"}
    S = r["concreto"]
    d.tab("Flexão", ("Seção", "Md (kN·m/m)", "d (m)", "x/d", "As calc. (cm²/m)", "As mín. (cm²/m)", "As adotada (cm²/m)", "Face tracionada", "Situação"),
          [(pt[k], br(s["Md"]), br(s["d"], 3), br(s["xd"], 3), br(s["As_calc"]), br(s["As_min"]), br(s["As"]), s["face_tracionada"], _sit(s["ok_flexao"])) for k, s in S.items()])
    ab = math.pi * (c["phi_barra"] / 10) ** 2 / 4
    d.tab("Cortante sem estribo e espaçamento da barra escolhida", ("Seção", "Vd (kN/m)", "VRd1 (kN/m)", "Situação", f"Espaçamento de φ{c['phi_barra']:g} mm".replace(".", ",")),
          [(pt[k], br(s["Vd"]), br(s["VRd1"]), _sit(s["ok_cortante"]), f"{math.floor(ab / s['As'] * 100)} cm" if s["As"] else "–") for k, s in S.items()])
    d.p("O espaçamento é o que cobre a área necessária. O limite máximo de espaçamento, as ancoragens, a armadura secundária e a fissuração não são verificados aqui.")
    d.fig("Posição das armaduras principais", croqui.armaduras(c, r))
    d.h("8 Conferência no GEO5 2024 (Cantilever Wall)")
    if geo5 is None:
        d.p("Não executada nesta memória, que contém só o cálculo manual.")
    d.h("9 Referências")
    for s in ("ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. NBR 6118: projeto de estruturas de concreto. Rio de Janeiro, 2023.",
              "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. NBR 11682: estabilidade de encostas. Rio de Janeiro, 2009.",
              "VESIĆ, A. S. Analysis of ultimate loads of shallow foundations. Journal of the Soil Mechanics and Foundations Division, ASCE, 1973."):
        d.p(s)
    return f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Memória – {escape(c["nome"])}</title><style>{CSS}</style><body>{"".join(d.o)}</body></html>'
