import sys, time, json, traceback
from pathlib import Path
AQ = Path(__file__).resolve().parent
sys.path[:0] = [str(AQ), str(AQ.parent), r"C:\Users\User\geo5_testes"]
from trava import trava
from foto import foto
from muro.geo5 import driver, modelo, cantilever as K
from muro.caso import normalizar
S = AQ / "saida2"; S.mkdir(exist_ok=True)
c = normalizar(json.loads((AQ.parent / "exemplos/exemplo_4m.json").read_text(encoding="utf-8")))
modelo.gerar_xml(dict(c, L=c["H"]), S / "p.xml")
def despejar(g, nome):
    foto(g.main.handle, str(S / f"{nome}.png"))
    with open(S / f"{nome}.txt", "w", encoding="utf-8") as f:
        for w in g.app.windows():
            if not w.is_visible() or w.class_name() == "TApplication": continue
            if w.handle != g.main.handle: foto(w.handle, str(S / f"{nome}_{w.class_name()}.png"))
            f.write(f"## {w.class_name()} {w.window_text()!r} {w.rectangle()}\n")
            for x in w.descendants():
                if x.is_visible() and (w.handle != g.main.handle or x.rectangle().top > 395):
                    f.write(f"{x.class_name()} | {x.window_text()!r} | {x.rectangle()} | {x.is_enabled()}\n")
def passo(g, nome, f):
    try: f()
    except Exception: print("FALHOU", nome); traceback.print_exc(limit=-3)
    despejar(g, nome)
with trava(3000):
    g = driver.Geo5("sheeting_check").abrir()
    try: g.importar_xml(S / "p.xml"); g.copiar_dados()
    finally: g.fechar()
    g = driver.Geo5("cantilever_wall").abrir()
    try:
        g.colar_dados_novo()
        def geo():
            campos, s = K.geometria(g, c); print("campos", sorted(campos))
            despejar(g, "geo_a")
            K.digitar(campos[(2, 1)], s)
        passo(g, "geo_b", geo)
        def dialogo_concreto():
            K.abrir(g, "material"); q = K.sub(g, "Material")
            K.digitar(K.visiveis(q, "TEnvTextInputControl")[0], c["gamma_conc"])
            [b for b in K.visiveis(q, "TEnvButton") if b.window_text() == "&User def."][0].click(); time.sleep(1.5)
        passo(g, "mat", dialogo_concreto)
        def cancelar():
            for w in g.app.windows():
                if w.is_visible() and w.handle != g.main.handle and w.class_name() != "TApplication":
                    b = [x for x in K.visiveis(w, "TEnvButton") if "Cancel" in x.window_text()]
                    if b: b[0].click(); time.sleep(1)
        cancelar()
        for k in (1, 2):
            passo(g, f"fund_{k}", lambda: (K.abrir(g, "foundation"), K.lista(K.visiveis(K.sub(g, "Foundation"), "TEnvDropDown")[0], k)))
        passo(g, "fund_0", lambda: K.lista(K.visiveis(K.sub(g, "Foundation"), "TEnvDropDown")[0], 0))
        for k in (1, 2, 3, 0):
            passo(g, f"agua_{k}", lambda: (K.abrir(g, "water"), K.forma(K.sub(g, "Water"), k)))
        passo(g, "ff_1", lambda: (K.abrir(g, "ff"), K.forma(K.sub(g, "FF resistance"), 1)))
        for a in ("verification", "bearing", "dimensioning"):
            passo(g, a, lambda: K.abrir(g, a))
        g.exportar_relatorio(S / "relatorio.txt")
        g.salvar_como(S / "exemplo.guz")
    finally: g.fechar()
