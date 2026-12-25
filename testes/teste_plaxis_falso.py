"""Fluxo inteiro com um PLAXIS falso, sem abrir o programa. Números inventados. Rode: python testes/teste_plaxis_falso.py"""
import json, re, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(R / "testes" / "fakes"), str(R)]
from muro import fluxo
from muro.caso import ErroCaso
from muro.plaxis import motor
from plxscripting import easy
def abrir(p, log): motor._SESSAO.update(senha="x"); return easy.new_server("", 0, "x")
motor.abrir = abrir
base = json.loads((R / "exemplos/exemplo_4m_plaxis.json").read_text(encoding="utf-8"))
dente = dict(k=.25, h=4.0, xx=.5, v1=.8, v2=2.6, x1=.9, x2=.4, x3=.3, s2=15)
with tempfile.TemporaryDirectory() as t:
    fluxo.RESULTADOS = Path(t)
    for nome, k in (("reto", {}), ("água", dict(zw=2.0, zwf=3.4)), ("sem q", dict(q=0)), ("dente, talude, água", dict(forma=7, muro=dente, terreno_tipo=3, terreno={"s": 3, "d": 3}, zw=3.0)),
                    ("desce abaixo da base", dict(terreno_tipo=8, terreno=dict(x1=3.0, x2=4.0, z1=4.6)))):
        x = fluxo.executar({**json.loads(json.dumps(base)), **k, "nome": nome}, programa="plaxis", plaxis=True, log=lambda s: None); p = x["plaxis"]
        h = (Path(x["pasta"]) / "memoria.html").read_text(encoding="utf-8")
        assert p["ok_calculo"] and p["FS"] == 1.7 and p["concreto"]["parede"]["As"] and p["comparacao"], p["erro"]
        assert not [f for f in p["faltou"] if "imagens" not in f], p["faltou"]
        assert len(p["leitura"]["imagens"]) == (2 if nome == "sem q" else 5), p["leitura"]["log_api"]
        assert not re.search("GEO5|Slide|Cantilever|nan", h), nome
        ign = [l for l in json.loads((Path(x["pasta"]) / "plaxis_modelo.json").read_text(encoding="utf-8"))["log_api"] if "ignorado" in l]
        print(nome, [f["fase"] for f in p["fases"]][-3:], "fase inicial:", p["geometria"]["fase_inicial"], ign[:2])
for k, v in (("passo", ""), ("malha", "x"), ("k_tras", 99)):
    d = json.loads(json.dumps(base)); d["plaxis"][k] = v
    try: fluxo.executar(d, programa="plaxis"); raise SystemExit(f"aceitou {k}={v}")
    except ErroCaso: pass
print("fluxo com PLAXIS falso: OK")
