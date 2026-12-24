"""Muro de flexão no PLAXIS 2D.  Sem argumentos: interface no navegador.  --caso x.json: cálculo manual e memória; com --rodar, calcula também no PLAXIS."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--caso")
    ap.add_argument("--rodar", action="store_true")
    ap.add_argument("--porta", type=int, default=8799)
    ap.add_argument("--sem-navegador", action="store_true")
    a = ap.parse_args()
    if a.caso:
        from muro.fluxo import executar
        x = executar(json.loads(Path(a.caso).read_text(encoding="utf-8")), programa="plaxis", plaxis=a.rodar)
        print({k: round(v, 2) for k, v in x["resultado"]["FS"].items()}, "atende" if x["resultado"]["ok_geral"] else "não atende", x["pasta"])
        if x["plaxis"]:
            print("PLAXIS: FS =", x["plaxis"]["FS"], "atende" if x["plaxis"]["ok_geral"] else "não atende", x["plaxis"]["erro"] or "")
        return 0
    from muro.servidor import servir
    servir(a.porta, not a.sem_navegador, "plaxis")


if __name__ == "__main__":
    sys.exit(main())
