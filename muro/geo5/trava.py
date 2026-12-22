"""Trava para dois programas não usarem o GEO5 ao mesmo tempo (a tela e a área de transferência são uma só)."""
from __future__ import annotations

import os
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

APP = "muro-flexao"
_COMUM = Path.home() / "geo5_testes"
ARQ = (_COMUM if _COMUM.exists() else Path(tempfile.gettempdir())) / "GEO5_EM_USO.lock"


def _morta():
    """A trava é deste app e o processo que a criou já terminou (rodada interrompida)."""
    try:
        t = ARQ.read_text(encoding="utf-8", errors="replace").split()
        if not t or t[0] != APP or "pid" not in t:
            return False
        pid = t[t.index("pid") + 1]
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, errors="replace").stdout
        return pid not in r
    except (OSError, IndexError):
        return False


@contextmanager
def usar(log=print, espera=1800):
    t0, avisou = time.time(), False
    while True:
        try:
            fd = os.open(ARQ, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if _morta():
                ARQ.unlink(missing_ok=True)
                continue
            if not avisou:
                log(f"Outro programa está usando o GEO5; esperando ele terminar ({ARQ.read_text(errors='replace').strip()})")
                avisou = True
            if time.time() - t0 > espera:
                raise RuntimeError(f"O GEO5 continua em uso por outro programa. Se nenhum estiver rodando, apague {ARQ}") from None
            time.sleep(0.5)
    try:
        os.write(fd, f"{APP} {time.strftime('%d/%m/%Y %H:%M:%S')} pid {os.getpid()}".encode())
        os.close(fd)
        yield
    finally:
        ARQ.unlink(missing_ok=True)
