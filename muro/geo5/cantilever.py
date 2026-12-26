"""GEO5 Cantilever Wall: preenche a tela com os dados do app. O módulo não importa XML; solos, perfil, sobrecarga e
configuração Brasil chegam por Copy data / Paste data a partir do Sheeting Check (ver driver.py)."""
from __future__ import annotations

import time

from .driver import ErroGeo5

INPUT = {"settings": 2, "geometry": 3, "material": 4, "foundation": 8, "water": 10, "terrain": 9, "ff": 12, "stage": 16}   # posição no menu Input
ANALYSIS = {"verification": 1, "bearing": 2, "dimensioning": 3}
LEGENDA = {"settings": "Settings", "geometry": "Geometry", "material": "Material", "foundation": "Foundation", "terrain": "Terrain",
           "water": "Water", "ff": "FF resistance", "stage": "Stage settings", "verification": "Verification",
           "bearing": "Bearing cap.", "dimensioning": "Dimensioning"}
# posição (coluna, linha) dos campos do quadro Geometry
POS = {"k": (0, 0), "h": (0, 1), "h1": (0, 2), "h2": (0, 3), "xx": (0, 4), "z1": (0, 5), "z2": (0, 6), "v1": (1, 0), "v2": (1, 1),
       "v3": (1, 2), "x1": (1, 3), "x2": (1, 4), "k1": (1, 5), "s1": (2, 0), "s2": (2, 1), "shank": (2, 2), "x3": (2, 3)}


def _desbloquear(g):
    """Fecha um quadro aberto por engano (tecla perdida, janela minimizada) sem aceitar nada."""
    for w in g.janelas():
        if w.is_visible() and w.handle != g.main.handle and w.class_name() not in ("TApplication", "#32768", "SysShadow"):
            bs = {c.window_text().replace("&", ""): c for c in w.descendants() if c.class_name() == "TEnvButton"}
            b = bs.get("Cancel") or bs.get("Close") or bs.get("No")
            b.click() if b is not None else w.close()
            time.sleep(1)


def abrir(g, quadro):
    menu, n = ("%i", INPUT[quadro]) if quadro in INPUT else ("%a", ANALYSIS[quadro])
    for _ in range(4):
        g._restaurar()
        if not g.main.is_enabled():
            _desbloquear(g)
        if g._menu([menu], g._popup_aberto):
            g.main.type_keys("{DOWN}" * n + "{ENTER}", set_foreground=True)
            t0 = time.time()
            while time.time() - t0 < 12:
                time.sleep(0.4)
                if not g.main.is_enabled():
                    break
                try:
                    q = sub(g, LEGENDA[quadro], 0.5)
                    time.sleep(0.4)
                    return q
                except ErroGeo5:
                    pass
        g.log(f"  (o quadro {LEGENDA[quadro]} não abriu; tentando de novo)")
    raise ErroGeo5(f"O quadro {LEGENDA[quadro]} do Cantilever Wall não abriu")


def _repetir(f, espera=6):
    """O GEO5 recria os controles ao redesenhar o quadro: a leitura no meio disso falha e é repetida."""
    t0 = time.time()
    while True:
        try:
            return f()
        except ErroGeo5:
            if time.time() - t0 > espera:
                raise
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ not in ("InvalidWindowHandle", "ElementNotFoundError", "error") or time.time() - t0 > espera:
                raise
        time.sleep(0.3)


def visiveis(janela, classe):
    return _repetir(lambda: sorted([c for c in janela.descendants() if c.class_name() == classe and c.is_visible()],
                                   key=lambda c: (c.rectangle().top, c.rectangle().left)))


def sub(g, inicio, espera=6):
    """O quadro aberto na parte de baixo (TSubForm...), pela legenda."""
    def achar():
        for c in g.main.descendants():
            if c.is_visible() and c.class_name().lower().startswith("tsubform") and c.window_text().strip() == inicio:
                return c
        raise ErroGeo5(f"O quadro {inicio} não abriu")
    return _repetir(achar, espera)


def _mostrado(campo):
    """Valor que a caixa mostra: o texto fica na moldura (TEnvTextInput) em volta do controle."""
    try:
        return float(campo.parent().window_text().replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _aviso(pid):
    """Janela de mensagem (TMsgBox) aberta no processo do GEO5, ou None."""
    import win32gui
    import win32process
    achadas = []

    def ver(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h) == "TMsgBox" and win32process.GetWindowThreadProcessId(h)[1] == pid:
            achadas.append(h)
    win32gui.EnumWindows(ver, None)
    return achadas[0] if achadas else None


def digitar(campo, v, casas=2):
    from pywinauto.controls.hwndwrapper import HwndWrapper
    x = None
    for k in range(3):
        campo.click()
        time.sleep(0.15)
        campo.type_keys("{HOME}+{END}{DEL}^a{BACKSPACE}" + f"{v:.{casas}f}".replace(".", ",") + "{TAB}", set_foreground=True)
        time.sleep(0.4)
        m = _aviso(campo.process_id())
        if m:
            if k == 2:                                       # recusado três vezes: quem chamou mostra a mensagem
                return
            [b for b in HwndWrapper(m).descendants() if b.window_text().replace("&", "") == "OK"][0].click()
            time.sleep(0.5)
            continue
        x = _mostrado(campo)
        if x is None or abs(x - round(v, casas)) < 0.6 * 10 ** -casas:
            return
    raise ErroGeo5(f"O GEO5 ficou com {x} num campo em que o app digitou {v}")


def lista(dd, posicao):
    dd.set_focus()
    time.sleep(0.2)
    dd.type_keys("{HOME}" + "{DOWN}" * posicao, set_foreground=False)
    time.sleep(0.8)


def forma(quadro, k):
    """Botões de forma no alto do quadro, da esquerda para a direita."""
    bs = [b for b in visiveis(quadro, "TEnvButton") if not b.window_text().strip()]
    topo = min(b.rectangle().top for b in bs)
    bs = sorted([b for b in bs if b.rectangle().top == topo], key=lambda b: b.rectangle().left)
    bs[k].click()
    time.sleep(1)


def conferir_erro(g):
    m = g._visivel("TMsgBox")
    if m is not None:
        try:                                                # o texto da mensagem é desenhado: guarda a imagem
            from .foto import foto
            foto(m.handle, str(getattr(g, "pasta", None) or ".") + "/geo5_mensagem.png")
        except Exception:  # noqa: BLE001
            pass
        txt = " ".join(c.window_text() for c in m.descendants() if c.window_text()).strip()
        g._responder(m, ("OK",))
        raise ErroGeo5(f"O GEO5 recusou um valor ({txt[:200]}); a mensagem está em geo5_mensagem.png")


def geometria(g, forma_n, v):
    from ..formas import MUROS
    q = abrir(g, "geometry")
    forma(q, forma_n - 1)
    q = sub(g, "Geometry")
    todos = visiveis(q, "TEnvTextInputControl")
    cols = sorted({x.rectangle().left for x in todos})[:3]
    topo = min(x.rectangle().top for x in todos)
    grade = {(cols.index(x.rectangle().left), round((x.rectangle().top - topo) / 29)): x for x in todos if x.rectangle().left in cols}
    for k in MUROS[forma_n][1]:
        digitar(grade[POS[k]], v[k])
        conferir_erro(g)


def _dialogo(g, classe_ou_titulo, t=10):
    t0 = time.time()
    while time.time() - t0 < t:
        for w in g.janelas():
            if w.is_visible() and w.handle != g.main.handle and classe_ou_titulo in (w.class_name(), w.window_text()):
                return w
        time.sleep(0.4)
    raise ErroGeo5(f"O diálogo {classe_ou_titulo} não abriu")


def _ok(g, dlg):
    [b for b in visiveis(dlg, "TEnvButton") if b.window_text().replace("&", "") == "OK"][0].click()
    time.sleep(0.8)
    conferir_erro(g)


def material(g, c, foto=lambda n: None):
    """Peso próprio, concreto (fck) e aço (fyk), pelos botões User def."""
    q = abrir(g, "material")
    digitar(visiveis(q, "TEnvTextInputControl")[0], c["gamma_conc"])
    botoes = lambda: sorted([b for b in visiveis(sub(g, "Material"), "TEnvButton") if b.window_text().replace("&", "") == "User def."], key=lambda b: b.rectangle().left)
    for i, nome, v in ((0, f"C{c['fck']:g}", c["fck"]), (1, f"CA-{c['fyk'] / 10:g}", c["fyk"])):
        for tentativa in range(5):                                       # abre, confere o valor gravado e só redigita se faltar
            _repetir(lambda: botoes()[i].click())
            d = _dialogo(g, "TFmDlgMaterialNum")
            rec = [x for x in visiveis(d, "TEnvCheckBox") if "Recalculate" in x.window_text()]
            n = visiveis(d, "TEnvTextInputControl")[0]
            n.click()
            n.type_keys("^a{BACKSPACE}" + nome.replace(".", ",") + "{TAB}", set_foreground=True)
            time.sleep(0.6)
            lido = [x.window_text() for x in visiveis(d, "TEnvCellTextInput")] or [x.window_text() for x in visiveis(d, "TEnvTextInputEx")[1:]]
            foto(f"material_{i}")
            if lido and abs(_n(lido[0]) - v) < 0.01:
                _ok(g, d)
                break
            if rec and tentativa == 0:                                   # fct,m e Ecm acompanham o fck
                rec[0].click()
                time.sleep(0.4)
                n.click()
                n.type_keys("{TAB}", set_foreground=True)
                time.sleep(0.4)
            cel = (visiveis(d, "TEnvCellTextInputControl") or visiveis(d, "TEnvTextInputControl")[1:]) if d.is_visible() else []
            if not cel:                                                  # o diálogo fechou ou não terminou de montar: abre de novo
                time.sleep(1)
                if d.is_visible():
                    _ok(g, d)
                continue
            cel[0].type_keys("^a{BACKSPACE}" + f"{v:.2f}".replace(".", ",") + "{TAB}", set_foreground=True)
            time.sleep(0.6)
            if d.is_visible():
                _ok(g, d)
        else:
            raise ErroGeo5(f"O GEO5 não aceitou {nome} no quadro Material (ficou {lido})")


def _pontos(g, c):
    """Tabela da forma 11: o ponto (0; 0) já existe; os outros entram pela janela New point."""
    from ..formas import terreno as pts
    novos = [p for i, p in enumerate(pts(c["terreno_tipo"], c["terreno"])[0]) if i or p != (0.0, 0.0)]
    [b for b in visiveis(sub(g, "Terrain"), "TEnvButton") if "Add" in b.window_text()][0].click()
    d = _dialogo(g, "TTLZ_Dlg_1ObecnyTeren")
    for x, z in novos:
        cs = visiveis(d, "TEnvTextInputControl")             # x em cima, z embaixo
        digitar(cs[0], x)
        digitar(cs[1], z)
        [b for b in visiveis(d, "TEnvButton") if "Add" in b.window_text()][0].click()
        time.sleep(0.6)
        conferir_erro(g)
    if d.is_visible():
        [b for b in visiveis(d, "TEnvButton") if "Cancel" in b.window_text()][0].click()
        time.sleep(0.5)


def terreno(g, c):
    tipo, t = c["terreno_tipo"], c["terreno"]
    if tipo == 1 and not c["terreno_h"]:
        return
    if tipo > 4 and tipo != 11 and not all(t.values()):
        tipo = 11                                           # o GEO5 não aceita trecho de 0 m nas formas prontas: vai por pontos
    q = abrir(g, "terrain")
    forma(q, tipo - 1)
    cs = visiveis(sub(g, "Terrain"), "TEnvTextInputControl")
    digitar(cs[0], c["terreno_h"])
    if tipo == 11:
        return _pontos(g, c)
    if tipo in (2, 3, 4):
        alvo = dict(zip(("d", "v", "s", "beta"), cs[1:]))
    else:
        esq = min(x.rectangle().left for x in cs[1:]) if len(cs) > 1 else 0
        xs, zs = [x for x in cs[1:] if x.rectangle().left == esq], [x for x in cs[1:] if x.rectangle().left != esq]
        alvo = {**{f"x{i}": x for i, x in enumerate(xs, 1)}, **{f"z{i}": x for i, x in enumerate(zs, 1)}}
    for k, v in t.items():
        digitar(alvo[k], v)
        conferir_erro(g)


def agua(g, c):
    from ..caso import SEM_AGUA
    if c["zw"] >= SEM_AGUA:
        return
    q = abrir(g, "water")
    forma(q, 2)                                             # h1 atrás e h2 na frente
    q = sub(g, "Water")
    h1, h2 = visiveis(q, "TEnvTextInputControl")[:2]
    digitar(h1, c["zw"])
    digitar(h2, min(c["zwf"], c["geo"]["zt"]))              # sem água na frente: NA na base da sapata
    lista(visiveis(q, "TEnvDropDown")[0], 1)                # subpressão linear
    conferir_erro(g)


def frente(g, c):
    if c["ff_tipo"] == "nao":
        return
    q = abrir(g, "ff")
    forma(q, 1)
    q = sub(g, "FF resistance")
    tipo, solo = visiveis(q, "TEnvDropDown")[:2]
    lista(tipo, {"passivo": 0, "repouso": 1}[c["ff_tipo"]])
    lista(solo, 1 + c["ff_solo"])                           # a lista começa em "(not assigned)"
    h, f = visiveis(q, "TEnvTextInputControl")[:2]
    digitar(h, c["hf"])
    digitar(f, 0.0)
    conferir_erro(g)


def fundacao(g, c):
    q = abrir(g, "foundation")
    lista(visiveis(q, "TEnvDropDown")[0], 1)                # input parameters of contact base-soil
    for _ in range(2):                                      # com o computador lento, a primeira escolha pode se perder
        t0 = time.time()
        while len(visiveis(sub(g, "Foundation"), "TEnvDropDown")) < 2 and time.time() - t0 < 15:
            time.sleep(0.5)
        lista(visiveis(sub(g, "Foundation"), "TEnvDropDown")[1], 0)      # Input angle of friction base-soil
        time.sleep(1)
    psi, a = visiveis(sub(g, "Foundation"), "TEnvTextInputControl")[:2]
    digitar(psi, c["delta_base"])
    digitar(a, c["a_base"])


def locais(c):
    """Verificações do quadro Dimensioning, na ordem da lista: a frente da parede não recebe barras calculadas."""
    return ["frente", "parede"] + (["ponta"] if c["geo"]["pe"][0] > 1e-9 else []) + ([] if c["forma"] == 16 else ["talao"])


def barras(c, r):
    """{local: número de barras por metro} para cobrir a área adotada no cálculo manual."""
    import math
    ab = math.pi * (c["phi_barra"] / 10) ** 2 / 4
    return {k: math.ceil(s["As"] / ab - 1e-9) for k, s in r["concreto"].items() if s["As"]}


def armaduras(g, c, r, foto=lambda n: None):
    """Cobrimento, número e diâmetro das barras em cada verificação."""
    q = abrir(g, "dimensioning")
    n, lc, anterior = barras(c, r), locais(c), None
    for i, k in enumerate(lc):
        if k not in n:
            continue
        q = sub(g, "Dimensioning")
        esq = q.rectangle().left
        cx = [x for x in visiveis(q, "TEnvCheckBox") if x.rectangle().left - esq < 20]
        if len(cx) != len(lc):
            raise ErroGeo5(f"O quadro Dimensioning mostra {len(cx)} verificações, e o app esperava {len(lc)}")
        for _ in range(4):
            cx[i].click_input(coords=(60, 10))                         # o nome ao lado da caixa seleciona a verificação
            time.sleep(0.8)
            cs = [x for x in visiveis(sub(g, "Dimensioning"), "TEnvTextInputControl") if x.rectangle().left - esq > 330]
            tela = [_mostrado(x) for x in cs[:3]]
            if anterior is None or tela != anterior:                   # ainda com as barras da seção anterior: o clique se perdeu
                break
            g.main.set_focus()
        else:
            raise ErroGeo5(f"O GEO5 não abriu a seção {k} do quadro Dimensioning")
        for ordem, v, casas in ((0, c["cob"] * 1000, 1), (1, n[k], 2), (2, c["phi_barra"], 1)):
            # campos à direita da lista: cobrimento, número de barras (mesma linha) e diâmetro
            cs = [x for x in visiveis(sub(g, "Dimensioning"), "TEnvTextInputControl") if x.rectangle().left - esq > 330]
            digitar(cs[ordem], v, casas)
            conferir_erro(g)
        anterior = [round(c["cob"] * 1000, 1), float(n[k]), round(c["phi_barra"], 1)]
        foto(f"dim_{k}")


def preencher(g, c, foto=lambda n: None):
    geometria(g, c["forma"], c["muro"])
    foto("geometria")
    material(g, c, foto)
    foto("material")
    fundacao(g, c)
    foto("fundacao")
    terreno(g, c)
    agua(g, c)
    frente(g, c)
    foto("frente")


def abrir_modulo(c, pasta, log=print):
    """Sheeting Check importa o perfil e copia; o Cantilever Wall cola. Devolve o Cantilever Wall aberto (quem chama fecha)."""
    from . import driver as G
    from .modelo import gerar_xml
    xml = gerar_xml(dict(c, L=c["geo"]["zd"]), pasta / "perfil_entrada.xml")
    sc = G.Geo5("sheeting_check", log=log)
    try:
        sc.abrir()
        sc.importar_xml(xml)
        sc.copiar_dados()
    finally:
        sc.fechar()
    g = G.Geo5("cantilever_wall", log=log)
    try:
        g.abrir()
        g.colar_dados_novo()
    except Exception:
        g.fechar()
        raise
    return g


# ------------------------------------------------------------------ conferência completa
def rodar(c, r, pasta, log=print):
    """Preenche, calcula e lê o relatório. c: caso normalizado; r: resultado do cálculo manual (fornece R da fundação)."""
    from pathlib import Path
    from . import driver as G, trava
    from .foto import foto as tirar
    pasta = Path(pasta)
    R = min(x["R"] for x in r["combinacoes"])
    with trava.usar(log):
        g = abrir_modulo(c, pasta, log)
        g.pasta, fotos = pasta, {}

        def foto(nome):
            try:
                tirar(g.main.handle, str(pasta / f"geo5_{nome}.png"))
                fotos[nome] = f"geo5_{nome}.png"
            except Exception as e:  # noqa: BLE001
                log(f"  (imagem {nome} não saiu: {e})")
        try:
            log("Preenchendo o Cantilever Wall")
            preencher(g, c)
            foto("frente")
            log("Calculando")
            abrir(g, "verification")                        # Bearing cap. e Dimensioning só calculam depois dela
            conferir_erro(g)
            q = abrir(g, "bearing")
            lista(visiveis(q, "TEnvDropDown")[0], 0)
            digitar(visiveis(sub(g, "Bearing cap."), "TEnvTextInputControl")[0], round(R, 2))
            conferir_erro(g)
            armaduras(g, c, r, foto)
            abrir(g, "verification")
            foto("verificacao")
            arq = g.exportar_relatorio(pasta / "cantilever_wall_relatorio.txt")
            try:
                g.salvar_como(pasta / "cantilever_wall.guz")
            except Exception as e:  # noqa: BLE001
                log(f"  (projeto do GEO5 não salvo: {e})")
        except Exception:
            foto("erro")
            raise
        finally:
            g.fechar()
    x = ler(G.ler_relatorio(arq))
    conferir_entrada(c, x)
    pedidas = barras(c, r)
    for k, s in x["concreto"].items():
        if s["barras"] and k in pedidas and s["barras"][:2] != [pedidas[k], round(c["phi_barra"], 1)]:
            raise ErroGeo5(f"O GEO5 ficou com outras barras na seção {k}: {s['barras'][0]:g} φ {s['barras'][1]:g} mm, e não {pedidas[k]} φ {c['phi_barra']:g} mm")
    x.update(fotos=fotos, pasta=str(pasta), R=R, comparacao=comparar(r, x, R))
    return x


def _n(t):
    return float(t.strip().replace(",", "."))


def _valor(rot, txt):
    import re
    m = re.search(rot + r"\s*=\s*(-?[\d.,]+)", txt)
    return _n(m.group(1)) if m else None


def ler(txt):
    """Relatório em texto do Cantilever Wall. Falta de um valor principal é erro, nunca vira resultado."""
    import re
    v = txt.find("\nVerification No.")
    b = txt.find("\nBearing capacity of foundation soil", v)
    if min(v, b) < 0:
        raise ErroGeo5("O relatório do Cantilever Wall veio incompleto (falta Verification ou Bearing capacity)")
    d = txt.find("\nDimensioning No.", b)
    vb, bb = txt[v:b], txt[b:d if d > 0 else None]
    m = re.search(r"Geometry of structure\s*\n[^\n]*\n[^\n]*\n(.*?)\nThe origin", txt, re.S)
    pts = [tuple(_n(x) for x in ln.split("\t")[1:3]) for ln in m.group(1).splitlines()] if m else []
    m = re.search(r"Basic soil parameters\s*\n[^\n]*\n[^\n]*\n(.*?)\n(?:All soils|Soil parameters)", txt, re.S)
    solos = [ln.split("\t")[1].strip() for ln in m.group(1).splitlines() if ln.split("\t")[0].strip().isdigit()] if m else []
    forcas = []
    for ln in vb.splitlines():
        k = ln.split("\t")
        if len(k) >= 6 and re.fullmatch(r"\s*-?[\d,.]+\s*", k[1]):
            forcas.append({"nome": k[0].strip(), "Fx": _n(k[1]), "z": _n(k[2]), "Fz": _n(k[3]), "x": _n(k[4])})
    sf = [_n(x) for x in re.findall(r"Safety factor = ([\d.,]+)", vb)]
    m = re.search(r"\n1\t(-?[\d.,]+)\t(-?[\d.,]+)\t(-?[\d.,]+)\t(-?[\d.,]+)\t(-?[\d.,]+)", bb)
    x = {"pontos": pts, "solos": solos, "forcas": forcas, "Mres": _valor("Mres", vb), "Movr": _valor("Movr", vb), "Hres": _valor("Hres", vb),
         "Hact": _valor("Hact", vb), "FS_tomb": sf[0] if sf else None, "FS_desl": sf[1] if len(sf) > 1 else None, "FS_base": _valor("Safety factor", bb),
         "N": _n(m.group(2)) if m else None, "e": _n(m.group(4)) if m else None, "sigma": _n(m.group(5)) if m else None,
         "H": sum(k["Fx"] for k in forcas if k["Fx"] > 0), "concreto": {}}
    for k in ("fck", "fyk"):
        m = re.search(rf"\t{k}\t=\t([\d.,]+)", txt)
        x[k] = _n(m.group(1)) if m else None
    m = re.search(r"Angle of friction base-soil\s+\S+\s*=\s*([\d.,]+)", txt)
    a = re.search(r"Cohesion base-soil\s+\S+\s*=\s*([\d.,]+)", txt)
    x["delta_base"], x["a_base"] = _n(m.group(1)) if m else None, _n(a.group(1)) if a else None
    if d > 0:
        db = txt[d:]
        for k, tit in (("parede", "Wall stem check - back reinf."), ("ponta", "Wall jump check"), ("talao", "Wall heel check")):
            i = db.find(tit)
            fim = db.find("Cross-section is", i)
            if i >= 0 and fim > 0:
                bl = db[i:fim]
                m = re.search(r"Ultimate moment.*?>\s*([\d.,]+)|Ultimate moment.*?<\s*([\d.,]+)", bl)
                b = re.search(r"([\d.,]+) prof\. ([\d.,]+) mm, cover ([\d.,]+) mm", bl)
                rd = re.search(r"Ultimate moment\s+MRd\s*=\s*([\d.,]+)", bl)
                x["concreto"][k] = {"barras": [_n(v) for v in b.groups()] if b else None, "MRd": _n(rd.group(1)) if rd else None,
                                    "ok": "Cross-section is SATISFACTORY" in db[i:fim + 60], "M": _n(m.group(1) or m.group(2)) if m else None,
                                    "As": (lambda q: _n(q.group(1)) / 100 if q else None)(re.search(r"Required reinforcement area\s*=\s*([\d.,]+)", bl))}
    i = txt.find("Terrain profile")
    x["terreno"] = [(_n(a), _n(b)) for a, b in re.findall(r"\n\d+\t(-?[\d.,]+)\t(-?[\d.,]+)", txt[i:txt.find("Water influence", i)])] if i >= 0 else []
    falta = [k for k in ("Mres", "Movr", "FS_tomb", "FS_desl", "FS_base", "N", "e", "sigma", "fck", "fyk") if x[k] is None]
    if falta or not pts or not solos:
        raise ErroGeo5(f"Não achei no relatório do GEO5: {', '.join(falta) or 'seção ou solos'}")
    return x


def conferir_entrada(c, x):
    """O relatório tem de ser deste caso: mesmos solos, mesmos materiais e mesma largura e altura de muro."""
    if c["terreno_tipo"] > 4:
        from ..formas import terreno as pts
        dele, meu = x["terreno"], pts(c["terreno_tipo"], c["terreno"])[0]
        if len(dele) < len(meu) or any(abs(a[0] - b[0]) > 0.011 or abs(a[1] - dele[0][1] - b[1]) > 0.011 for a, b in zip(dele, meu)):
            raise ErroGeo5(f"O terreno no GEO5 ficou com os pontos {dele}, e não {meu}")
    for k in ("fck", "fyk"):
        if abs(x[k] - c[k]) > 0.01:
            raise ErroGeo5(f"O Cantilever Wall ficou com {k} = {x[k]} MPa, e não {c[k]}")
    for k, rot in (("delta_base", "o atrito base-solo"), ("a_base", "a aderência base-solo")):
        if x[k] is None or abs(x[k] - c[k]) > 0.0051:
            raise ErroGeo5(f"O Cantilever Wall ficou com outro valor para {rot}: {x[k]}, e não {c[k]}. Rode a conferência de novo")
    if sorted(set(x["solos"])) != sorted(m["nome"] for m in c["camadas"]):
        raise ErroGeo5(f"O Cantilever Wall recebeu outros solos: {x['solos']}")
    for i, alvo in ((0, c["geo"]["B"]), (1, c["geo"]["zd"])):
        vs = [p[i] for p in x["pontos"]]
        if abs(max(vs) - min(vs) - alvo) > 0.021:
            raise ErroGeo5(f"O Cantilever Wall ficou com outra seção: {x['pontos']}")


def comparar(r, x, R):
    """Grandezas lado a lado. A sobrecarga do GEO5 é a de todo o terreno, então vale a última situação do manual."""
    m = r["combinacoes"][-1]
    p = m.get("plano_dente") or m["plano"]                         # o mesmo método do GEO5: plano que sobe do talão
    pares = [("Empuxo horizontal, sem o solo da frente (kN/m)", p["Hs"], x["H"]), ("Força normal na base (kN/m)", p["N"], x["N"]),
             ("Momento resistente (kN·m/m)", p["M_res"], x["Mres"]), ("Momento de tombamento (kN·m/m)", p["M_tomb"], x["Movr"]),
             ("FS ao tombamento", p["FS"]["tombamento"], x["FS_tomb"]), ("FS ao deslizamento", p["FS"]["deslizamento"], x["FS_desl"]),
             ("Excentricidade e/B", abs(m["e"]) / m["L"], abs(x["e"])), ("Tensão na base σ (kPa)", m["sigma"], x["sigma"]),
             ("FS da base, com o mesmo R", R / m["sigma"], x["FS_base"])]
    for k, rot in (("parede", "Momento característico na parede (kN·m/m)"), ("ponta", "Momento característico na ponta (kN·m/m)"),
                   ("talao", "Momento característico no talão (kN·m/m)")):
        if k == "ponta" and "talao" in r["concreto"] and "talao" not in x["concreto"]:
            continue                                        # forma 16: sem verificar o talão, o GEO5 passa à ponta todo o momento da parede
        if k in r["concreto"] and x["concreto"].get(k, {}).get("M") is not None:
            pares.append((rot, r["concreto"][k]["Mk"], x["concreto"][k]["M"]))
    return [{"nome": n, "manual": abs(a), "geo5": b} for n, a, b in pares]
