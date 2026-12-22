"""GEO5 Cantilever Wall: preenche a tela com os dados do app. O módulo não importa XML; solos, perfil, sobrecarga e
configuração Brasil chegam por Copy data / Paste data a partir do Sheeting Check (ver driver.py)."""
from __future__ import annotations

import time

from .driver import ErroGeo5

INPUT = {"settings": 2, "geometry": 3, "material": 4, "foundation": 8, "water": 10, "ff": 12, "stage": 16}   # posição no menu Input
ANALYSIS = {"verification": 1, "bearing": 2, "dimensioning": 3}
FORMA_TARDOZ_INCLINADO = 7        # 8º botão de Geometry: frente vertical, tardoz inclinado, sapata sem dente


def abrir(g, quadro):
    menu, n = ("%i", INPUT[quadro]) if quadro in INPUT else ("%a", ANALYSIS[quadro])
    if not g._menu([menu], g._popup_aberto):
        raise ErroGeo5(f"O menu do quadro {quadro} não abriu")
    g.main.type_keys("{DOWN}" * n + "{ENTER}", set_foreground=True)
    time.sleep(1.5)
    g._esperar_pronto()


def visiveis(janela, classe):
    return sorted([c for c in janela.descendants() if c.class_name() == classe and c.is_visible()],
                  key=lambda c: (c.rectangle().top, c.rectangle().left))


def sub(g, inicio):
    """O quadro aberto na parte de baixo (TSubForm...), pela legenda."""
    for c in g.main.descendants():
        if c.is_visible() and c.class_name().lower().startswith("tsubform") and c.window_text() == inicio:
            return c
    raise ErroGeo5(f"O quadro {inicio} não abriu")


def digitar(campo, v, casas=2):
    campo.click()
    campo.type_keys("^a{BACKSPACE}" + f"{v:.{casas}f}".replace(".", ",") + "{TAB}", set_foreground=True)
    time.sleep(0.4)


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


def geometria(g, c):
    abrir(g, "geometry")
    q = sub(g, "Geometry")
    forma(q, FORMA_TARDOZ_INCLINADO)
    gr = [x for x in visiveis(q, "TEnvGroupBox") if x.window_text() == "Wall geometry"][0].rectangle()
    campos = {}
    for f in visiveis(q, "TEnvTextInputControl"):
        r = f.rectangle()
        campos[(round((r.left - gr.left - 38) / 181), round((r.top - gr.top - 27) / 29))] = f
    hs = c["H"] - c["hb"]
    s = hs / (c["k2"] - c["k1"]) if c["k2"] > c["k1"] else 0.0
    # (coluna, linha): k, h, xx | v1, v2 | s1, s2
    for pos, v in (((0, 0), c["k1"]), ((0, 1), hs), ((0, 4), c["hb"]), ((1, 0), c["ponta"]), ((1, 1), c["talao"])):
        digitar(campos[pos], v)
    return campos, s
