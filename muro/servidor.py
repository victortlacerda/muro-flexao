"""Interface local em http://127.0.0.1:porta (só este computador)."""
from __future__ import annotations

import json
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import croqui, fluxo, formas
from .calculo import calcular
from .caso import CAMADA, CAMPOS, FRENTE, ErroCaso, normalizar

RAIZ = Path(__file__).resolve().parent.parent
ESTATICOS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/vista3d.js": ("vista3d.js", "text/javascript"), "/cotas.js": ("cotas.js", "text/javascript"),
             "/otimizador.js": ("otimizador.js", "text/javascript")}

TEXTOS = {
    "geo5": {"PROGRAMA": "GEO5 2024 Cantilever Wall", "RODAR": "Conferência no GEO5 2024", "BOTAO": "Conferir no GEO5 e gerar memória",
             "AVISO": "O app abre o GEO5 e digita os dados na tela dele. Não use o teclado nem o mouse até terminar."},
    "plaxis": {"PROGRAMA": "PLAXIS 2D", "RODAR": "Modelo no PLAXIS 2D", "BOTAO": "Calcular no PLAXIS e gerar memória",
               "AVISO": "O app abre o PLAXIS 2D, monta o modelo, calcula todas as fases e lê os resultados. Se já houver um PLAXIS aberto, feche antes."},
}
# botão "Verificar estabilidade global": só no programa do GEO5; o módulo fica na pasta slide_global
SLIDE = {"SLIDE": '<section id="s_slide"><h2>Estabilidade global</h2><p><button id="slide-global">Verificar estabilidade global</button></p><small>Monta o modelo do Slide 6.0 com a seção, os solos, a água e as cargas deste projeto e o abre pronto para calcular.</small></section>',
         "SLIDE_JS": '<script src="slide_global.js"></script>'}
PROGRAMA = "geo5"
TAREFA = {"rodando": False, "log": [], "erro": None, "fim": None}      # uma rodada no programa por vez
OTIM = {"rodando": False, "feitos": 0, "total": 0, "inicio": 0.0, "erro": None, "fim": None, "parar": False}   # busca do otimizador
_INICIO = threading.Lock()


def _enxuto(x):
    """O que a tela do PLAXIS mostra (as leituras ponto a ponto ficam na memória e nos arquivos)."""
    return x and {k: x[k] for k in ("ok_calculo", "erro", "msf", "FS", "ok_FS", "u_topo", "ok_u", "concreto", "comparacao", "faltou", "projeto", "ok_geral")}


def _normalizar(d):
    c = normalizar(d)
    if PROGRAMA == "plaxis":
        from .plaxis import entrada, modelo
        modelo.geometria(c, entrada.normalizar(d, c))        # erro de dado ou de contorno aparece já na tela
    return c


def _conferir(d, estudo=None):
    try:
        x = fluxo.executar(d, geo5=PROGRAMA == "geo5", plaxis=PROGRAMA == "plaxis", programa=PROGRAMA, estudo=estudo, log=lambda t: TAREFA["log"].append(str(t)))
        TAREFA["fim"] = {"url": "/memoria/" + Path(x["pasta"]).name, "geo5": x["geo5"], "plaxis": _enxuto(x["plaxis"])}
    except Exception as e:  # noqa: BLE001
        TAREFA["erro"] = str(e) or type(e).__name__
    finally:
        TAREFA["rodando"] = False


def _otimizar(d):
    from . import otimizador
    try:
        OTIM["fim"] = otimizador.buscar(d, lambda f, t: OTIM.update(feitos=f, total=t), lambda: OTIM["parar"])
    except otimizador.Parado:
        OTIM["erro"] = "Busca parada."
    except Exception as e:  # noqa: BLE001
        OTIM["erro"] = str(e) or type(e).__name__
    finally:
        OTIM["rodando"] = False


def _estudo(d):
    """Resultado do otimizador para a memória, se o usuário pediu e se os outros dados do projeto não mudaram."""
    if not d.get("incluir_estudo"):
        return None
    from . import otimizador
    if not OTIM["fim"] or OTIM["fim"]["chave"] != otimizador.chave(d):
        raise ErroCaso("Os dados do projeto mudaram depois da busca do otimizador. Compare as opções de novo ou desmarque a inclusão do estudo na memória")
    return OTIM["fim"]


class Tratador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _envia(self, b, tipo="application/json", cod=200):
        if not isinstance(b, bytes):
            # JSON não tem infinito: vai como null e a tela mostra ∞
            b = json.dumps(json.loads(json.dumps(b), parse_constant=lambda _: None), ensure_ascii=False).encode("utf-8")
        self.send_response(cod)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _local(self):
        """Recusa pedidos vindos de outros sites abertos no navegador."""
        porta = self.server.server_address[1]
        ok = {f"127.0.0.1:{porta}", f"localhost:{porta}"}
        o = self.headers.get("Origin")
        return self.headers.get("Host") in ok and (o is None or urlparse(o).netloc in ok)

    def do_GET(self):
        p = urlparse(self.path).path
        if not self._local():
            return self.send_error(403)
        if p in ESTATICOS:
            nome, tipo = ESTATICOS[p]
            b = (RAIZ / "interface" / nome).read_text(encoding="utf-8")
            if nome == "index.html":
                for k, v in {**TEXTOS[PROGRAMA], **(SLIDE if PROGRAMA == "geo5" else dict.fromkeys(SLIDE, ""))}.items():
                    b = b.replace("{{" + k + "}}", v)
            return self._envia(b.encode("utf-8"), tipo)
        if p == "/slide_global.js" and PROGRAMA == "geo5":
            import slide_global
            return self._envia(slide_global.tela(), "text/javascript")
        if p == "/api/campos":
            px, campos, frente, campos_t = None, CAMPOS, FRENTE, formas.CAMPOS_T
            if PROGRAMA == "plaxis":
                from .plaxis import entrada as EP
                campos, frente, px = EP.CAMPOS_PX, EP.FRENTE_PX, {"campos": EP.PX, "grupos": EP.GRUPOS, "opcoes": EP.OPCOES}
                campos_t = {k: (a, b, s.replace(", como na tabela do GEO5", "")) for k, (a, b, s) in campos_t.items()}
            ex = json.loads((RAIZ / ("exemplos/exemplo_4m_plaxis.json" if px else "exemplos/exemplo_4m.json")).read_text(encoding="utf-8"))
            return self._envia({"campos": campos, "camada": CAMADA, "exemplo": ex, "frente": frente, "plaxis": px, "campos_muro": formas.CAMPOS, "campos_terreno": campos_t,
                                "muros": {n: dict(nome=v[0], campos=v[1], fig=croqui.figura_forma(n)) for n, v in formas.MUROS.items()},
                                "terrenos": {n: dict(nome=v[0], campos=v[1], fig=croqui.figura_terreno(n)) for n, v in formas.TERRENOS.items()}})
        if p == "/api/rodada":
            return self._envia(TAREFA)
        if p == "/api/otimizador":
            return self._envia({**OTIM, "segundos": time.time() - OTIM["inicio"]})
        if p.startswith("/memoria/"):
            arq = (fluxo.RESULTADOS / unquote(p[9:]) / "memoria.html").resolve()
            if arq.is_relative_to(fluxo.RESULTADOS.resolve()) and arq.is_file():
                return self._envia(arq.read_bytes(), "text/html")
        self.send_error(404)

    def do_POST(self):
        if not self._local():
            return self.send_error(403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            p = urlparse(self.path).path
            if p == "/api/calcular":
                c = _normalizar(d)
                r = calcular(c)
                return self._envia({"resultado": r, "croqui": croqui.secao(c, r), "cena": croqui.cena(c)})
            if p == "/api/rodar":
                estudo = _estudo(d)
                _normalizar(d)                               # erro de entrada aparece antes de abrir o programa
                with _INICIO:
                    if TAREFA["rodando"]:
                        return self._envia({"erro": "Já há uma rodada em andamento"}, cod=409)
                    TAREFA.update(rodando=True, log=[], erro=None, fim=None)
                threading.Thread(target=_conferir, args=(d, estudo), daemon=True).start()
                return self._envia(TAREFA)
            if p == "/api/otimizar":
                from . import otimizador
                otimizador.preparar(d)                       # erro de entrada aparece antes de começar
                with _INICIO:
                    if OTIM["rodando"]:
                        return self._envia({"erro": "Já há uma busca em andamento"}, cod=409)
                    OTIM.update(rodando=True, feitos=0, total=0, inicio=time.time(), erro=None, fim=None, parar=False)
                threading.Thread(target=_otimizar, args=(d,), daemon=True).start()
                return self._envia({"ok": True})
            if p == "/api/otimizador/parar":
                OTIM["parar"] = True
                return self._envia({"ok": True})
            if p == "/api/slide_global" and PROGRAMA == "geo5":
                import slide_global
                from . import para_slide
                return self._envia(slide_global.atender(d, para_slide, fluxo.RESULTADOS))
            if p == "/api/memoria":
                return self._envia({"url": "/memoria/" + Path(fluxo.executar(d, programa=PROGRAMA, estudo=_estudo(d))["pasta"]).name})
        except (ErroCaso, ValueError, TypeError, AttributeError) as e:
            return self._envia({"erro": str(e)}, cod=400)
        self.send_error(404)


class Servidor(ThreadingHTTPServer):
    """No Windows, SO_REUSEADDR deixa dois programas na mesma porta e o navegador fala com o errado."""
    allow_reuse_address = False


def servir(porta=8791, abrir=True, programa="geo5"):
    global PROGRAMA
    PROGRAMA = programa
    for p in range(porta, porta + 20):
        try:
            srv = Servidor(("127.0.0.1", p), Tratador)
            porta = p
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"Não há porta livre a partir de {porta}")
    url = f"http://127.0.0.1:{porta}/"
    print(f"Muro de flexão: {url} (feche esta janela para encerrar)")
    if abrir:
        webbrowser.open(url)
    srv.serve_forever()
