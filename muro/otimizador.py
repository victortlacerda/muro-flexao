"""Otimizador (opcional): varre as medidas do muro e da sapata nas faixas do usuário e compara as opções que atendem.

Módulo separado: o resto do app não depende dele. Usa o mesmo cálculo manual do app, sem abrir outro programa.
A menor consumo não é tratada como a melhor. São calculadas quatro opções, sem peso nem nota escolhidos à mão:

* folga de uma verificação = (resistência ou FS obtido) / (valor exigido) − 1;
* folga do muro = a menor entre todas as verificações;
* econômica: menor consumo; conservadora: maior folga do muro;
* equilibrada: na curva consumo × folga, entre as duas, o ponto mais afastado da reta que as liga. Antes dele a folga sobe
  mais depressa que o consumo; depois dele, mais devagar;
* menor base: a sapata mais curta.
"""
from __future__ import annotations

import itertools
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor

from . import formas as F
from .calculo import area, calcular
from .caso import ErroCaso, _f, _vazio, normalizar

MAX_COMB = 100_000
ACO = 7850.0                                                 # kg/m³
FIXOS = ("h",)                                               # a altura vem do desnível a conter
PRECOS = {"concreto": "Concreto (R$/m³)", "aco": "Aço (R$/kg)", "forma": "Forma (R$/m²)"}
NOMES = {"tombamento": "Tombamento", "deslizamento": "Deslizamento", "base": "Capacidade de carga",
         "ductilidade": "Ductilidade (x/d ≤ 0,45)", "cortante": "Cortante sem estribo"}


class Parado(Exception):
    pass


def campos(forma):
    return [k for k in F.MUROS[forma][1] if k not in FIXOS]


def formas_testadas(forma, dente):
    """dente: 'como' = só a forma escolhida; 'comparar' = ela e o par com ou sem dente (formas 1 a 14)."""
    par = forma + 1 if forma % 2 else forma - 1
    return [forma, par] if dente == "comparar" and forma < 15 else [forma]


def faixa(o, k):
    """Valores de mínimo a máximo, com o passo dado; o máximo entra sempre. None se a medida não varia."""
    rot = f"Otimizador, {F.CAMPOS[k][0]}"
    v = o.get(k) or {}
    if all(_vazio(v.get(x)) for x in ("min", "max", "passo")):
        return None
    a, b = _f(v, "min", f"{rot}, mínimo"), _f(v, "max", f"{rot}, máximo")
    p = _f(v, "passo", f"{rot}, passo") if b > a else 0.0
    if a < 0 or b < a or (b > a and p <= 0):
        raise ErroCaso(f"{rot}: o mínimo não pode passar do máximo, e o passo tem de ser maior que zero")
    if b > a and (b - a) / p > MAX_COMB:
        raise ErroCaso(f"{rot}: passo pequeno demais para a faixa")
    vs = [round(a + i * p, 6) for i in range(int((b - a) / p + 1e-9) + 1)] if b > a else [a]
    return vs if b - vs[-1] < 1e-6 else vs + [b]


def preparar(d):
    """Confere os pedidos do otimizador e devolve (caso base normalizado, opções, lista de combinações)."""
    o = d.get("otimizador") or {}
    c = normalizar({**d, "otimizador": None})
    op = {"folga_min": 0.0 if _vazio(o.get("folga_min")) else _f(o, "folga_min", "Otimizador, folga mínima") / 100,
          "B_max": None if _vazio(o.get("B_max")) else _f(o, "B_max", "Otimizador, largura máxima da base"),
          "nucleo": bool(o.get("nucleo"))}
    pr = o.get("precos") or {}
    vazios = [_vazio(pr.get(k)) for k in PRECOS]
    if any(vazios) and not all(vazios):
        raise ErroCaso("Otimizador: preencha os três preços ou deixe os três em branco")
    op["precos"] = None if all(vazios) else {k: _f(pr, k, f"Otimizador, {rot}") for k, rot in PRECOS.items()}
    if op["folga_min"] < 0 or (op["B_max"] is not None and op["B_max"] <= 0) or (op["precos"] and (min(op["precos"].values()) < 0 or not any(op["precos"].values()))):
        raise ErroCaso("Otimizador: folga, largura e preços não podem ser negativos, e a largura e pelo menos um preço têm de ser maiores que zero")
    lista, faixas, n = [], {}, 0
    for forma in formas_testadas(c["forma"], o.get("dente")):
        eixos = []
        for k in F.MUROS[forma][1]:
            fx = faixa(o.get("faixas") or {}, k) if k not in FIXOS else None
            if fx is None:
                if k not in c["muro"]:
                    raise ErroCaso(f"Otimizador: para testar com dente, informe a faixa de {F.CAMPOS[k][0]} (mínimo igual ao máximo deixa a medida fixa)")
                fx = [c["muro"][k]]
            else:
                faixas[k] = [fx[0], fx[-1], len(fx)]
            eixos.append((k, fx))
        n += math.prod(len(v) for _, v in eixos)
        if n > MAX_COMB:
            raise ErroCaso(f"Otimizador: são {n} combinações ou mais, e o limite é {MAX_COMB}. Aumente os passos ou fixe alguma medida")
        lista.append((forma, eixos))
    if n < 2:
        raise ErroCaso("Otimizador: informe a faixa de pelo menos uma medida")
    op["faixas"] = faixas
    comb = [(forma, dict(zip([k for k, _ in eixos], v))) for forma, eixos in lista for v in itertools.product(*(x for _, x in eixos))]
    return c, op, comb


def variante(d, zt0, forma, muro):
    """Entrada do app com outras medidas. O terreno da frente fica na mesma cota: se a sapata desce, a altura hf cresce junto."""
    v = {**d, "forma": forma, "muro": muro, "otimizador": None}
    if d.get("ff_tipo") != "nao":
        v["hf"] = round(_f(d, "hf", "Altura do solo na frente") + F.muro(forma, muro)["zt"] - zt0, 6)
        if v["hf"] < 0:
            raise ErroCaso("A base fica acima do terreno da frente")
    return v


def consumo(c, r):
    """Por metro de muro: concreto (m³), aço das armaduras principais em barras retas (kg) e forma das faces acima da base (m²)."""
    g, m, S = c["geo"], c["muro"], r["concreto"]
    e = g["pe"][1] - g["pe"][0]
    comp = {"parede": g["hs"] - (m["h1"] if "parede_h1" in S else 0.0) + g["h_ponta"], "parede_h1": m.get("h1", 0.0), "console": m.get("v3", 0.0),
            "ponta": g["pe"][0] + e, "talao": g["B"] - g["pe"][1] + e}
    aco = sum((s["As"] or 0.0) * 1e-4 * ACO * comp[k] for k, s in S.items())
    faces = sum(math.dist(p, q) for p, q in zip(g["pts"], g["pts"][1:] + g["pts"][:1])
                if abs(q[1] - p[1]) > abs(q[0] - p[0]) and max(p[1], q[1]) <= max(g["zt"], g["tras"][-1][1]) + 1e-9 and not _no_dente(g, p, q))
    return {"concreto": area(g["pts"])[0], "aco": aco, "m2_forma": faces}


def _no_dente(g, p, q):
    return len(g["base"]) > 2 and min(p[1], q[1]) >= g["zt"] - 1e-9


def folgas(c, r):
    lim = {"tombamento": c["FS_tomb"], "deslizamento": c["FS_desl"], "base": c["FS_base"]}
    f = {k: r["FS"][k] / lim[k] - 1 if lim[k] > 0 else math.inf for k in lim}
    S = r["concreto"].values()
    f["ductilidade"] = min((-1.0 if s["xd"] is None else .45 / s["xd"] - 1 if s["xd"] > 0 else math.inf) for s in S)
    f["cortante"] = min(s["VRd1"] / s["Vd"] - 1 if s["Vd"] > 0 else math.inf for s in S)
    return f


def ficha(d, c, r, precos):
    """O que a tela e a memória mostram de uma opção."""
    f, q = folgas(c, r), consumo(c, r)
    ct = [(x["tensoes"]["contato"] if x["tensoes"] else 0.0) / c["geo"]["B"] for x in r["combinacoes"]]
    gov = min(f, key=f.get)
    return {"forma": c["forma"], "muro": c["muro"], "hf": c["hf"], "B": c["geo"]["B"], "FS": r["FS"], "As": {k: s["As"] for k, s in r["concreto"].items()},
            "folgas": f, "folga": f[gov], "governa": gov, "contato": min(ct), **q,
            "custo": precos["concreto"] * q["concreto"] + precos["aco"] * q["aco"] + precos["forma"] * q["m2_forma"] if precos else None, "ok": bool(r["ok_geral"])}


def _avaliar(d, zt0, op, forma, muro, n=200):
    """Ficha da combinação, ou o motivo de ter saído: ('invalida', texto) ou ('reprova', [verificações])."""
    try:
        v = variante(d, zt0, forma, muro)
        c = normalizar(v)
        if op["B_max"] is not None and c["geo"]["B"] > op["B_max"] + 1e-9:
            return "reprova", ["largura"]
        r = calcular(c, concreto=False)                      # o concreto é a parte demorada: só para quem passa na estabilidade
        if not all(r["ok"].values()):
            return "reprova", [k for k, ok in r["ok"].items() if not ok]
        if op["nucleo"] and not all(x["tensoes"] and x["tensoes"]["nucleo"] for x in r["combinacoes"]):
            return "reprova", ["nucleo"]
        r = calcular(c, n=n)
    except (ErroCaso, ArithmeticError, ValueError) as e:
        return "invalida", str(e) or type(e).__name__
    x = ficha(v, c, r, op["precos"])
    if not x["ok"]:
        return "reprova", [k for k in ("ductilidade", "cortante") if x["folgas"][k] < 0] or ["ductilidade"]
    if x["folga"] < op["folga_min"] - 1e-9:
        return "reprova", ["folga"]
    return "passa", x


def _lote(args):
    d, zt0, op, itens, n = args
    return [_avaliar(d, zt0, op, forma, muro, n) for forma, muro in itens]


def valor(x):
    """Medida do consumo: custo, se houver preços; senão, o volume de concreto (o aço desempata)."""
    return x["custo"] if x["custo"] is not None else x["concreto"]


def curva(ps):
    """Opções em que mais folga exige mais consumo: quem perde nos dois para outra sai."""
    out = []
    for x in sorted(ps, key=lambda x: (valor(x), x["aco"], -x["folga"])):
        if not out or x["folga"] > out[-1]["folga"] + 1e-9:
            out.append(x)
    return out


def joelho(cv):
    """Índice do ponto da curva mais acima da reta entre a primeira e a última. None se nenhum fica acima dela."""
    if len(cv) < 3:
        return None
    v0, v1, f0, f1 = valor(cv[0]), valor(cv[-1]), cv[0]["folga"], cv[-1]["folga"]
    if not (v1 > v0 and math.isfinite(f1) and f1 > f0):
        return None
    g = [(x["folga"] - f0) / (f1 - f0) - (valor(x) - v0) / (v1 - v0) for x in cv]
    i = max(range(1, len(cv) - 1), key=g.__getitem__)
    return i if g[i] > 1e-9 else None


def _limites(x, faixas):
    """Medidas que pararam na ponta da faixa: alargar a faixa pode mudar a opção."""
    out = []
    for k, (a, b, n) in faixas.items():
        if n > 1 and k in x["muro"] and (abs(x["muro"][k] - a) < 1e-9 or abs(x["muro"][k] - b) < 1e-9):
            out.append([k, "mínimo" if abs(x["muro"][k] - a) < 1e-9 else "máximo"])
    return out


def buscar(d, avanco=lambda feitos, total: None, parar=lambda: False, processos=None):
    c0, op, comb = preparar(d)
    d, zt0, n = {k: v for k, v in d.items() if k != "otimizador"}, c0["geo"]["zt"], len(comb)
    processos = processos or max(1, (os.cpu_count() or 2) // 2)  # metade do processador fica livre
    tam = 25
    lotes = [(d, zt0, op, comb[i:i + tam], 200) for i in range(0, n, tam)]
    passam, reprovas, invalidas, feitos = [], {}, {}, 0

    def somar(res):
        nonlocal feitos
        for tipo, x in res:
            feitos += 1
            if tipo == "passa":
                passam.append(x)
            elif tipo == "invalida":
                invalidas[x] = invalidas.get(x, 0) + 1
            else:
                for k in x:
                    reprovas[k] = reprovas.get(k, 0) + 1
        avanco(feitos, n)
        if parar():
            raise Parado
    if n <= 200 or processos == 1:
        for l in lotes:
            somar(_lote(l))
    else:
        with ProcessPoolExecutor(processos) as ex:
            try:
                for i in range(0, len(lotes), 4 * processos):    # em blocos, para o botão Parar responder logo
                    for res in ex.map(_lote, lotes[i:i + 4 * processos]):
                        somar(res)
            except Parado:
                ex.shutdown(cancel_futures=True)
                raise

    def fina(x):                                             # as opções mostradas são refeitas com o cálculo completo do app
        tipo, y = _avaliar(d, zt0, op, x["forma"], x["muro"], 2000)
        return y if tipo == "passa" else None
    cv = curva([y for y in map(fina, curva(passam)) if y])
    ids, i = {}, joelho(cv)
    if cv:
        ids = {"economica": cv[0], "conservadora": cv[-1]}
        if i is not None:
            ids["equilibrada"] = cv[i]
        for x in sorted(passam, key=lambda x: (round(x["B"], 6), valor(x), x["aco"])):
            y = fina(x)
            if y:
                ids["menor_base"] = y
                break
    if "menor_base" in ids and not any(x["muro"] == ids["menor_base"]["muro"] and x["forma"] == ids["menor_base"]["forma"] for x in cv):
        cv = cv + [ids["menor_base"]]
    for x in cv:
        x["papeis"] = [k for k in ("economica", "equilibrada", "conservadora", "menor_base") if k in ids and ids[k]["muro"] == x["muro"] and ids[k]["forma"] == x["forma"]]
        x["limites"] = _limites(x, op["faixas"])
    r0 = calcular(c0)
    return {"combinacoes": n, "passam": len(passam), "reprovas": reprovas, "invalidas": invalidas, "faixas": op["faixas"], "precos": op["precos"], "folga_min": op["folga_min"],
            "B_max": op["B_max"], "nucleo": op["nucleo"], "atual": ficha(d, c0, r0, op["precos"]), "opcoes": cv, "chave": chave(d), "formas": sorted({f for f, _ in comb})}


def chave(d):
    """Tudo o que a busca não muda. Serve para não levar à memória um estudo feito com outros dados."""
    v = lambda x: {k: v(y) for k, y in x.items()} if isinstance(x, dict) else [v(y) for y in x] if isinstance(x, list) else "" if x is None else _texto(x)
    muro = d.get("muro") or {}
    zt = F.muro(int(d["forma"]), {k: _f(muro, k, k) for k in F.MUROS[int(d["forma"])][1]})["zt"]
    cota = "" if d.get("ff_tipo") == "nao" else round(zt - _f(d, "hf", "Altura do solo na frente"), 4)
    fora = ("muro", "forma", "hf", "nome", "otimizador", "incluir_estudo", "plaxis")
    return json.dumps(v({**{k: x for k, x in d.items() if k not in fora}, "h": muro.get("h"), "frente": cota}), sort_keys=True, ensure_ascii=False)


def _texto(x):
    try:
        return f"{float(str(x).replace(',', '.')):g}"
    except ValueError:
        return str(x).strip()


PAPEIS = {"economica": "Econômica", "equilibrada": "Equilibrada", "conservadora": "Conservadora", "menor_base": "Menor base"}
MOTIVOS = {**NOMES, "largura": "Base maior que a largura máxima", "nucleo": "Resultante fora do núcleo central", "folga": "Folga menor que a pedida"}


def memoria(doc, c, e):
    """Apêndice da memória. doc: o mesmo escritor da memória do app."""
    from .croqui import br
    pc = lambda v: "∞" if v is None or v == math.inf else br(v * 100, 0) + "%"
    med = lambda k, v: f"{v:g}".replace(".", ",") + (" m" if F.CAMPOS[k][1] == "m" else "")
    doc.h("Apêndice A – Estudo de alternativas")
    doc.p(f"Foram calculadas {e['combinacoes']} combinações das medidas nas faixas da tabela, com o mesmo cálculo manual desta memória; {e['passam']} atendem a todas as verificações. "
          "As medidas fora da tabela ficaram fixas. O terreno da frente ficou sempre na mesma cota.")
    doc.tab("Faixas estudadas", ("Medida", "Significado", "Mínimo", "Máximo", "Valores"), [(F.CAMPOS[k][0], F.CAMPOS[k][2], med(k, a), med(k, b), n) for k, (a, b, n) in e["faixas"].items()])
    ex = ([f"folga mínima de {pc(e['folga_min'])}"] if e["folga_min"] else []) + ([f"base de até {br(e['B_max'])} m"] if e["B_max"] else []) + (["resultante no núcleo central"] if e["nucleo"] else [])
    if ex:
        doc.p("Exigências adicionais: " + ", ".join(ex) + ".")
    doc.eq("folga de uma verificação = valor obtido / valor exigido − 1", "folga do muro = a menor entre todas as verificações")
    doc.p("Econômica é a de menor " + ("custo" if e["precos"] else "volume de concreto") + ". Conservadora é a de maior folga. Equilibrada é a que mais se afasta da reta entre as duas, na curva de consumo e folga: "
          "até ela a folga cresce mais depressa que o consumo. Menor base é a de sapata mais curta. A escolha entre elas é do projetista.")
    if e["precos"]:
        doc.p("Preços usados: " + "; ".join(f"{PRECOS[k].split(' (')[0].lower()} R$ {br(v)}/{PRECOS[k].split('/')[1][:-1]}" for k, v in e["precos"].items()) + ".")
    op = [("Atual na busca", e["atual"])] + [(", ".join(PAPEIS[p] for p in x["papeis"]), x) for x in e["opcoes"] if x["papeis"]]
    esc = lambda x: x["forma"] == c["forma"] and all(abs(x["muro"][k] - v) < 1e-6 for k, v in c["muro"].items())
    ks = [k for k in F.CAMPOS if k in e["faixas"]]
    doc.tab("Medidas das opções", ("Opção", "Forma", *(F.CAMPOS[k][0] for k in ks), "Base (m)"),
            [(n + (" (adotada)" if esc(x) else ""), x["forma"], *(med(k, x["muro"][k]) if k in x["muro"] else "–" for k in ks), br(x["B"])) for n, x in op])
    doc.tab("Consumo por metro de muro", ("Opção", "Concreto (m³)", "Aço principal (kg)", "Forma (m²)") + (("Custo (R$)",) if e["precos"] else ()),
            [(n, br(x["concreto"]), br(x["aco"], 1), br(x["m2_forma"])) + ((br(x["custo"]),) if e["precos"] else ()) for n, x in op])
    doc.tab("Folga de cada verificação", ("Opção", *NOMES.values(), "Folga do muro"), [(n, *(pc(x["folgas"][k]) for k in NOMES), pc(x["folga"])) for n, x in op])
    if not any(esc(x) for _, x in op):
        doc.p("O muro desta memória tem medidas diferentes das opções acima.")
    doc.p("O aço é o das armaduras principais em barras retas, sem ancoragem, emendas, armadura secundária nem perdas. Escavação e reaterro não entram no consumo. "
          "A busca não verifica fissuração, dimensionamento do dente nem estabilidade global.")
