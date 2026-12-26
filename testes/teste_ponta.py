"""Momento na ponta contra valores lidos em relatórios do Cantilever Wall. Uso: python testes/teste_ponta.py"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from muro.calculo import calcular  # noqa: E402
from muro.caso import normalizar  # noqa: E402

B = json.loads((RAIZ / "exemplos/exemplo_4m.json").read_text(encoding="utf-8"))
DENTE = {"forma": 7, "phi_barra": 12.5, "cob": 0.04, "hf": 0.7,
         "muro": {"k": 0.2, "h": 3.6, "xx": 0.3, "v1": 1.2, "v2": 2.8, "s2": 18.0, "x1": 0.9, "x2": 0.4, "x3": 0.0}}
for nome, muda, geo5 in (("exemplo", {}, 26.2), ("dente no fim do talão, resultante do lado do talão", DENTE, 60.28)):
    r = calcular(normalizar({**B, **muda}))
    S = r["concreto"]
    m = abs(S["ponta"]["Mk"])
    assert -0.02 < m / geo5 - 1 < 0.05, (nome, m, geo5)
    assert m + abs(S["talao"]["Mk"]) >= abs(S["parede"]["Mk"]) - 1e-6, nome
    print(f"{nome}: ponta {m:.1f} kN·m/m, GEO5 {geo5}")
print("ponta: ok")
