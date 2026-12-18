"""Ajuste ROBUSTO del PID de un motor usando su gemelo (modelo_m1.json).

Prueba cada juego de ganancias en varios "motores posibles" (parametros +-20 %,
rozamiento x0.5..x2) y en escalones de distintos tamanos, y busca las ganancias
que funcionan bien en TODOS (se optimiza el caso medio + el peor caso).

Uso:  python ajuste_pid_sim.py            (usa modelo_m1.json de esta carpeta)
Necesita numpy y matplotlib. Tarda 1-3 minutos.
"""
import json, itertools
import numpy as np
from gemelo_motor import Motor, PIDFirmware, simular_escalon

VMAX = 120
SALTOS = [2, 10, 45, 90, 180]
T_SIM = 3.5

base = json.load(open("modelo_m1.json"))["parametros"]
variantes = []
for fK, fb, fc in itertools.product([0.8, 1.2], [0.85, 1.15], [0.5, 2.0]):
    variantes.append(Motor(K=base["K"] * fK, b=base["b"] * fb, c=base["c"] * fc, u0=base["u0"] * fc, bf=base["bf"]))
variantes.insert(0, Motor(**base))


def coste_escalon(T, A, U, salto):
    e = salto - A
    itae = np.sum(T * np.abs(e)) * (T[1] - T[0]) / abs(salto)
    sobre = max(0.0, np.max(np.sign(salto) * (A - salto))) / abs(salto) * 100
    final = abs(np.mean(e[-40:]))
    ult = U[-200:]
    temblor = np.sum(np.abs(np.diff(np.sign(ult[ult != 0])))) / 2 if np.any(ult) else 0
    return itae + 2 * sobre + 5 * final + 0.5 * temblor


def coste(g, detalle=False):
    Kp, Ki, Kd, F = g
    if not (0.3 <= Kp <= 60 and 0 <= Ki <= 40 and 0 <= Kd <= 3 and 0 <= F <= 90):
        return 1e6
    costes = []
    for m in variantes:
        c = 0
        for s in SALTOS:
            pid = PIDFirmware(Kp, Ki, Kd, F, VMAX)
            T, A, U = simular_escalon(m, pid, s, T_SIM)
            c += coste_escalon(T, A, U, s)
        costes.append(c / len(SALTOS))
    costes = np.array(costes)
    total = 0.5 * costes[0] + 0.25 * costes.mean() + 0.25 * costes.max()
    return (total, costes) if detalle else total


def nelder_mead(f, x0, paso, iters=120):
    n = len(x0)
    pts = [np.array(x0, float)] + [np.array(x0, float) + np.eye(n)[i] * paso[i] for i in range(n)]
    val = [f(p) for p in pts]
    for it in range(iters):
        o = np.argsort(val); pts = [pts[i] for i in o]; val = [val[i] for i in o]
        if it % 10 == 0:
            print(f"  iter {it:3d}  coste {val[0]:.3f}  Kp={pts[0][0]:.2f} Ki={pts[0][1]:.2f} Kd={pts[0][2]:.3f} F={pts[0][3]:.1f}", flush=True)
        c = np.mean(pts[:-1], axis=0)
        r = c + (c - pts[-1]); fr = f(r)
        if fr < val[0]:
            e = c + 2 * (c - pts[-1]); fe = f(e)
            pts[-1], val[-1] = (e, fe) if fe < fr else (r, fr)
        elif fr < val[-2]:
            pts[-1], val[-1] = r, fr
        else:
            k = c + 0.5 * (pts[-1] - c); fk = f(k)
            if fk < val[-1]:
                pts[-1], val[-1] = k, fk
            else:
                pts = [pts[0]] + [pts[0] + 0.5 * (p - pts[0]) for p in pts[1:]]
                val = [val[0]] + [f(p) for p in pts[1:]]
        if np.std(val) < 1e-3:
            break
    i = int(np.argmin(val))
    return pts[i], val[i]


def main():
    actual = [6.4, 0.0, 0.1, 40]
    c0, d0 = coste(actual, True)
    print(f"PID actual  Kp=6.4 Ki=0 Kd=0.1 F=40 -> coste {c0:.3f} (peor motor {d0.max():.3f})")
    mejor, cm = None, 1e9
    for ini in ([6.4, 0.5, 0.1, 40], [12, 2.0, 0.2, 25], [4, 0.0, 0.05, 50]):
        print(f"Buscando desde {ini} ...")
        x, v = nelder_mead(coste, ini, [3, 1.5, 0.08, 10])
        if v < cm:
            mejor, cm = x, v
    c1, d1 = coste(mejor, True)
    Kp, Ki, Kd, F = mejor
    print(f"\nMEJOR (robusto): Kp={Kp:.2f} Ki={Ki:.2f} Kd={Kd:.3f} F={F:.0f} -> coste {c1:.3f} (peor motor {d1.max():.3f})")
    print(f"Ordenes para el monitor serie:  kp {Kp:.2f}   ki {Ki:.2f}   kd {Kd:.3f}   f {F:.0f}")
    json.dump({"Kp": round(Kp, 3), "Ki": round(Ki, 3), "Kd": round(Kd, 4), "F": round(F, 1), "VMAX": VMAX,
               "coste": c1, "coste_actual": c0}, open("pid_m1_sim.json", "w"), indent=2)

    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.5))
    for a, s in zip(ax, [10, 90, 180]):
        for i, m in enumerate(variantes):
            for g, col, nom in [(actual, "tab:gray", "actual"), (mejor, "tab:blue", "nuevo")]:
                T, A, U = simular_escalon(m, PIDFirmware(*g, VMAX), s, T_SIM)
                a.plot(T, A, color=col, lw=2 if i == 0 else 0.6, alpha=1 if i == 0 else 0.5,
                       label=f"{nom} (motor nominal)" if i == 0 else None)
        a.axhline(s, ls="--", color="k", lw=0.8); a.set_title(f"Escalon {s} grados (finas: motores +-20 %)")
        a.set_xlabel("s"); a.grid(True)
        a.set_ylim(s * 0.85 if s > 20 else 0, s * 1.06)
        if s == 10: a.set_ylim(0, 11)
    ax[0].legend(); ax[0].set_ylabel("grados")
    fig.tight_layout(); fig.savefig("pid_m1_sim.png", dpi=110)
    print("Grafica en pid_m1_sim.png")


if __name__ == "__main__":
    main()
