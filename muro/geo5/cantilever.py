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
    for w in g.app.windows():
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
                    q = sub(g, LEGENDA[quadro])
                    time.sleep(0.4)
                    return q
                except ErroGeo5:
                    pass
        g.log(f"  (o quadro {LEGENDA[quadro]} não abriu; tentando de novo)")
    raise ErroGeo5(f"O quadro {LEGENDA[quadro]} do Cantilever Wall não abriu")


def visiveis(janela, classe):
    return sorted([c for c in janela.descendants() if c.class_name() == classe and c.is_visible()],
                  key=lambda c: (c.rectangle().top, c.rectangle().left))


def sub(g, inicio):
    """O quadro aberto na parte de baixo (TSubForm...), pela legenda."""
    for c in g.main.descendants():
        if c.is_visible() and c.class_name().lower().startswith("tsubform") and c.window_text() == inicio:
            return c
    raise ErroGeo5(f"O quadro {inicio} não abriu")


def _mostrado(campo):
    """Valor que a caixa mostra: o texto fica na moldura (TEnvTextInput) em volta do controle."""
    try:
        return float(campo.parent().window_text().replace(".", "").replace(",", "."))
    except ValueError:
        return None


def digitar(campo, v, casas=2):
    for _ in range(3):
        campo.click()
        campo.type_keys("^a{BACKSPACE}" + f"{v:.{casas}f}".replace(".", ",") + "{TAB}", set_foreground=True)
        time.sleep(0.4)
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
        txt = " ".join(c.window_text() for c in m.descendants() if c.window_text()).strip()
        g._responder(m, ("OK",))
        raise ErroGeo5(f"O GEO5 recusou um valor: {txt[:300]}")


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
        for w in g.app.windows():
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
    fck = c["fck"]
    ecs = min(0.8 + 0.2 * fck / 80, 1.0) * 5600 * fck ** 0.5            # NBR 6118, 8.2.8 (αE = 1); não entra na resistência
    for i, nome, vals in ((0, f"C{fck:g}", (fck, 0.3 * fck ** (2 / 3), ecs)), (1, f"CA-{c['fyk'] / 10:g}", (c["fyk"],))):
        botoes()[i].click()
        d = _dialogo(g, "TFmDlgMaterialNum")
        cs = visiveis(d, "TEnvTextInputControl")
        cs[0].click()
        cs[0].type_keys("^a{BACKSPACE}" + nome.replace(".", ",") + "{TAB}", set_foreground=True)
        for campo, v in zip(cs[1:], vals):
            digitar(campo, v)
        foto(f"material_{i}")
        _ok(g, d)


def terreno(g, c):
    tipo, t = c["terreno_tipo"], c["terreno"]
    if tipo == 1 and not c["terreno_h"]:
        return
    if tipo == 11:
        raise ErroGeo5("O terreno por pontos ainda não é preenchido no GEO5; use uma das outras 10 formas para conferir")
    q = abrir(g, "terrain")
    forma(q, tipo - 1)
    cs = visiveis(sub(g, "Terrain"), "TEnvTextInputControl")
    digitar(cs[0], c["terreno_h"])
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
    q = sub(g, "Foundation")
    lista(visiveis(q, "TEnvDropDown")[1], 0)                # Input angle of friction base-soil
    psi, a = visiveis(sub(g, "Foundation"), "TEnvTextInputControl")[:2]
    digitar(psi, c["delta_base"])
    digitar(a, c["a_base"])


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
