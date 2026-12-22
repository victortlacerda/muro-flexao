"""Interface local em http://127.0.0.1:porta (só este computador)."""
from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import croqui, fluxo, formas
from .calculo import calcular
from .caso import CAMADA, CAMPOS, FRENTE, ErroCaso, normalizar

RAIZ = Path(__file__).resolve().parent.parent
ESTATICOS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/vista3d.js": ("vista3d.js", "text/javascript"), "/cotas.js": ("cotas.js", "text/javascript")}

TAREFA = {"rodando": False, "log": [], "erro": None, "fim": None}      # uma conferência no GEO5 por vez
_INICIO = threading.Lock()


def _conferir(d):
    try:
        x = fluxo.executar(d, geo5=True, log=lambda t: TAREFA["log"].append(str(t)))
        TAREFA["fim"] = {"url": "/memoria/" + Path(x["pasta"]).name, "geo5": x["geo5"]}
    except Exception as e:  # noqa: BLE001
        TAREFA["erro"] = str(e) or type(e).__name__
    finally:
        TAREFA["rodando"] = False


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
            return self._envia((RAIZ / "interface" / nome).read_bytes(), tipo)
        if p == "/api/campos":
            ex = json.loads((RAIZ / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
            return self._envia({"campos": CAMPOS, "camada": CAMADA, "exemplo": ex, "frente": FRENTE, "campos_muro": formas.CAMPOS, "campos_terreno": formas.CAMPOS_T,
                                "muros": {n: dict(nome=v[0], campos=v[1], fig=croqui.figura_forma(n)) for n, v in formas.MUROS.items()},
                                "terrenos": {n: dict(nome=v[0], campos=v[1], fig=croqui.figura_terreno(n)) for n, v in formas.TERRENOS.items()}})
        if p == "/api/geo5":
            return self._envia(TAREFA)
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
                c = normalizar(d)
                r = calcular(c)
                return self._envia({"resultado": r, "croqui": croqui.secao(c, r), "cena": croqui.cena(c)})
            if p == "/api/geo5":
                normalizar(d)                                # erro de entrada aparece antes de abrir o GEO5
                with _INICIO:
                    if TAREFA["rodando"]:
                        return self._envia({"erro": "Já há uma conferência no GEO5 em andamento"}, cod=409)
                    TAREFA.update(rodando=True, log=[], erro=None, fim=None)
                threading.Thread(target=_conferir, args=(d,), daemon=True).start()
                return self._envia(TAREFA)
            if p == "/api/memoria":
                return self._envia({"url": "/memoria/" + Path(fluxo.executar(d)["pasta"]).name})
        except (ErroCaso, ValueError, TypeError, AttributeError) as e:
            return self._envia({"erro": str(e)}, cod=400)
        self.send_error(404)


def servir(porta=8791, abrir=True):
    srv = ThreadingHTTPServer(("127.0.0.1", porta), Tratador)
    url = f"http://127.0.0.1:{porta}/"
    print(f"Muro de flexão: {url} (feche esta janela para encerrar)")
    if abrir:
        webbrowser.open(url)
    srv.serve_forever()
