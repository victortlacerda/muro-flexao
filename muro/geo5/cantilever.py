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
