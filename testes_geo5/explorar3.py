"""Mapa das formas de muro (Geometry), de terreno (Terrain), de frente e de água: figura e campos de cada uma."""
import sys, time, traceback
from pathlib import Path
AQ = Path(__file__).resolve().parent
sys.path.insert(0, str(AQ.parent))
from muro.geo5 import driver, trava, cantilever as K
from muro.geo5.foto import foto
S = AQ / "saida3"; S.mkdir(exist_ok=True)
K.INPUT["terrain"] = 9
with trava.usar(espera=5400):
    g = driver.Geo5("cantilever_wall").abrir()
    try:
        for quadro, leg, n in (("geometry", "Geometry", 16), ("terrain", "Terrain", 11), ("ff", "FF resistance", 6), ("water", "Water", 5)):
            K.abrir(g, quadro)
            for k in range(n):
                try:
                    K.forma(K.sub(g, leg), k)
                    im = foto(g.main.handle); im.crop((0, 95, 1250, 710)).save(S / f"{quadro}_{k+1:02d}.png")
                    q = K.sub(g, leg)
                    with open(S / "campos.txt", "a", encoding="utf-8") as f:
                        f.write(f"## {quadro} {k+1}\n")
                        for x in q.descendants():
                            if x.is_visible() and x.class_name() in ("TEnvTextInputControl", "TEnvTextInput", "TEnvDropDown", "TEnvCheckBox", "TEnvRadioButton"):
                                f.write(f"{x.class_name()} | {x.window_text()!r} | {x.rectangle()} | {x.is_enabled()}\n")
                    m = g._visivel("TMsgBox")
                    if m is not None: print(quadro, k, " ".join(c.window_text() for c in m.descendants())); g._responder(m, ("OK", "Yes"))
                except Exception: print("FALHOU", quadro, k); traceback.print_exc(limit=-2)
    finally: g.fechar()
print("fim")
