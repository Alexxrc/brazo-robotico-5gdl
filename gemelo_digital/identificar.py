"""Identificacion del motor M1 para el gemelo digital.

Uso (con identificacion_m1.ino cargado y el Monitor Serie CERRADO):
    python identificar.py COM5             -> hace las 4 pruebas, guarda datos y ajusta el modelo
    python identificar.py --solo-ajuste    -> ajusta con los datos_x*.csv ya guardados

Necesita:  pip install pyserial numpy matplotlib   (ya NO hace falta scipy)
Salidas:   datos_x1.csv ... datos_x4.csv, modelo_m1.json, identificacion_m1.png
"""
import sys, time, json, csv, os
import numpy as np
from gemelo_motor import Motor, PIDFirmware, simular_escalon, PARAM_NOMBRES, PARAM_INICIALES

CPR = 11880
DT = 0.005
PRUEBAS = {"x1": "escalones", "x2": "prbs", "x3": "chirp", "x4": "libre"}
VALIDACION = "x3"          # el chirp no se usa para ajustar, solo para comprobar


# ---------------------------------------------------------------- captura
def capturar(puerto):
    import serial
    print(f"Conectando a {puerto}...")
    s = serial.Serial(puerto, 115200, timeout=0.5)
    time.sleep(2.0)
    s.reset_input_buffer()
    s.write(b"z\n"); time.sleep(0.3); s.reset_input_buffer()
    for cmd, nombre in PRUEBAS.items():
        print(f"Prueba {cmd} ({nombre})...", flush=True)
        s.write((cmd + "\n").encode())
        filas, t_ini = [], time.time()
        while True:
            linea = s.readline().decode(errors="ignore").strip()
            if linea.startswith("D,"):
                try:
                    _, t, u, c = linea.split(",")
                    filas.append((int(t), int(u), int(c)))
                except ValueError:
                    pass
            elif linea.startswith("# ABORTADO"):
                print("  ", linea); break
            elif linea == "# fin":
                break
            if time.time() - t_ini > 90:
                print("   (tiempo agotado)"); break
        with open(f"datos_{cmd}.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["t_ms", "pwm", "cuentas"]); w.writerows(filas)
        print(f"   {len(filas)} muestras guardadas en datos_{cmd}.csv")
        time.sleep(1.0)
    s.write(b"p\n"); s.close()


def derivada_suave(x, ventana=11, grado=2):
    """Derivada de Savitzky-Golay hecha con numpy (sin scipy)."""
    m = ventana // 2
    k = np.arange(-m, m + 1)
    A = np.vander(k, grado + 1, increasing=True)
    coef = np.linalg.pinv(A)[1] / DT            # fila de la derivada primera
    xp = np.concatenate([np.full(m, x[0]), x, np.full(m, x[-1])])
    return np.convolve(xp, coef[::-1], mode="valid")


def least_squares(fun, x0, bounds, max_nfev=600, **_):
    """Levenberg-Marquardt sencillo con numpy (sin scipy), con limites por recorte."""
    lo, hi = bounds
    x = np.clip(np.array(x0, float), lo, hi)
    r = fun(x); coste = r @ r; lam = 1e-2; nfev = 1
    while nfev < max_nfev:
        J = np.empty((r.size, x.size))
        for i in range(x.size):
            dx = np.zeros_like(x); dx[i] = 1e-3
            J[:, i] = (fun(x + dx) - r) / 1e-3
        nfev += x.size
        JTJ, g = J.T @ J, J.T @ r
        mejora = False
        for _ in range(10):
            paso = np.linalg.solve(JTJ + lam * np.diag(np.diag(JTJ) + 1e-9), -g)
            xn = np.clip(x + paso, lo, hi)
            rn = fun(xn); nfev += 1
            if rn @ rn < coste:
                mejora = abs(coste - rn @ rn) > 1e-10 * coste
                x, r, coste, lam = xn, rn, rn @ rn, max(lam / 3, 1e-7)
                break
            lam *= 4
        if not mejora:
            break
    class R: pass
    out = R(); out.x, out.fun = x, r
    return out


def cargar(cmd):
    d = np.loadtxt(f"datos_{cmd}.csv", delimiter=",", skiprows=1)
    u = d[:, 1].astype(int)
    th = d[:, 2] * 360.0 / CPR
    w = derivada_suave(th)   # velocidad suavizada
    return u, th, w


# ---------------------------------------------------------------- ajuste
def simular_ventanas(p, U, TH0, W0, sub=5):
    """Simula muchas ventanas a la vez (vectorizado). U: (nv, L)."""
    K, b, c, u0, bf = p
    nv, L = U.shape
    th, w = TH0.copy(), W0.copy()
    out = np.empty((nv, L))
    h = DT / sub
    libre, freno = U == 999, U == 0
    u_ef = np.where(libre | freno, 0.0, np.sign(U) * np.maximum(np.abs(U) - u0, 0.0))
    for k in range(L):
        out[:, k] = th
        emp = K * u_ef[:, k]
        amort = np.where(freno[:, k], b + bf, b)
        pasivo = libre[:, k] | freno[:, k]
        for _ in range(sub):
            roz = c * np.tanh(w / 5.0)
            a = emp - amort * w - roz
            pegado = (~pasivo) & (np.abs(w) < 2.0) & (np.abs(emp) <= c)
            a = np.where(pegado, -w / 0.005, a)
            w_n = w + a * h
            w_n = np.where(pasivo & (w * w_n < 0), 0.0, w_n)
            th = th + 0.5 * (w + w_n) * h
            w = w_n
    return out


def ventanas(u, th, w, L=80, salto=40):
    idx = range(0, len(u) - L, salto)
    return (np.array([u[i:i + L] for i in idx]), np.array([th[i:i + L] for i in idx]),
            np.array([th[i] for i in idx]), np.array([w[i] for i in idx]))


def ajustar(datos):
    U, TH, TH0, W0 = map(np.concatenate, zip(*[ventanas(*d) for d in datos]))
    peso = np.linspace(0.2, 1.0, U.shape[1])          # el final de la ventana pesa mas

    def residuo(logp):
        sim = simular_ventanas(np.exp(logp), U, TH0, W0)
        return ((sim - TH) * peso).ravel()

    p0 = np.log([PARAM_INICIALES[n] for n in PARAM_NOMBRES])
    lo, hi = np.log([0.1, 0.1, 1.0, 1.0, 0.1]), np.log([200, 200, 5000, 120, 500])
    print("Ajustando el modelo (puede tardar un minuto)...", flush=True)
    # varios puntos de partida para no quedarse en un minimo local
    r = None
    for fK, fc in [(1, 1), (2, 2), (0.5, 0.5), (2, 1), (1, 2)]:
        p_ini = p0 + np.log([fK, 1, fc, 1, 1])
        ri = least_squares(residuo, p_ini, bounds=(lo, hi), max_nfev=600)
        if r is None or ri.fun @ ri.fun < r.fun @ r.fun:
            r = ri
    p = dict(zip(PARAM_NOMBRES, np.exp(r.x).round(4).tolist()))
    rms = float(np.sqrt(np.mean((r.fun) ** 2)))
    return p, rms


def error_validacion(motor, u, th, w, L=200):
    U, TH, TH0, W0 = ventanas(u, th, w, L=L, salto=L)
    sim = simular_ventanas([motor.K, motor.b, motor.c, motor.u0, motor.bf], U, TH0, W0)
    return float(np.sqrt(np.mean((sim - TH) ** 2)))


# ---------------------------------------------------------------- informe
def informe(motor, datos_todos):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(len(datos_todos) + 1, 1, figsize=(10, 3 * (len(datos_todos) + 1)))
    for a, (cmd, (u, th, w)) in zip(ax, datos_todos.items()):
        # simulacion "a ciegas" por tramos de 1 s, reiniciando con el estado medido
        t = np.arange(len(u)) * DT
        U, TH, TH0, W0 = ventanas(u, th, w, L=200, salto=200)
        sim = simular_ventanas([motor.K, motor.b, motor.c, motor.u0, motor.bf], U, TH0, W0).ravel()
        a.plot(t, th, label="real", lw=1)
        a.plot(t[:len(sim)], sim, "--", label="gemelo (tramos de 1 s)", lw=1)
        etiqueta = PRUEBAS[cmd] + (" [VALIDACION, no usada en el ajuste]" if cmd == VALIDACION else "")
        a.set_title(etiqueta); a.set_ylabel("grados"); a.grid(True); a.legend(loc="upper right")
    a = ax[-1]
    pid = PIDFirmware()
    T, A, Uc = simular_escalon(motor, pid, 90)
    a.plot(T, A, label="gemelo: escalon 90 con PID actual")
    if os.path.exists("autotune_mejor_curva.csv"):
        d = np.loadtxt("autotune_mejor_curva.csv", delimiter=",", skiprows=1)
        a.plot(d[:, 0], d[:, 2], "--", label="real (autotune)")
    a.set_xlabel("s"); a.set_ylabel("grados"); a.grid(True); a.legend()
    fig.tight_layout(); fig.savefig("identificacion_m1.png", dpi=110)
    print("Grafica guardada en identificacion_m1.png")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); return
    if args[0] != "--solo-ajuste":
        capturar(args[0])
    datos = {c: cargar(c) for c in PRUEBAS if os.path.exists(f"datos_{c}.csv")}
    entreno = [d for c, d in datos.items() if c != VALIDACION]
    p, rms = ajustar(entreno)
    motor = Motor(**p)
    val = error_validacion(motor, *datos[VALIDACION]) if VALIDACION in datos else None
    print("\nParametros del motor M1:")
    for k, v in p.items():
        print(f"   {k:3s} = {v}")
    print(f"Error de ajuste: {rms:.2f} grados (ventanas de 0,4 s)")
    if val is not None:
        print(f"Error en validacion (chirp, tramos de 1 s): {val:.2f} grados")
    with open("modelo_m1.json", "w") as f:
        json.dump({"motor": "M1 base", "cpr": CPR, "parametros": p,
                   "error_ajuste_grados": rms, "error_validacion_grados": val}, f, indent=2)
    print("Modelo guardado en modelo_m1.json")
    informe(motor, datos)


if __name__ == "__main__":
    main()
