"""Trava do GEO5 compartilhado: criação exclusiva do arquivo; apaga só a própria."""
import contextlib, os, time
ARQ = r"C:\Users\User\geo5_testes\GEO5_EM_USO.lock"
@contextlib.contextmanager
def trava(espera=480):
    t0 = time.time()
    while True:
        try:
            fd = os.open(ARQ, os.O_CREAT | os.O_EXCL | os.O_WRONLY); break
        except FileExistsError:
            if time.time() - t0 > espera: raise SystemExit("GEO5 em uso: " + open(ARQ, encoding="utf-8").read())
            time.sleep(5)
    os.write(fd, f"muro-flexao {time.strftime('%Y-%m-%d %H:%M:%S')} pid {os.getpid()}".encode()); os.close(fd)
    try: yield
    finally: os.remove(ARQ)
