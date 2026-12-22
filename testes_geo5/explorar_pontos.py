"""Mapeia a tabela do terreno por pontos (forma 11) e prova o preenchimento das barras."""
import sys
from pathlib import Path
src = (Path(__file__).resolve().parent / "rodada_exemplo.py").read_text(encoding="utf-8")
src = src[:src.index("        K.preencher(g, c, tirar)")].replace("Path(__file__)", "Path(%r)" % str(Path(__file__).resolve().parent / "rodada_exemplo.py"))
exec(compile(src + '''        r = calcular(c)
        K.geometria(g, c["forma"], c["muro"]); K.material(g, c); K.fundacao(g, c)
        K.frente(g, c)
        K.abrir(g, "verification")
        tenta("barras", lambda: K.armaduras(g, c, r, tirar))
        def pontos():
            q = K.abrir(g, "terrain"); K.forma(q, 10); tirar("pontos0")
            bs = [b for b in K.visiveis(K.sub(g, "Terrain"), "TEnvButton")]
            for b in bs: print(repr(b.window_text()), b.rectangle(), b.is_enabled())
            baixo = [b for b in bs if b.is_enabled() and b.rectangle().top > min(x.rectangle().top for x in bs) + 30]
            if baixo:
                baixo[0].click(); time.sleep(1.5); tirar("pontos1")
                m = [w for w in g.app.windows() if w.is_visible() and w.class_name().startswith("TFm") and w.handle != g.main.handle]
                for w in m:
                    print(w.class_name(), w.window_text())
                    for x in K.visiveis(w, "TEnvButton"):
                        if "ancel" in x.window_text(): x.click(); break
        tenta("pontos", pontos)
    except Exception:
        tirar("erro"); raise
    finally: g.fechar()
print("FIM")
''', "explorar", "exec"), dict(globals(), time=__import__("time")))
