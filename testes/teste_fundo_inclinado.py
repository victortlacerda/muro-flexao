"""Fundo inclinado na capacidade de carga (Vesić):  python testes/teste_fundo_inclinado.py"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from muro import calculo as K      # noqa: E402

nq = lambda f: math.exp(math.pi * math.tan(f)) * math.tan(math.pi / 4 + f / 2) ** 2       # noqa: E731
f = math.radians(30)
Nc = (nq(f) - 1) / math.tan(f)
assert K.fundo_inclinado(30, 0.0, Nc) == (1.0, 1.0)
bq, bc = K.fundo_inclinado(30, math.radians(10), Nc)
assert abs(bq - (1 - math.radians(10) * math.tan(f)) ** 2) < 1e-12 and abs(bc - (bq - (1 - bq) / (Nc * math.tan(f)))) < 1e-12
assert K.fundo_inclinado(30, math.radians(-10), Nc) == (bq, bc)
q0, c0 = K.fundo_inclinado(0, math.radians(10))
assert q0 == 1 and abs(c0 - (1 - 2 * math.radians(10) / (math.pi + 2))) < 1e-12
# o caso φ = 0 é o limite do geral
fp = math.radians(0.01)
assert abs(K.fundo_inclinado(0.01, math.radians(10), (nq(fp) - 1) / math.tan(fp))[1] - c0) < 1e-3
print("fundo inclinado: ok")
