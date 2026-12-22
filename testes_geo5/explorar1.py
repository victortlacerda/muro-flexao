import sys, time, json
from pathlib import Path
AQ = Path(__file__).resolve().parent
sys.path[:0] = [str(AQ), str(AQ.parent), r"C:\Users\User\empuxos-de-terra", r"C:\Users\User\geo5_testes"]
from muro.geo5 import trava
from muro.geo5.foto import foto
from muro.geo5 import driver, modelo
from empuxos import caso as C
S = AQ / "saida"; S.mkdir(exist_ok=True)
c = C.normalizar({"nome":"t","camadas":[{"nome":"Areia siltosa","espessura":3.0,"gamma":18,"gamma_sat":20,"phi":30,"c":5,"E":30,"nu":.3},{"nome":"Residual","espessura":10,"gamma":19,"gamma_sat":20,"phi":32,"c":10,"E":40,"nu":.3}],"H":4.0,"L":4.5,"q":10.0,"zw":None})
modelo.gerar_xml(c, S / "p.xml")
def despejar(g, nome):
    foto(g.main.handle, str(S / f"{nome}.png"))
    with open(S / f"{nome}.txt", "w", encoding="utf-8") as f:
        for w in g.app.windows():
            if not w.is_visible(): continue
            f.write(f"## {w.class_name()} {w.window_text()!r} {w.rectangle()}\n")
            for x in w.descendants():
                if x.is_visible(): f.write(f"{x.class_name()} | {x.window_text()!r} | {x.rectangle()} | {x.is_enabled()}\n")
with trava.usar(espera=5400):
    g = driver.Geo5("sheeting_check").abrir()
    try: g.importar_xml(S / "p.xml"); g.copiar_dados()
    finally: g.fechar()
    g = driver.Geo5("cantilever_wall").abrir()
    try:
        g.colar_dados_novo()
        for menu, n in (("%i", "input"), ("%a", "analysis")):
            g._menu([menu], g._popup_aberto)
            import win32gui, win32process, ctypes
            hs = []
            win32gui.EnumWindows(lambda h, _: hs.append(h) if win32gui.GetClassName(h) == "#32768" and win32gui.IsWindowVisible(h) else None, None)
            for h in hs:
                m = win32gui.SendMessage(h, 0x01E1, 0, 0); foto(h, str(S / f"menu_{n}.png"))
                for k in range(win32gui.GetMenuItemCount(m)):
                    b = ctypes.create_unicode_buffer(200); ctypes.windll.user32.GetMenuStringW(m, k, b, 200, 0x400); print(n, k, repr(b.value))
            g.main.type_keys("{ESC}{ESC}", set_foreground=True); time.sleep(.6)
        for k in range(1, 21):
            g._menu(["%i"], g._popup_aberto); g.main.type_keys("{DOWN}" * k + "{ENTER}", set_foreground=True); time.sleep(1.2)
            if g._modais(): print(k, g._modais()); break
            despejar(g, f"in_{k:02d}")
        g.salvar_como(S / "colado.guz")
    finally: g.fechar()
