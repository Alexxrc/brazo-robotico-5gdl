"""Red neuronal pequena que aprende lo que el gemelo (modelo fisico) NO explica.

  aceleracion_real = aceleracion_gemelo(w, u) + red(w, u, angulo)

Se entrena con datos_x1, x2, x4 y se valida con x3 (chirp), igual que el modelo.
Solo usa numpy. Guarda red_m1.json (pesos) y red_m1.h (para la ESP32) y red_m1.png.

Uso:  python red_residual.py [carpeta_datos]     (por defecto ./datos_m1)
"""
import sys, json, os
import numpy as np
from gemelo_motor import Motor

CPR, DT = 11880, 0.005
V_MIN = 5.0   # grados/s: por debajo y sin empujar, la red no actua (rozamiento seco = fisica)
carpeta = sys.argv[1] if len(sys.argv) > 1 else "datos_m1"
motor = Motor(**json.load(open("modelo_m1.json"))["parametros"])


def deriv(x, orden):
    m = 7; k = np.arange(-m, m + 1)
    A = np.vander(k, 4, increasing=True)
    coef = np.linalg.pinv(A)[orden] * (1 if orden == 1 else 2) / DT ** orden
    xp = np.concatenate([np.full(m, x[0]), x, np.full(m, x[-1])])
    return np.convolve(xp, coef[::-1], mode="valid")


def cargar(n):
    d = np.loadtxt(os.path.join(carpeta, f"datos_{n}.csv"), delimiter=",", skiprows=1)
    u = d[:, 1].astype(int); th = d[:, 2] * 360.0 / CPR
    return u, th, deriv(th, 1), deriv(th, 2)


def entradas(w, u, th):
    u = np.asarray(u); libre = (u == 999); freno = (u == 0)
    uu = np.where(libre | freno, 0, u)
    # Sin el angulo: con pocos datos la red se lo "aprende de memoria" y no generaliza.
    return np.stack([w / 100.0, uu / 120.0, freno.astype(float), libre.astype(float)], axis=1)


class MLP:
    def __init__(self, n_in, ocultas=(12, 12), semilla=0):
        r = np.random.default_rng(semilla); tam = [n_in, *ocultas, 1]
        self.W = [r.normal(0, np.sqrt(1 / a), (a, b)) for a, b in zip(tam[:-1], tam[1:])]
        self.b = [np.zeros(b) for b in tam[1:]]
        self.escala = 1.0

    def __call__(self, X):
        h = X
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            h = h @ W + b
            if i < len(self.W) - 1: h = np.tanh(h)
        return h[:, 0] * self.escala

    def entrenar(self, X, y, epocas=400, lr=3e-3, lote=256, l2=1e-3):
        self.escala = float(np.std(y)) or 1.0
        y = y / self.escala
        p = self.W + self.b; m = [np.zeros_like(a) for a in p]; v = [np.zeros_like(a) for a in p]; t = 0
        rng = np.random.default_rng(1)
        for ep in range(epocas):
            idx = rng.permutation(len(X))
            for s in range(0, len(X), lote):
                j = idx[s:s + lote]; hs = [X[j]]
                for i, (W, b) in enumerate(zip(self.W, self.b)):
                    z = hs[-1] @ W + b
                    hs.append(np.tanh(z) if i < len(self.W) - 1 else z)
                g = (hs[-1][:, 0] - y[j])[:, None] * 2 / len(j)
                gW, gb = [], []
                for i in reversed(range(len(self.W))):
                    gW.insert(0, hs[i].T @ g + l2 * self.W[i]); gb.insert(0, g.sum(0))
                    if i > 0: g = (g @ self.W[i].T) * (1 - hs[i] ** 2)
                t += 1
                for k, (a, ga) in enumerate(zip(p, gW + gb)):
                    m[k] = 0.9 * m[k] + 0.1 * ga; v[k] = 0.999 * v[k] + 0.001 * ga ** 2
                    a -= lr * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8)
            if ep % 100 == 0:
                print(f"  epoca {ep:4d}  error {np.sqrt(np.mean((self(X) / self.escala - y) ** 2)):.3f}", flush=True)


def simular(u, th, w, red=None, L=200):
    """Simula tramos de 1 s desde el estado medido. Devuelve el angulo predicho."""
    out = np.full(len(u), np.nan)
    for i0 in range(0, len(u) - L, L):
        a, v = th[i0], w[i0]
        for k in range(i0, i0 + L):
            out[k] = a
            corr = 0.0
            if red is not None and not (abs(v) < V_MIN and u[k] in (0, 999)):
                corr = red(entradas(np.array([v]), [u[k]], np.array([a])))[0]
            v0 = v
            a, v = motor.paso(a, v, u[k], DT)
            if corr and not (abs(v0) < 2 and abs(v) < 1e-9):     # no despegar si la fisica dice "pegado"
                vn = v + corr * DT
                if u[k] in (0, 999) and v * vn < 0: vn = 0.0
                a += 0.5 * (vn - v) * DT; v = vn
    return out


def main():
    datos = {n: cargar(n) for n in ["x1", "x2", "x3", "x4"]}
    # Objetivo: cuanto se equivoca el gemelo en la velocidad tras H pasos (50 ms),
    # partiendo del estado medido. Promediar en 50 ms quita el ruido del encoder.
    H = 10
    X, Y = [], []
    for n in ["x1", "x2", "x4"]:
        u, th, w, _ = datos[n]
        for k in range(0, len(u) - H):
            if abs(w[k]) < V_MIN and u[k] in (0, 999):
                continue
            a, v = th[k], w[k]
            for j in range(k, k + H):
                a, v = motor.paso(a, v, u[j], DT)
            X.append(entradas(np.array([w[k]]), [u[k]], np.array([th[k]]))[0])
            Y.append((w[k + H] - v) / (H * DT))
    X, Y = np.array(X), np.array(Y)
    print(f"Entrenando con {len(X)} muestras (residuo medio {np.sqrt(np.mean(Y**2)):.1f} grados/s2)")
    red = MLP(X.shape[1]); red.entrenar(X, Y)

    print("\nError de prediccion (tramos de 1 s, grados RMS):")
    res = {}
    for n in ["x1", "x2", "x4", "x3"]:
        u, th, w, _ = datos[n]
        p0, p1 = simular(u, th, w), simular(u, th, w, red)
        ok = ~np.isnan(p0)
        e0, e1 = np.sqrt(np.mean((p0[ok] - th[ok]) ** 2)), np.sqrt(np.mean((p1[ok] - th[ok]) ** 2))
        res[n] = (e0, e1, p0, p1)
        print(f"  {n}{' (VALIDACION)' if n == 'x3' else '':14s} solo fisica {e0:.3f}   fisica+red {e1:.3f}   ({(1 - e1 / e0) * 100:+.0f} %)")

    json.dump({"entradas": ["w/100", "u/120", "freno", "suelto"], "escala": red.escala,
               "W": [w.tolist() for w in red.W], "b": [b.tolist() for b in red.b],
               "error": {k: [v[0], v[1]] for k, v in res.items()}}, open("red_m1.json", "w"), indent=1)
    with open("red_m1.h", "w") as f:
        f.write("// Red residual M1 (generada por red_residual.py). Salida en grados/s^2.\n")
        for i, (W, b) in enumerate(zip(red.W, red.b)):
            f.write(f"const float RW{i}[{W.shape[0]}][{W.shape[1]}] = {{" + ",".join("{" + ",".join(f"{x:.6f}f" for x in r) + "}" for r in W) + "};\n")
            f.write(f"const float RB{i}[{len(b)}] = {{" + ",".join(f"{x:.6f}f" for x in b) + "};\n")
        f.write(f"const float R_ESCALA = {red.escala:.6f}f;\n")

    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    u, th, w, _ = datos["x3"]; e0, e1, p0, p1 = res["x3"]; t = np.arange(len(u)) * DT
    fig, ax = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    ax[0].plot(t, th, "k", lw=1, label="real"); ax[0].plot(t, p0, "--", lw=1, label=f"solo fisica ({e0:.2f} grados)")
    ax[0].plot(t, p1, ":", lw=1.4, label=f"fisica + red ({e1:.2f} grados)"); ax[0].legend(); ax[0].set_ylabel("grados")
    ax[0].set_title("Chirp (validacion, no usado para entrenar)"); ax[0].grid(True)
    ax[1].plot(t, p0 - th, lw=0.8, label="error solo fisica"); ax[1].plot(t, p1 - th, lw=0.8, label="error fisica + red")
    ax[1].set_ylabel("error (grados)"); ax[1].set_xlabel("s"); ax[1].grid(True); ax[1].legend()
    fig.tight_layout(); fig.savefig("red_m1.png", dpi=110)
    print("Guardado: red_m1.json, red_m1.h, red_m1.png")


if __name__ == "__main__":
    main()
