"""Abre o PLAXIS 2D, roda o caso e junta os resultados com o cálculo manual e o dimensionamento."""
from __future__ import annotations

import csv
import io
import json
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

from ..concreto import secao
from . import esforcos, extrair, modelo

_SESSAO = {}                                                 # o PLAXIS aberto por este app: processo, porta e senha


class ErroMotor(RuntimeError):
    pass


def _abertos():
    """PIDs dos PLAXIS Input que são janela principal (os filhos do navegador embutido não contam)."""
    s = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Plaxis2DXInput.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace").stdout
    return {int(l[1]) for l in csv.reader(io.StringIO(s)) if len(l) > 1 and l[1].isdigit()}


def _livre(porta):
    for p in range(porta, porta + 40):
        with socket.socket() as s:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):       # sem isto o Windows deixa dois programas na mesma porta
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                s.bind(("0.0.0.0", p))
                return p
            except OSError:
                continue
    raise ErroMotor(f"Não há porta livre a partir de {porta}")


def _biblioteca(pasta):
    try:                                                     # a pasta do PLAXIS traz outra versão do matplotlib: a deste Python entra antes
        import matplotlib.pyplot  # noqa: F401
    except ImportError:
        pass
    if not Path(pasta).is_dir():
        raise ErroMotor(f"Não achei a pasta do Python do PLAXIS: {pasta}")
    if pasta not in sys.path:
        sys.path.append(pasta)


def abrir(p, log):
    """Conecta no PLAXIS deste app ou abre um novo. Nunca usa um PLAXIS que já estava aberto: começar um projeto nele
    descartaria o que não foi salvo."""
    _biblioteca(p["python"])
    from .api import conectar
    if _SESSAO and _SESSAO["proc"].poll() is None:
        return conectar(_SESSAO["porta"], _SESSAO["senha"])
    _SESSAO.clear()
    if _abertos():
        raise ErroMotor("Já há um PLAXIS 2D aberto. Salve o seu trabalho, feche o PLAXIS e tente de novo; o app abre o dele.")
    if not Path(p["exe"]).is_file():
        raise ErroMotor(f"Não achei o PLAXIS: {p['exe']}")
    porta, senha = _livre(p["porta"]), secrets.token_urlsafe(16)
    log("Abrindo o PLAXIS 2D")
    flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    _SESSAO.update(proc=subprocess.Popen([p["exe"], f"--AppServerPort={porta}", f"--AppServerPassword={senha}"], creationflags=flags), porta=porta, senha=senha)
    fim, erro = time.time() + 180, None
    while time.time() < fim:
        if _SESSAO["proc"].poll() is not None:
            _SESSAO.clear()
            raise ErroMotor("O PLAXIS fechou ao abrir. Confira a licença abrindo o programa pelo menu Iniciar.")
        try:
            s_i, g_i = conectar(porta, senha)
            s_i.new()                                        # confirma que o servidor responde (sem projeto, g_i dá erro)
            return s_i, g_i
        except Exception as e:  # noqa: BLE001 - servidor ainda subindo
            erro = e
            time.sleep(3)
    raise ErroMotor(f"O PLAXIS abriu, mas o servidor de scripts não respondeu em 3 minutos ({type(erro).__name__})")


def _ruptura_local(cv):
    """Na ruptura do muro, o topo continua andando no patamar. Se ele para, o que rompeu foi um pedaço de solo longe do muro."""
    if len(cv) < 8:
        return None
    meio, fim = cv[len(cv) // 2][0], cv[-1][0]
    return abs(fim - meio) < .05 * max(abs(meio), 1e-9) or _mudou(cv) is not None


def _mudou(cv):
    """Maior ΣMsf com o muro ainda andando, se no fim da curva o valor caiu para outro patamar em que o topo quase não anda; senão, None.
    Patamar final: os últimos passos a até 1% do último valor."""
    fim, i = cv[-1], len(cv) - 1
    while i > 0 and abs(cv[i - 1][1] / fim[1] - 1) <= .01:
        i -= 1
    antes = max((m for _, m in cv[:i]), default=0)
    if len(cv) - i >= 3 and antes > 1.01 * fim[1] and abs(fim[0] - cv[i][0]) < .05 * abs(fim[0]):
        return antes
    return None


def montar(c, p, r, info, lei):
    """Resultado final: FS, deslocamentos, esforços, armaduras e comparação com o cálculo manual."""
    geo = info["geometria"]
    fases = {f["fase"]: f for f in info["fases"]}
    x = {"ok_calculo": info["ok"], "erro": info.get("erro"), "fases": info["fases"], "tempo_s": info.get("tempo_s"), "leitura": lei, "casos": {}, "faltou": lei["faltou"]}
    msf = {n: f["SumMsf"] for n, f in fases.items() if "safety" in n and f["resultado"] in ("1", "OK", "True") and f.get("SumMsf")}
    x["msf"], x["FS"] = msf, min(msf.values()) if msf else None
    esperadas = sum("safety" in n for n in fases)
    x["ok_FS"] = None if len(msf) < esperadas else x["FS"] >= p["FS_msf"]
    x["patamar"], x["local"], x["antes"] = {}, {}, {}
    for n, cv in lei["curvas"].items():
        fim = [m for _, m in (cv or [])[-4:]]
        x["patamar"][n] = (max(fim) - min(fim)) / max(fim) <= .01 if len(fim) >= 3 else None
        x["local"][n] = _ruptura_local(cv) if x["patamar"][n] else None
        x["antes"][n] = _mudou(cv) if x["local"][n] else None
    finais = [n for n in lei["contato"]]
    us = [lei["deslocamentos"][n]["topo"]["ux"] for n in finais if lei["deslocamentos"].get(n)]
    x["u_topo"] = max(us, key=abs) if us else None
    x["ok_u"] = None if p["u_max"] is None or x["u_topo"] is None else abs(x["u_topo"]) <= p["u_max"]
    for n, con in lei["contato"].items():
        if con:
            x["casos"][n] = esforcos.calcular(c, geo, con)
    conc = {}
    for caso, e in x["casos"].items():
        for k, s in e["secoes"].items():
            atual = conc.get(k)
            if atual is None or abs(s["Mk"]) > abs(atual["Mk"]):
                conc[k] = dict(s, caso=caso, Vmax=max(abs(s["Vk"]), abs(atual["Vmax"]) if atual else 0))
            else:
                atual["Vmax"] = max(atual["Vmax"], abs(s["Vk"]))
    x["concreto"] = {}
    for k, s in conc.items():
        fac = ("do lado da terra" if s["Mk"] > 0 else "do lado da frente") if k.startswith("parede") else ("inferior" if s["Mk"] > 0 else "superior")
        x["concreto"][k] = dict(secao(c, s["h"], s["Mk"], s["Vmax"]), nome=s["nome"], caso=s["caso"], Nk=s["Nk"], face_tracionada=fac)
    x["comparacao"] = comparar(c, r, x)
    x["ok_geral"] = bool(info["ok"] and x["ok_FS"] and x["ok_u"] is not False and x["concreto"] and all(s["ok"] for s in x["concreto"].values()))
    return x


def comparar(c, r, x):
    """Cálculo manual e PLAXIS na mesma situação de sobrecarga."""
    out = []
    for n, e in x["casos"].items():
        cb = next(k for k in r["combinacoes"] if k["com_q"] == (not n.endswith("atras")))
        rot = "" if len(x["casos"]) == 1 else (" (q só atrás do talão)" if n.endswith("atras") else " (q em todo o terreno)")
        b = e["base"]
        out += [{"nome": "Força vertical na base (kN/m)" + rot, "manual": cb["V"] + cb["U"], "plaxis": b["V"]},
                {"nome": "Força horizontal na base (kN/m)" + rot, "manual": cb["Hs"] - r["empuxos"]["frente"]["F"], "plaxis": b["H"]},
                {"nome": "Força do solo da frente (kN/m)" + rot, "manual": r["empuxos"]["frente"]["F"], "plaxis": b["frente"]},
                {"nome": "Excentricidade e (m)" + rot, "manual": cb["e"], "plaxis": b["e"]}]
    for k, s in x["concreto"].items():
        if k in r["concreto"]:
            m = r["concreto"][k]
            out.append({"nome": f"{s['nome']}: M característico (kN·m/m)", "manual": abs(m["Mk"]), "plaxis": abs(s["Mk"])})
            out.append({"nome": f"{s['nome']}: As (cm²/m)", "manual": m["As"], "plaxis": s["As"]})
    return out


def rodar(c, p, r, pasta, log=print):
    s_i, g_i = abrir(p, log)
    info = modelo.rodar(s_i, g_i, c, p, pasta, log)
    if not info.get("fases"):
        raise ErroMotor("O PLAXIS recusou o modelo: " + info.get("erro", "sem mensagem"))
    try:
        lei = extrair.extrair(g_i, _SESSAO.get("senha", ""), info, pasta, log)
    except Exception as e:  # noqa: BLE001 - com erro na leitura, o FS e o aviso de fase ainda valem
        lei = {"deslocamentos": {}, "contato": {}, "curvas": {}, "superficie": {}, "imagens": [], "faltou": [f"Output: {type(e).__name__}: {str(e)[:250]}"]}
    x = montar(c, p, r, info, lei)
    x["geometria"], x["pasta"], x["projeto"] = info["geometria"], str(pasta), info["projeto"]
    (Path(pasta) / "plaxis_resultado.json").write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8")
    return x
