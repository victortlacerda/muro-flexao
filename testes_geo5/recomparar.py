"""Refaz as comparações com os relatórios do GEO5 já guardados, sem abrir o GEO5. Uso: python testes_geo5/recomparar.py <pasta>..."""
import sys
from pathlib import Path
AQ = Path(__file__).resolve().parent
src = (AQ / "lote.py").read_text(encoding="utf-8")
pastas = sys.argv[1:]; sys.argv = ["lote", pastas[0]]
exec(compile(src[:src.index("for i, nome in")], str(AQ / "lote.py"), "exec"))
from muro.geo5 import driver as G
for p in pastas:
    for d in sorted((AQ / p).iterdir()):
        rel = d / "cantilever_wall_relatorio.txt"
        if not rel.exists() or d.name not in CASOS: continue
        c = normalizar({**json.loads(json.dumps(B)), **CASOS[d.name], "nome": d.name}); r = calcular(c)
        x = K.ler(G.ler_relatorio(rel))
        R = x["FS_base"] * x["sigma"]
        print(f"\n== {d.name}")
        for l in K.comparar(r, x, R):
            print(f"  {l['nome']:52s}{l['manual']:9.3f}{l['geo5']:9.3f}{(l['manual'] / l['geo5'] - 1) * 100 if l['geo5'] else 0:7.1f}%")
