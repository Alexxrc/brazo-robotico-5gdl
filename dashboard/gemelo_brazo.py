"""Gemelo digital de la BASE y el HOMBRO para el dashboard (boton "Sincronizar gemelo digital").

Con los datos que manda el firmware mando_brazo ("log 2": una muestra cada 10 ms) hace, para cada articulacion:
  1. identificar el modelo fisico   (mismo modelo que ensayo_hombro/gemelo_hombro.py)
  2. entrenar la red residual        (corrige lo que el modelo no explica: el gemelo + red se parece mas al real)
  3. autotune del PID                (Nelder-Mead sobre una copia en Python del PID del firmware, con el gemelo)
  4. repetir en el gemelo los pasos que ha hecho el brazo real, para comparar real / gemelo / gemelo + red

Modelo (angulo th en grados, velocidad w en grados/s, PWM u; u == 0 es freno en corto):
    empuje = K * u_ef + g1*sin(th) + g2*cos(th)          u_ef = signo(u) * max(|u| - u0, 0)
    acel   = empuje - (b [+ bf si freno]) * w - c * tanh(w / 5)      (+ red(w, u, freno, sin th, cos th))
    Si esta casi parado y |empuje| <= c, se queda parado (la reductora no se deja mover).

Solo necesita numpy.
"""
import math
import numpy as np

DT = 0.01            # datos del firmware ("log 2")
DTC = 0.005          # control del firmware (200 Hz)
NOMBRES = ["K", "b", "c", "u0", "bf", "g1", "g2"]
INICIALES = {"K": 8.0, "b": 15.0, "c": 50.0, "u0": 15.0, "bf": 30.0, "g1": 0.0, "g2": 0.0}
V_MIN = 5.0
H_RED = 5            # la red aprende el error de velocidad a 50 ms vista
# PWM maximo del PID del firmware (struct Eje: pwmMov, pwmSujetar)
PWM_PID = {"b": (130, 90), "h": (160, 90)}
ADELANTO_MAX = 10.0


# ------------------------------------------------------------------ modelo vectorizado
def simular(p, U, TH0, W0, red=None, sub=4, dt=DT):
    K, b, c, u0, bf, g1, g2 = p
    n, L = U.shape
    th, w = np.array(TH0, float).copy(), np.array(W0, float).copy()
    A, V = np.empty((n, L)), np.empty((n, L))
    h = dt / sub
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
            wn = np.where((w * wn < 0) & (np.abs(emp + corr) <= c), 0.0, wn)
            th = th + 0.5 * (w + wn) * h
            w = wn
    return A, V


def paso_planta(p, th, w, u, corr, dt, sub=2):
    """Lo mismo que simular() pero para un solo brazo (rapido en Python puro, para el lazo cerrado)."""
    K, b, c, u0, bf, g1, g2 = p
    u_ef = math.copysign(max(abs(u) - u0, 0.0), u) if u else 0.0
    amort = b + bf if u == 0 else b
    h = dt / sub
    for _ in range(sub):
        r = math.radians(th)
        emp = K * u_ef + g1 * math.sin(r) + g2 * math.cos(r) + corr
        if abs(w) < 2.0 and abs(emp) <= c:
            wn = 0.0
        else:
            wn = w + (emp - amort * w - c * math.tanh(w / 5.0)) * h
            if w * wn < 0 and abs(emp) <= c: wn = 0.0
        th += 0.5 * (w + wn) * h
        w = wn
    return th, w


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

    def uno(self, w, u, th):
        """Red para un solo punto, sin numpy por fila (lazo cerrado)."""
        r = math.radians(th)
        h = np.array([w / 100.0, u / 160.0, 1.0 if u == 0 else 0.0, math.sin(r), math.cos(r)])
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            h = h @ W + b
            if i < len(self.W) - 1: h = np.tanh(h)
        return float(h[0]) * self.escala

    def entrenar(self, X, y, epocas=200, lr=3e-3, lote=128, l2=1e-3, Xv=None, yv=None, aviso=None):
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
            if Xv is not None and len(Xv) and ep % 5 == 4:
                ev = np.sqrt(np.mean((self(Xv) / self.escala - yv / self.escala) ** 2))
                if ev < mejor:
                    mejor, copia = ev, ([w.copy() for w in self.W], [b.copy() for b in self.b])
            if aviso and ep % 20 == 0: aviso(f'red: época {ep}/{epocas}')
        if copia is not None:
            self.W, self.b = list(copia[0]), list(copia[1])

    def a_json(self):
        return {"entradas": ["w/100", "u/160", "freno", "sin(th)", "cos(th)"], "escala": self.escala,
                "W": [w.tolist() for w in self.W], "b": [b.tolist() for b in self.b]}

    @classmethod
    def de_json(cls, d):
        if not d: return None
        r = cls.__new__(cls)
        r.W = [np.array(w) for w in d["W"]]; r.b = [np.array(b) for b in d["b"]]; r.escala = d["escala"]
        return r


# ------------------------------------------------------------------ datos
def derivada(x, ventana=7, dt=DT):
    m = ventana // 2; k = np.arange(-m, m + 1)
    A = np.vander(k, 4, increasing=True)
    coef = np.linalg.pinv(A)[1] / dt
    xp = np.concatenate([np.full(m, x[0]), x, np.full(m, x[-1])])
    return np.convolve(xp, coef[::-1], mode="valid")


def a_series(muestras, k):
    """muestras: [(ms_esp32, angB, objB, pwmB, angH, objH, pwmH)] -> lista de (u, th, w) a 10 ms, cortando en los huecos."""
    if len(muestras) < 20: return []
    col_a, col_u = (1, 3) if k == "b" else (4, 6)
    t = np.array([m[0] for m in muestras], float) / 1000.0
    a = np.array([m[col_a] for m in muestras], float)
    u = np.array([m[col_u] for m in muestras], float)
    cortes = np.where((np.diff(t) > 0.05) | (np.diff(t) <= 0))[0] + 1
    series = []
    for ti, ai, ui in zip(np.split(t, cortes), np.split(a, cortes), np.split(u, cortes)):
        if len(ti) < 30: continue
        tt = np.arange(ti[0], ti[-1], DT)
        th = np.interp(tt, ti, ai)
        uu = ui[np.clip(np.searchsorted(ti, tt, side="right") - 1, 0, len(ui) - 1)]
        series.append((uu, th, derivada(th)))
    return series


def ventanas(series, L, salto, maximo=None, semilla=0):
    U, TH, TH0, W0 = [], [], [], []
    for u, th, w in series:
        for i in range(0, len(u) - L, salto):
            U.append(u[i:i + L]); TH.append(th[i:i + L]); TH0.append(th[i]); W0.append(w[i])
    if not U: return (np.zeros((0, L)),) * 2 + (np.zeros(0),) * 2
    U, TH, TH0, W0 = map(np.array, (U, TH, TH0, W0))
    if maximo and len(U) > maximo:
        j = np.random.default_rng(semilla).choice(len(U), maximo, replace=False)
        U, TH, TH0, W0 = U[j], TH[j], TH0[j], W0[j]
    return U, TH, TH0, W0


def partir(series, frac=0.75):
    """Entreno con el principio de cada serie y valido con el final."""
    ent, val = [], []
    for u, th, w in series:
        n = int(len(u) * frac)
        ent.append((u[:n], th[:n], w[:n])); val.append((u[n:], th[n:], w[n:]))
    return ent, [s for s in val if len(s[0]) > 60]


# ------------------------------------------------------------------ identificacion
def _a_p(x):
    return np.concatenate([np.exp(x[:5]), x[5:]])


def _lm(fun, x0, lo, hi, max_nfev=600):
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
        if not mejora: break
    return x, r


def ajustar(series, gravedad=True, L=50, salto=20, maximo=500):
    U, TH, TH0, W0 = ventanas(series, L, salto, maximo)
    if len(U) < 5: raise RuntimeError("muy pocos datos para identificar el modelo")
    peso = np.linspace(0.2, 1.0, L)
    nx = 7 if gravedad else 5

    def completar(x):
        return np.concatenate([x, np.zeros(7 - len(x))])

    def residuo(x):
        A, _ = simular(_a_p(completar(x)), U, TH0, W0, sub=2)
        return ((A - TH) * peso).ravel()

    lo = np.array([np.log(0.1), np.log(0.1), np.log(1), np.log(1), np.log(0.1), -1000, -1000])[:nx]
    hi = np.array([np.log(300), np.log(300), np.log(3000), np.log(120), np.log(1000), 1000, 1000])[:nx]
    mejor = None
    for fK, fc in [(1, 1), (2, 2), (0.5, 0.5)]:
        x0 = [np.log(INICIALES["K"] * fK), np.log(INICIALES["b"]), np.log(INICIALES["c"] * fc),
              np.log(INICIALES["u0"]), np.log(INICIALES["bf"]), INICIALES["g1"], INICIALES["g2"]][:nx]
        x, r = _lm(residuo, x0, lo, hi)
        if mejor is None or r @ r < mejor[1] @ mejor[1]: mejor = (x, r)
    p = _a_p(completar(mejor[0]))
    return dict(zip(NOMBRES, [round(float(v), 4) for v in p]))


def vec(modelo):
    return np.array([modelo[n] for n in NOMBRES], float)


def error_tramos(p, series, red=None, L=100):
    """Error RMS (grados) simulando tramos de 1 s desde el estado medido (sin realimentar el real)."""
    U, TH, TH0, W0 = ventanas(series, L, L)
    if len(U) == 0: return None, None
    A, _ = simular(p, U, TH0, W0, red)
    return float(np.sqrt(np.mean((A - TH) ** 2))), (U, TH, A)


def datos_red(p, series, maximo=30000, semilla=0):
    X, Y = [], []
    for u, th, w in series:
        idx = np.arange(0, len(u) - H_RED)
        idx = idx[~((np.abs(w[idx]) < V_MIN) & (u[idx] == 0))]
        if len(idx) == 0: continue
        Useg = np.stack([u[i:i + H_RED + 1] for i in idx])
        _, V = simular(p, Useg, th[idx], w[idx])
        X.append(entradas(w[idx], u[idx], th[idx]))
        Y.append((w[idx + H_RED] - V[:, H_RED]) / (H_RED * DT))
    if not X: return np.zeros((0, 5)), np.zeros(0)
    X, Y = np.concatenate(X), np.concatenate(Y)
    if len(X) > maximo:
        j = np.random.default_rng(semilla).choice(len(X), maximo, replace=False)
        X, Y = X[j], Y[j]
    return X, Y


def identificar(series, k, aviso=print):
    """Modelo + red de una articulacion. Devuelve dict con modelo, red y errores (validacion con datos no usados)."""
    ent, val = partir(series)
    if not val: ent, val = series, series
    aviso(f'{k}: ajustando el modelo físico')
    modelo = ajustar(ent, gravedad=(k == "h"))
    p = vec(modelo)
    e_gem, _ = error_tramos(p, val)
    aviso(f'{k}: entrenando la red residual')
    X, Y = datos_red(p, ent)
    Xv, Yv = datos_red(p, val)
    red = MLP(semilla=1)
    red.entrenar(X, Y, Xv=Xv, yv=Yv, aviso=lambda t: aviso(f'{k}: {t}'))
    e_red, _ = error_tramos(p, val, red)
    if e_red is not None and e_gem is not None and e_red > e_gem:      # si la red empeora, no se usa
        red_ok = False
    else:
        red_ok = True
    return dict(modelo=modelo, red=red.a_json() if red_ok else None, err_gemelo=e_gem, err_red=e_red if red_ok else e_gem,
                red_descartada=not red_ok, muestras=int(sum(len(s[0]) for s in series)))


# ------------------------------------------------------------------ copia del PID del firmware (mando_brazo)
class PID:
    def __init__(self, g, lim, k, cpr):
        self.g, self.lim, self.q = dict(g), lim, 360.0 / cpr
        self.pwm_mov, self.pwm_suj = PWM_PID[k]
        self.activo = False

    def enganchar(self, ang):
        self.obj = self.objFin = self.angAnt = ang
        self.integral = self.velF = 0.0
        self.enZona, self.rampa, self.tAs, self.activo = True, False, None, True

    def ir(self, a, ang):
        if not self.activo: self.enganchar(ang)
        self.objFin = min(max(a, self.lim[0]), self.lim[1]); self.rampa = True

    def rampa_paso(self, ang, dt=0.01):
        if not self.rampa: return
        v = self.g["vel"] * dt
        self.obj = min(self.obj + v, self.objFin) if self.obj < self.objFin else max(self.obj - v, self.objFin)
        self.obj = min(max(self.obj, ang - ADELANTO_MAX), ang + ADELANTO_MAX)
        if self.obj == self.objFin: self.rampa = False

    def __call__(self, ang, t):
        g = self.g
        self.velF = 0.8 * self.velF + 0.2 * (ang - self.angAnt) / DTC
        self.angAnt = ang
        err = self.obj - ang; mov = self.rampa
        if self.enZona:
            if abs(err) > 2 * g["zm"] or (mov and abs(err) > g["zm"]): self.enZona, self.integral = False, 0.0
            else: return 0
        elif not mov and abs(err) <= g["zm"] and abs(self.velF) < 5:
            if self.tAs is None: self.tAs = t
            if abs(err) <= g["zm"] * 0.25 or t - self.tAs > 0.4:
                self.enZona, self.tAs, self.integral = True, None, 0.0
                return 0
        else: self.tAs = None
        vmax = max(self.pwm_mov if mov else self.pwm_suj, int(g["f"]))
        uSinI = g["kp"] * err - g["kd"] * self.velF
        uConI = uSinI + g["ki"] * self.integral
        if abs(uConI) < vmax or (uConI > 0) != (err > 0):
            self.integral += err * DTC
            limI = vmax / max(g["ki"], 0.001)
            self.integral = min(max(self.integral, -limI), limI)
        s = int(uSinI + g["ki"] * self.integral)
        if abs(s) < g["f"]: s = int(g["f"]) if err > 0 else -int(g["f"])
        return min(max(s, -vmax), vmax)


def lazo_cerrado(p, red, g, lim, k, cpr, th0, destinos, T):
    """El gemelo hace lo mismo que el brazo: PID del firmware desde th0 (quieto y sujeto) yendo a los destinos.
    destinos: [(t_s, angulo)]. Devuelve t, angulo medido (con la resolucion del encoder), objetivo, pwm cada 10 ms."""
    ctl = PID(g, lim, k, cpr)
    q = 360.0 / cpr
    th, w = th0, 0.0
    med = round(th / q) * q
    ctl.enganchar(med)
    n = int(round(T / DTC))
    di = 0
    out_t, out_a, out_o, out_u = [], [], [], []
    for i in range(n):
        t = i * DTC
        med = round(th / q) * q
        while di < len(destinos) and destinos[di][0] <= t + 1e-9:
            ctl.ir(destinos[di][1], med); di += 1
        if i % 2 == 0: ctl.rampa_paso(med)
        u = ctl(med, t)
        if i % 2 == 0:
            out_t.append(t); out_a.append(med); out_o.append(ctl.obj); out_u.append(u)
        corr = 0.0
        if red is not None and not (abs(w) < V_MIN and u == 0): corr = red.uno(w, u, th)
        th, w = paso_planta(p, th, w, u, corr, DTC)
    return np.array(out_t), np.array(out_a), np.array(out_o), np.array(out_u)


# ------------------------------------------------------------------ metricas de un paso
def metricas_paso(t, a, destino, inicio, banda=1.0):
    """Sobrepaso (grados), tiempo hasta quedarse a menos de 'banda' grados (s) y error final (grados)."""
    t, a = np.asarray(t), np.asarray(a)
    if len(a) < 3: return None
    s = 1 if destino >= inicio else -1
    sobre = max(0.0, float(np.max((a - destino) * s)))
    fuera = np.where(np.abs(a - destino) > banda)[0]
    t_est = float(t[fuera[-1] + 1] - t[0]) if len(fuera) and fuera[-1] + 1 < len(t) else (0.0 if not len(fuera) else float('nan'))
    final = float(abs(np.mean(a[-max(3, len(a) // 10):]) - destino))
    return dict(sobrepaso=round(sobre, 3), t_est=None if math.isnan(t_est) else round(t_est, 3), error_final=round(final, 3))


# ------------------------------------------------------------------ autotune
def _coste(p, red, g, lim, k, cpr, centro, salto):
    destinos = [(0.0, centro + salto), (3.0, centro - 0.6 * salto), (6.5, centro)]
    t, a, o, u = lazo_cerrado(p, red, g, lim, k, cpr, centro, destinos, 9.0)
    c = 0.0
    tramos = [(0.0, 3.0, centro, centro + salto), (3.0, 6.5, centro + salto, centro - 0.6 * salto), (6.5, 9.0, centro - 0.6 * salto, centro)]
    for t0, t1, ini, fin in tramos:
        m = (t >= t0) & (t < t1)
        aa, oo = a[m], o[m]
        s = 1 if fin >= ini else -1
        seg = np.mean(np.abs(oo - aa))                      # sigue la rampa
        final = abs(np.mean(aa[-30:]) - fin)                # donde se queda (ultimos 0,3 s)
        sobre = max(0.0, np.max((aa - fin) * s))
        lejos = np.mean(np.abs(aa[len(aa) // 2:] - fin) > max(g["zm"], 1.0))   # tarda en llegar
        c += seg + 4 * final + 2 * sobre + 3 * lejos
    c += 0.004 * np.mean(np.abs(np.diff(u)))                 # sin temblar
    return c


def autotune(p, red, g0, lim, k, cpr, aviso=print, iters=70):
    """Busca kp, ki, kd y f. Prueba el PID en el gemelo (con red) y en 3 variantes del modelo (+-25 %),
    para que valga aunque el gemelo no sea perfecto. Devuelve las ganancias nuevas y el coste antes/despues."""
    p = np.asarray(p, float)
    var = [(p, red), (p * np.array([0.75, 1, 1, 1, 1, 0.75, 0.75]), None),
           (p * np.array([1.25, 1, 1.25, 1.2, 1, 1.25, 1.25]), None), (p * np.array([1, 1.3, 1.3, 1, 1, 1, 1]), None)]
    ancho = lim[1] - lim[0]
    centro = (lim[0] + lim[1]) / 2
    salto = min(30.0, 0.3 * ancho)

    def coste_g(g):
        cs = [_coste(pv, rv, g, lim, k, cpr, centro, salto) for pv, rv in var]
        return float(np.mean(cs) + 0.5 * np.max(cs))

    def a_g(x):
        g = dict(g0)
        # como mucho 3 veces lo que habia (el brazo real tiene holguras que el gemelo no ve del todo)
        g["kp"] = float(np.clip(math.exp(x[0]), max(1, g0["kp"] / 3), min(60, 3 * max(g0["kp"], 1))))
        g["ki"] = float(np.clip(math.exp(x[1]) - 0.02, 0, min(5, 3 * g0["ki"] + 0.3)))
        g["kd"] = float(np.clip(math.exp(x[2]) - 0.02, 0, min(3, 3 * g0["kd"] + 0.3)))
        g["f"] = float(np.clip(x[3], 0, 90))
        return g

    x0 = np.array([math.log(max(g0["kp"], 1)), math.log(g0["ki"] + 0.02), math.log(g0["kd"] + 0.02), g0["f"]])
    c_antes = coste_g(g0)
    # Nelder-Mead
    pasos = np.array([0.5, 0.8, 0.8, 10.0])
    simplex = [x0] + [x0 + np.eye(4)[i] * pasos[i] for i in range(4)]
    vals = [coste_g(a_g(x)) for x in simplex]
    for it in range(iters):
        orden = np.argsort(vals); simplex = [simplex[i] for i in orden]; vals = [vals[i] for i in orden]
        if it % 5 == 0: aviso(f'{k}: autotune {it}/{iters}  coste {vals[0]:.2f} (antes {c_antes:.2f})')
        cen = np.mean(simplex[:-1], axis=0)
        xr = cen + (cen - simplex[-1]); fr = coste_g(a_g(xr))
        if fr < vals[0]:
            xe = cen + 2 * (cen - simplex[-1]); fe = coste_g(a_g(xe))
            simplex[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            simplex[-1], vals[-1] = xr, fr
        else:
            xc = cen + 0.5 * (simplex[-1] - cen); fc = coste_g(a_g(xc))
            if fc < vals[-1]: simplex[-1], vals[-1] = xc, fc
            else:
                simplex = [simplex[0]] + [simplex[0] + 0.5 * (s - simplex[0]) for s in simplex[1:]]
                vals = [vals[0]] + [coste_g(a_g(s)) for s in simplex[1:]]
        if np.std(vals) < 1e-3: break
    i = int(np.argmin(vals))
    g = a_g(simplex[i])
    g = {kk: (round(v, 4) if isinstance(v, float) else v) for kk, v in g.items()}
    if vals[i] >= c_antes: g, vals[i] = dict(g0), c_antes     # no ha encontrado nada mejor
    return g, dict(coste_antes=round(c_antes, 3), coste_despues=round(float(vals[i]), 3), centro=centro, salto=salto)


def respuesta(p, red, g, lim, k, cpr, centro, salto):
    """Respuesta simulada a un paso (para ver el PID antes/despues en el gemelo)."""
    t, a, o, u = lazo_cerrado(p, red, g, lim, k, cpr, centro, [(0.0, centro + salto)], 3.0)
    return dict(t=[round(x, 3) for x in t], a=[round(x, 3) for x in a], o=[round(x, 3) for x in o], u=[int(x) for x in u])
