"""Gemelo digital del HOMBRO: modelo fisico (con gravedad) + red neuronal que corrige lo que el modelo no explica,
y una copia en Python del control del firmware (PID de mando_brazo / ensayo_hombro y el modo "contando").

Modelo (angulo th en grados desde la vertical, velocidad w en grados/s, PWM u; u == 0 es freno en corto):
    empuje   = K * u_ef + g1*sin(th) + g2*cos(th)          u_ef = signo(u) * max(|u| - u0, 0)
    acel     = empuje - (b [+ bf si freno]) * w - c * tanh(w / 5)
    Si esta casi parado y |empuje| <= c, se queda parado (la reductora no se deja mover).
    gemelo + red:   acel += red(w, u, freno, sin th, cos th)

Solo necesita numpy (y matplotlib para las graficas). Lo usa ensayo_hombro.py.
"""
import json
import numpy as np

DT = 0.005
NOMBRES = ["K", "b", "c", "u0", "bf", "g1", "g2"]
INICIALES = {"K": 8.0, "b": 15.0, "c": 50.0, "u0": 15.0, "bf": 30.0, "g1": 20.0, "g2": 0.0}
V_MIN = 5.0          # grados/s: parado y frenado -> la red no actua


# ------------------------------------------------------------------ modelo vectorizado
def simular(p, U, TH0, W0, red=None, sub=2):
    """Simula muchas series a la vez. U: (n, L) PWM. Devuelve angulos (n, L) y velocidades (n, L)."""
    K, b, c, u0, bf, g1, g2 = p
    n, L = U.shape
    th, w = np.array(TH0, float).copy(), np.array(W0, float).copy()
    A, V = np.empty((n, L)), np.empty((n, L))
    h = DT / sub
    freno = U == 0
    u_ef = np.sign(U) * np.maximum(np.abs(U) - u0, 0.0)
    for k in range(L):
        A[:, k], V[:, k] = th, w
        corr = 0.0
        if red is not None:
            corr = red(entradas(w, U[:, k], th))
            corr = np.where((np.abs(w) < V_MIN) & freno[:, k], 0.0, corr)
        amort = np.where(freno[:, k], b + bf, b)
        for _ in range(sub):
            r = np.radians(th)
            emp = K * u_ef[:, k] + g1 * np.sin(r) + g2 * np.cos(r)
            pegado = (np.abs(w) < 2.0) & (np.abs(emp + corr) <= c)
            a = emp + corr - amort * w - c * np.tanh(w / 5.0)
            wn = np.where(pegado, 0.0, w + a * h)
            wn = np.where((w * wn < 0) & (np.abs(emp + corr) <= c), 0.0, wn)   # el rozamiento no invierte el giro
            th = th + 0.5 * (w + wn) * h
            w = wn
    return A, V


# ------------------------------------------------------------------ red neuronal (numpy)
def entradas(w, u, th):
    w, u, th = np.atleast_1d(w), np.atleast_1d(u).astype(float), np.atleast_1d(th)
    r = np.radians(th)
    return np.stack([w / 100.0, u / 160.0, (u == 0).astype(float), np.sin(r), np.cos(r)], axis=1)


class MLP:
    def __init__(self, n_in=5, ocultas=(16, 16), semilla=0):
        g = np.random.default_rng(semilla); tam = [n_in, *ocultas, 1]
        self.W = [g.normal(0, np.sqrt(1 / a), (a, b)) for a, b in zip(tam[:-1], tam[1:])]
        self.b = [np.zeros(b) for b in tam[1:]]
        self.escala = 1.0

    def __call__(self, X):
        h = X
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            h = h @ W + b
            if i < len(self.W) - 1: h = np.tanh(h)
        return h[:, 0] * self.escala

    def entrenar(self, X, y, epocas=150, lr=3e-3, lote=256, l2=1e-3, Xv=None, yv=None):
        self.escala = float(np.std(y)) or 1.0
        y = y / self.escala
        p = self.W + self.b; m = [np.zeros_like(a) for a in p]; v = [np.zeros_like(a) for a in p]; t = 0
        g = np.random.default_rng(1)
        mejor, copia = np.inf, None
        for ep in range(epocas):
            idx = g.permutation(len(X))
            for s in range(0, len(X), lote):
                j = idx[s:s + lote]; hs = [X[j]]
                for i, (W, b) in enumerate(zip(self.W, self.b)):
                    z = hs[-1] @ W + b
                    hs.append(np.tanh(z) if i < len(self.W) - 1 else z)
                gr = (hs[-1][:, 0] - y[j])[:, None] * 2 / len(j)
                gW, gb = [], []
                for i in reversed(range(len(self.W))):
                    gW.insert(0, hs[i].T @ gr + l2 * self.W[i]); gb.insert(0, gr.sum(0))
                    if i > 0: gr = (gr @ self.W[i].T) * (1 - hs[i] ** 2)
                t += 1
                for k, (a, ga) in enumerate(zip(p, gW + gb)):
                    m[k] = 0.9 * m[k] + 0.1 * ga; v[k] = 0.999 * v[k] + 0.001 * ga ** 2
                    a -= lr * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8)
            if Xv is not None and ep % 5 == 4:            # parada temprana con datos de validacion
                ev = np.sqrt(np.mean((self(Xv) / self.escala - yv / self.escala) ** 2))
                if ev < mejor:
                    mejor, copia = ev, ([w.copy() for w in self.W], [b.copy() for b in self.b])
            if ep % 25 == 0:
                print(f"     epoca {ep:4d}  error entreno {np.sqrt(np.mean((self(X) / self.escala - y) ** 2)):.3f}", flush=True)
        if copia is not None:
            self.W, self.b = list(copia[0]), list(copia[1])

    def a_json(self):
        return {"entradas": ["w/100", "u/160", "freno", "sin(th)", "cos(th)"], "escala": self.escala,
                "W": [w.tolist() for w in self.W], "b": [b.tolist() for b in self.b]}

    @classmethod
    def de_json(cls, d):
        r = cls.__new__(cls)
        r.W = [np.array(w) for w in d["W"]]; r.b = [np.array(b) for b in d["b"]]; r.escala = d["escala"]
        return r

    def a_cabecera(self, nombre="RH"):
        t = "// Red residual del hombro (generada por gemelo_hombro.py). Salida en grados/s^2.\n"
        t += "// Entradas: w/100, u/160, freno(0/1), sin(th), cos(th)\n"
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            t += f"const float {nombre}W{i}[{W.shape[0]}][{W.shape[1]}] = {{" + ",".join(
                "{" + ",".join(f"{x:.6f}f" for x in r) + "}" for r in W) + "};\n"
            t += f"const float {nombre}B{i}[{len(b)}] = {{" + ",".join(f"{x:.6f}f" for x in b) + "};\n"
        return t + f"const float {nombre}_ESCALA = {self.escala:.6f}f;\n"


# ------------------------------------------------------------------ utilidades de datos
def derivada(x, ventana=15):
    m = ventana // 2; k = np.arange(-m, m + 1)
    A = np.vander(k, 4, increasing=True)
    coef = np.linalg.pinv(A)[1] / DT
    xp = np.concatenate([np.full(m, x[0]), x, np.full(m, x[-1])])
    return np.convolve(xp, coef[::-1], mode="valid")


def ventanas(series, L, salto, maximo=None, semilla=0):
    """series: lista de (u, th, w). Devuelve U, TH, TH0, W0 (cortes de L muestras)."""
    U, TH, TH0, W0 = [], [], [], []
    for u, th, w in series:
        for i in range(0, len(u) - L, salto):
            U.append(u[i:i + L]); TH.append(th[i:i + L]); TH0.append(th[i]); W0.append(w[i])
    U, TH, TH0, W0 = map(np.array, (U, TH, TH0, W0))
    if maximo and len(U) > maximo:
        j = np.random.default_rng(semilla).choice(len(U), maximo, replace=False)
        U, TH, TH0, W0 = U[j], TH[j], TH0[j], W0[j]
    return U, TH, TH0, W0


# ------------------------------------------------------------------ ajuste del modelo fisico
def _a_p(x):
    return np.concatenate([np.exp(x[:5]), x[5:]])


def _lm(fun, x0, lo, hi, max_nfev=800):
    x = np.clip(np.array(x0, float), lo, hi)
    r = fun(x); coste = r @ r; lam = 1e-2; nfev = 1
    while nfev < max_nfev:
        J = np.empty((r.size, x.size))
        for i in range(x.size):
            dx = np.zeros_like(x); dx[i] = 1e-3 if i < 5 else 0.05
            J[:, i] = (fun(x + dx) - r) / dx[i]
        nfev += x.size
        JTJ, g = J.T @ J, J.T @ r
        mejora = False
        for _ in range(10):
            paso = np.linalg.solve(JTJ + lam * np.diag(np.diag(JTJ) + 1e-9), -g)
            xn = np.clip(x + paso, lo, hi)
            rn = fun(xn); nfev += 1
            if rn @ rn < coste:
                mejora = abs(coste - rn @ rn) > 1e-6 * coste
                x, r, coste, lam = xn, rn, rn @ rn, max(lam / 3, 1e-7)
                break
            lam *= 4
        if not mejora:
            break
    return x, r


def ajustar(series, L=80, salto=40, maximo=700):
    U, TH, TH0, W0 = ventanas(series, L, salto, maximo)
    peso = np.linspace(0.2, 1.0, L)

    def residuo(x):
        A, _ = simular(_a_p(x), U, TH0, W0)
        return ((A - TH) * peso).ravel()

    lo = np.array([np.log(0.1), np.log(0.1), np.log(1), np.log(1), np.log(0.1), -1000, -1000])
    hi = np.array([np.log(300), np.log(300), np.log(3000), np.log(120), np.log(1000), 1000, 1000])
    mejor = None
    for fK, fc in [(1, 1), (2, 2), (0.5, 0.5)]:
        x0 = [np.log(INICIALES["K"] * fK), np.log(INICIALES["b"]), np.log(INICIALES["c"] * fc),
              np.log(INICIALES["u0"]), np.log(INICIALES["bf"]), INICIALES["g1"], INICIALES["g2"]]
        x, r = _lm(residuo, x0, lo, hi)
        print(f"     arranque {fK},{fc}: error {np.sqrt(np.mean(r ** 2)):.3f}", flush=True)
        if mejor is None or r @ r < mejor[1] @ mejor[1]:
            mejor = (x, r)
    p = _a_p(mejor[0])
    return dict(zip(NOMBRES, [round(float(v), 4) for v in p])), float(np.sqrt(np.mean(mejor[1] ** 2)))


def error_tramos(p, series, red=None, L=200):
    """Error RMS (grados) simulando tramos de 1 s desde el estado medido."""
    U, TH, TH0, W0 = ventanas(series, L, L)
    if len(U) == 0:
        return float("nan"), None
    A, _ = simular(p, U, TH0, W0, red)
    return float(np.sqrt(np.mean((A - TH) ** 2))), (U, TH, A)


# ------------------------------------------------------------------ red residual
def datos_red(p, series, H=10, maximo=40000, semilla=0):
    """Objetivo: lo que se equivoca el modelo en la velocidad a 50 ms vista, en grados/s^2."""
    X, Y = [], []
    for u, th, w in series:
        idx = np.arange(0, len(u) - H)
        idx = idx[~((np.abs(w[idx]) < V_MIN) & (u[idx] == 0))]
        if len(idx) == 0:
            continue
        Useg = np.stack([u[i:i + H + 1] for i in idx])
        _, V = simular(p, Useg, th[idx], w[idx])
        X.append(entradas(w[idx], u[idx], th[idx]))
        Y.append((w[idx + H] - V[:, H]) / (H * DT))
    X, Y = np.concatenate(X), np.concatenate(Y)
    if len(X) > maximo:
        j = np.random.default_rng(semilla).choice(len(X), maximo, replace=False)
        X, Y = X[j], Y[j]
    return X, Y


# ------------------------------------------------------------------ copia del control del firmware
class Control:
    """Mismo control que ensayo_hombro.ino: modo 'pid' (con rampa / escalon) o 'cnt' (contando)."""

    def __init__(self, cfg, cpr):
        self.c, self.cpr = dict(cfg), cpr
        self.modo, self.angAnt, self.velF = None, 0.0, 0.0

    def empezar(self, modo, destino, ang):
        c = self.c
        destino = float(np.clip(destino, c["lim"][0], c["lim"][1]))
        if modo == "pid":
            if self.modo != "pid":
                self.obj, self.integral, self.enZona = ang, 0.0, True
            self.objFin, self.rampa = destino, c["rampa"] > 0
            if not self.rampa: self.obj = destino
        else:
            self.obj = self.objFin = destino
            self.mov, self.dirAnt, self.cambios = True, 0, 0
        self.modo, self.angAnt = modo, ang

    def __call__(self, ang):
        c = self.c
        self.velF = 0.8 * self.velF + 0.2 * (ang - self.angAnt) / DT
        self.angAnt = ang
        return self._pid(ang) if self.modo == "pid" else self._cnt(ang)

    def _pid(self, ang):
        c = self.c
        if self.rampa:
            paso = c["rampa"] * DT
            self.obj = min(self.obj + paso, self.objFin) if self.obj < self.objFin else max(self.obj - paso, self.objFin)
            self.obj = float(np.clip(self.obj, ang - c["adel"], ang + c["adel"]))
            if self.obj == self.objFin: self.rampa = False
        e = self.obj - ang
        mov = self.rampa or abs(e) > 5
        if self.enZona:
            if abs(e) > 2 * c["zm"] or (mov and abs(e) > c["zm"]):
                self.enZona, self.integral = False, 0.0
            else:
                return 0
        elif not mov and abs(e) <= c["zm"] and abs(self.velF) < 5:
            self.enZona, self.integral = True, 0.0
            return 0
        vmax = max(c["vmax"] if mov else c["vsuj"], int(c["f"]))
        uSinI = c["kp"] * e - c["kd"] * self.velF
        uConI = uSinI + c["ki"] * self.integral
        if abs(uConI) < vmax or (uConI > 0) != (e > 0):
            self.integral += e * DT
            limI = vmax / max(c["ki"], 0.001)
            self.integral = float(np.clip(self.integral, -limI, limI))
        s = int(uSinI + c["ki"] * self.integral)
        if abs(s) < c["f"]: s = int(c["f"]) if e > 0 else -int(c["f"])
        return int(np.clip(s, -vmax, vmax))

    def _cnt(self, ang):
        c = self.c
        e = self.obj - ang
        if not self.mov:
            if abs(e) > 2 * c["ctol"]:
                self.mov, self.dirAnt, self.cambios = True, 0, 0
            else:
                return 0
        if abs(e) <= c["ctol"]:
            self.mov = False; return 0
        d = 1 if e > 0 else -1
        if self.dirAnt != 0 and d != self.dirAnt:
            self.cambios += 1
            if self.cambios > c["crep"]:
                self.mov = False; return 0
        self.dirAnt = d
        return d * (c["cv"] if (abs(e) > c["czf"] and self.cambios == 0) else c["cvl"])


def lazo_cerrado(p, red, cfg, cpr, modo, destino, th0, n):
    """El gemelo hace la misma prueba que el brazo: mismo control, mismo objetivo. Devuelve angulo y pwm."""
    ctl = Control(cfg, cpr)
    q = 360.0 / cpr
    th, w = th0, 0.0
    med = round(th / q) * q
    ctl.empezar(modo, destino, med)
    ctl.angAnt = med
    A, Us = np.empty(n), np.empty(n)
    for i in range(n):
        med = round(th / q) * q
        u = ctl(med)
        A[i], Us[i] = med, u
        Ath, Vw = simular(p, np.array([[u, u]], float), [th], [w], red)
        th, w = Ath[0, 1], Vw[0, 1]
    return A, Us
