"""Encerra uma rodada DESTE app pelo PID gravado na trava e fecha com calma o GEO5 que ela abriu (filhos do PID)."""
import subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32con, win32gui, win32process
from muro.geo5 import trava
t = trava.ARQ.read_text().split()
assert t[0] == "muro-flexao", t
pid = int(t[-1])
fil = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}').ProcessId"], capture_output=True, text=True).stdout.split()
subprocess.run(["taskkill", "/F", "/PID", str(pid)])
def js(p):
    o = []; win32gui.EnumWindows(lambda h, _: o.append(h) if win32process.GetWindowThreadProcessId(h)[1] == p and win32gui.IsWindowVisible(h) else None, None); return o
for p in map(int, fil):
    for _ in range(20):
        hs = js(p)
        if not hs: break
        for h in hs:
            c = win32gui.GetClassName(h)
            if c == "TApplication": continue
            k = []; win32gui.EnumChildWindows(h, lambda x, _: k.append(x), None)
            n = [x for x in k if win32gui.GetWindowText(x).replace("&", "") == "No"] if c == "TMsgBox" else []
            if n:
                win32gui.PostMessage(n[0], win32con.WM_LBUTTONDOWN, 1, 0x50005); win32gui.PostMessage(n[0], win32con.WM_LBUTTONUP, 0, 0x50005)
            elif win32gui.IsWindowEnabled(h): win32gui.PostMessage(h, win32con.WM_CLOSE, 0, 0)
        time.sleep(1)
    print(p, "aberto" if js(p) else "fechado")
trava.ARQ.unlink(missing_ok=True)
