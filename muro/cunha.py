"""Empuxo ativo com terreno quebrado, pela maior cunha plana (Coulomb), com camadas horizontais, NA e sobrecarga.

Na profundidade z, com φ e c da camada em que z está:
    P(z) = máx em θ de [W·sen(θ − φ) − c·L·cos φ] / cos(θ − φ − δ)
W: peso efetivo da cunha entre o plano vertical, a reta inclinada de θ e o terreno, mais a sobrecarga; L: comprimento da reta.
Com o terreno à esquerda do plano (esq), testa também o plano inclinado de 45° + φ/2 do talão para o lado do muro, com
atrito φ e coesão nele e a terra entre os dois planos presa ao muro, que é o modelo do GEO5. Vale o maior empuxo.
A tensão média de um trecho é ΔP/Δz. Com terreno horizontal e δ = 0, dá exatamente Rankine: Ka·σ'v − 2c·√Ka.
"""
from __future__ import annotations

import math


class Cunha:
    def __init__(self, faixas, q, terreno, m, delta, esq=None):
        """faixas: [(z0, z1, γ efetivo)]; terreno: [(x, z)] com x = 0 no plano; m: dz/dx depois do último ponto."""
        self.q, self.delta = q, delta
        x, z = terreno[-1]
        self.ter = list(terreno) + [(x + 1e4, z + m * 1e4)]
        self.esq = esq and list(esq) + [(esq[-1][0] + 1e4, esq[-1][1])]
        zr = min(p[1] for p in self.ter + (self.esq or [])) - 1.0
        self.nos, S, G, a = [], 0.0, 0.0, zr
        for _, z1, g in faixas:
            if z1 <= a:
                continue
            self.nos.append((a, S, G, g))
            h = z1 - a
            G += S * h + g * h * h / 2
            S += g * h
            a = z1

    def _SG(self, z):
        """Peso acumulado S(z) = ∫γ dz e sua integral G(z)."""
        n = self.nos[0]
        for k in self.nos:
            if k[0] > z:
                break
            n = k
        h = z - n[0]
        return n[1] + n[3] * h, n[2] + n[1] * h + n[3] * h * h / 2

    def _W(self, ter, z, tg):
        """(peso com sobrecarga, x de saída) entre a vertical, a reta de tangente tg e o terreno."""
        x0, z0 = ter[0]
        Wt, G0 = 0.0, self._SG(z)[1]                       # Wt: ∫S ao longo do terreno
        for x1, z1 in ter[1:]:
            f1 = z - x1 * tg - z1
            sai = f1 <= 0
            if sai:
                f0 = z - x0 * tg - z0
                k = f0 / (f0 - f1) if f0 > f1 else 0.0
                x1, z1 = x0 + k * (x1 - x0), z0 + k * (z1 - z0)
            dx = x1 - x0
            if dx > 0:
                Sa, Ga = self._SG(z0)
                if abs(z1 - z0) < 1e-9:
                    Wt += Sa * dx
                else:
                    Wt += (self._SG(z1)[1] - Ga) * dx / (z1 - z0)
            if sai:
                ze = z - x1 * tg
                return (G0 - self._SG(ze)[1]) / tg - Wt + self.q * x1, x1
            x0, z0 = x1, z1
        return None                                        # a reta não sai do terreno (talude mais íngreme que θ)

    def P(self, z, t, tg, f, c, lado=None):
        d = self._W(self.ter, z, tg)
        if d is None:
            return -math.inf
        W, x1 = d
        P = (W * math.sin(t - f) - c * x1 / math.cos(t) * math.cos(f)) / math.cos(t - f - self.delta)
        if lado:                                           # plano inclinado: equilíbrio da cunha inteira
            We, xe = lado
            a, tt = math.pi / 4 + f / 2, math.tan(t - f)
            i = a                                          # a força no plano faz 90° − α + φ = 45° + φ/2 com a horizontal
            coes = c * xe * (math.tan(i) + math.tan(a)) * tt + c * x1 * (1 + tg * tt)
            P = max(P, ((W + We) * tt - coes) / (1 + math.tan(i) * tt) / math.cos(self.delta))
        return P

    def subida(self, z, f, c):
        """tan δ (≤ 0) no plano vertical, no equilíbrio da cunha crítica do plano inclinado: com o terreno descendo atrás do
        muro, a terra puxa o plano vertical para cima. Positivo (para baixo) não é contado, a favor da segurança."""
        lado = self._W(self.esq, z, math.tan(math.pi / 4 + f / 2)) if self.esq else None
        if not lado:
            return 0.0
        melhor = (0.0, 0.0)
        for i in range(1, 400):
            t = f + (math.pi / 2 - f) * i / 400
            d, a, tg, tt = self._W(self.ter, z, math.tan(t)), math.pi / 4 + f / 2, math.tan(t), math.tan(t - f)
            if d is None:
                continue
            W, x1 = d
            H = ((W + lado[0]) * tt - 2 * c * lado[1] * math.tan(a) * tt - c * x1 * (1 + tg * tt)) / (1 + math.tan(a) * tt)
            if H > melhor[0]:
                melhor = (H, W - (H + c * x1) / tt - c * x1 * tg)
        return min(melhor[1] / melhor[0], 0.0) if melhor[0] > 0 else 0.0

    def maxima(self, z, f, c, n=90):
        """(P, θ) da cunha crítica com o vértice na profundidade z."""
        if z <= self.ter[0][1] + 1e-12:
            return 0.0, math.pi / 4 + f / 2
        fim = min(math.pi / 2, math.pi / 2 + f + self.delta) - 1e-4
        ini = max(f + 1e-4, 0.02)
        lado = self._W(self.esq, z, math.tan(math.pi / 4 + f / 2)) if self.esq else None
        F = lambda t: self.P(z, t, math.tan(t), f, c, lado)
        quebras = [math.atan2(z - b, a) for a, b in self.ter[1:-1] if a > 0]
        ts = sorted([ini + (fim - ini) * i / n for i in range(n + 1)] + [q for q in quebras if ini < q < fim])
        vs = [F(t) for t in ts]
        i = max(range(len(ts)), key=vs.__getitem__)
        best = (vs[i], ts[i])
        for a, b in ((ts[max(i - 1, 0)], ts[i]), (ts[i], ts[min(i + 1, len(ts) - 1)])):     # refino de cada lado
            for _ in range(28):
                p, r = a + (b - a) / 3, b - (b - a) / 3
                if F(p) < F(r):
                    a = p
                else:
                    b = r
            t = (a + b) / 2
            best = max(best, (F(t), t))
        return best
