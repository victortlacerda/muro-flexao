from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import memoria
from .calculo import calcular
from .caso import normalizar

RAIZ = Path(__file__).resolve().parent.parent
RESULTADOS = RAIZ / "resultados"


def executar(entrada):
    """Cálculo manual e memória. Grava em resultados/<data>_<nome>/."""
    c = normalizar(entrada)
    r = calcular(c)
    pasta = RESULTADOS / (time.strftime("%Y%m%d_%H%M%S_") + (re.sub(r"[^\w\-]+", "_", c["nome"]).strip("_")[:60] or "muro"))
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "entrada.json").write_text(json.dumps(entrada, ensure_ascii=False, indent=1), encoding="utf-8")
    (pasta / "resultado.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    (pasta / "memoria.html").write_text(memoria.html(c, r), encoding="utf-8")
    return {"caso": c, "resultado": r, "pasta": str(pasta)}
