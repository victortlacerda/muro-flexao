"""Rodada de prova no Cantilever Wall: preenche o exemplo, captura as telas de análise e grava o relatório."""
import sys, json, traceback
from pathlib import Path
AQ = Path(__file__).resolve().parent
sys.path[:0] = [str(AQ.parent)]
from muro.geo5 import trava, cantilever as K
from muro.geo5.foto import foto
from muro.calculo import calcular
from muro.caso import normalizar
S = AQ / sys.argv[1]; S.mkdir(exist_ok=True)
c = normalizar(json.loads((AQ.parent / "exemplos/exemplo_4m.json").read_text(encoding="utf-8")))
R = min(x["R"] for x in calcular(c)["combinacoes"])
with trava.usar(espera=7200):
    g = K.abrir_modulo(c, S)
    def tirar(nome):
        foto(g.main.handle, str(S / f"{nome}.png"))
        with open(S / f"{nome}.txt", "w", encoding="utf-8") as f:
            for w in g.app.windows():
                if not w.is_visible() or w.class_name() == "TApplication": continue
                if w.handle != g.main.handle: foto(w.handle, str(S / f"{nome}_{w.class_name()}.png"))
                f.write(f"## {w.class_name()} {w.window_text()!r}\n")
                for x in w.descendants():
                    if x.is_visible() and (w.handle != g.main.handle or x.rectangle().top > 395):
                        f.write(f"{x.class_name()} | {x.window_text()!r} | {x.rectangle()} | {x.is_enabled()}\n")
    def tenta(nome, f):
        try: f()
        except Exception: print("FALHOU", nome); traceback.print_exc(limit=-3)
        tirar(nome)
    try:
        K.preencher(g, c, tirar)
        tenta("etapa", lambda: K.abrir(g, "stage"))
        tenta("verificacao", lambda: K.abrir(g, "verification"))
        def base():
            q = K.abrir(g, "bearing"); tirar("base0")
            K.lista(K.visiveis(q, "TEnvDropDown")[0], 0)
            K.digitar(K.visiveis(K.sub(g, "Bearing cap."), "TEnvTextInputControl")[0], R)
        tenta("base", base)
        tenta("dim", lambda: K.abrir(g, "dimensioning"))
        for k in range(5):
            tenta(f"dim{k}", lambda: K.lista(K.visiveis(K.sub(g, "Dimensioning"), "TEnvDropDown")[0], k))
        g.exportar_relatorio(S / "relatorio.txt")
        g.salvar_como(S / "exemplo.guz")
    except Exception:
        tirar("erro"); raise
    finally: g.fechar()
print("FIM")
