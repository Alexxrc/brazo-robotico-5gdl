"""ENSAYOS DEL HOMBRO para la memoria. Necesita ensayo_hombro.ino cargado en la ESP32 y el Monitor Serie CERRADO.

    python ensayo_hombro.py calibrar          1) casa, CPR, sentido y limites (guiado, solo la primera vez)
    python ensayo_hombro.py pid               2) PID frente a sin PID: escalones y repetibilidad (10 veces)
    python ensayo_hombro.py pid --medir       ... y te pide el angulo medido con el movil en cada llegada
    python ensayo_hombro.py datos             3) recogida automatica de datos (5 min) para el gemelo y la red
    python ensayo_hombro.py gemelo            4) identifica el hombro, entrena la red y saca las graficas (sin brazo)
    python ensayo_hombro.py todo              2 + 3 + 4 seguidos

Opciones:  --puerto COM5   --minutos 5   --puntos 30 60 90   --rep 45   --veces 10   --sesion CARPETA
Necesita:  python -m pip install pyserial numpy matplotlib
Resultados: datos_hombro/<fecha>/ (CSV de cada prueba)  e  informe/ (graficas PNG + resultados.md para la memoria)
"""
import argparse, csv, json, os, queue, subprocess, sys, threading, time
from datetime import datetime
import numpy as np
import warnings
warnings.filterwarnings("ignore", category=RuntimeWarning)

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "datos_hombro")
INFORME = os.path.join(AQUI, "informe")
CPR_TEORICO = 44 * 506      # 11 pulsos x 4 flancos x reductora 1:506 (JGB37-520 de 20 rpm, aprox.)


# =================================================================== conexion con la ESP32
class Conexion:
    """Puerto serie de verdad, o 'sim:RUTA' para un hombro simulado (solo para pruebas)."""

    def __init__(self, puerto):
        self.q = queue.Queue()
        if puerto.startswith("sim:"):
            self.p = subprocess.Popen([puerto[4:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
            self._escribir = lambda b: (self.p.stdin.write(b), self.p.stdin.flush())
            leer = self.p.stdout.readline
        else:
            import serial
            print(f"Conectando a {puerto}...")
            try:
                self.s = serial.Serial(puerto, 115200, timeout=0.2)
            except Exception as e:
                sys.exit(f"No puedo abrir {puerto}: {e}\n(Cierra el Monitor Serie / Arduino IDE y revisa el puerto con --puerto)")
            time.sleep(2.5)                     # la ESP32 se reinicia al abrir el puerto
            self._escribir = self.s.write
            leer = self.s.readline
        threading.Thread(target=self._lector, args=(leer,), daemon=True).start()
        time.sleep(0.3)
        self.estado()

    def _lector(self, leer):
        while True:
            try:
                b = leer()
            except Exception:
                return
            if b:
                self.q.put(b.decode(errors="ignore").strip())
            elif hasattr(self, "p") and self.p.poll() is not None:
                return

    def vaciar(self):
        while not self.q.empty():
            self.q.get_nowait()

    def enviar(self, orden):
        self._escribir((orden + "\n").encode())

    def esperar(self, prefijos, timeout=10):
        fin = time.time() + timeout
        while time.time() < fin:
            try:
                l = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            if l.startswith("# AVISO") or l.startswith("# ERROR") or l.startswith("# ABORTADO"):
                print("   ESP32:", l[2:])
            for pr in prefijos:
                if l.startswith(pr):
                    return l
        raise TimeoutError(f"la ESP32 no contesta (esperaba {prefijos}). ¿Esta cargado ensayo_hombro.ino?")

    def orden(self, orden, prefijos=("# estado", "# ERROR"), timeout=10):
        self.vaciar(); self.enviar(orden)
        return self.esperar(prefijos, timeout)

    def estado(self):
        self.vaciar(); self.enviar("?")
        e = self.esperar(["# estado"]); pid = self.esperar(["# pid"]); cnt = self.esperar(["# cnt"])
        d = {}
        for l in (e, pid, cnt):
            for par in l.split()[2:]:
                k, v = par.split("=")
                d[k] = [float(x) for x in v.split(",")] if "," in v else float(v)
        self.cfg = d
        return d

    def pos(self):
        l = self.orden("pos", ["# pos"])
        return float(l.split()[2])

    def prueba(self, orden, timeout=60):
        """Lanza una prueba que registra. Devuelve (t, pwm, cuentas, objetivo) y si ha ido bien."""
        self.vaciar(); self.enviar(orden)
        filas, fin = [], time.time() + timeout
        while time.time() < fin:
            try:
                l = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            if l.startswith("D,"):
                try:
                    _, t, u, c, o = l.split(",")
                    filas.append((int(t) / 1000.0, int(u), int(c), int(o) / 100.0))
                except ValueError:
                    pass
            elif l.startswith("# fin"):
                return np.array(filas), True
            elif l.startswith("# ABORTADO"):
                print("   ESP32:", l[2:])
                return np.array(filas), False
        self.enviar("p")
        print("   (tiempo agotado)")
        return np.array(filas), False


def guardar_csv(ruta, datos, cpr):
    with open(ruta, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "pwm", "cuentas", "angulo", "objetivo"])
        for t, u, c, o in datos:
            w.writerow([f"{t:.3f}", int(u), int(c), f"{c * 360.0 / cpr:.4f}", f"{o:.2f}"])


def leer_csv(ruta):
    d = np.loadtxt(ruta, delimiter=",", skiprows=1, ndmin=2)
    return {"t": d[:, 0], "u": d[:, 1], "c": d[:, 2], "ang": d[:, 3], "obj": d[:, 4]}


def nueva_sesion(con, nombre):
    os.makedirs(DATOS, exist_ok=True)
    ruta = os.path.join(DATOS, datetime.now().strftime("%Y-%m-%d_%H%M") + "_" + nombre)
    os.makedirs(ruta, exist_ok=True)
    info = dict(con.estado()); info["fecha"] = datetime.now().isoformat(timespec="seconds")
    json.dump(info, open(os.path.join(ruta, "sesion.json"), "w"), indent=1)
    return ruta


def preguntar(texto, defecto=""):
    try:
        r = input(texto).strip()
    except EOFError:
        r = ""
    return r or defecto


def comprobar_casa(con):
    print(f"\nEl hombro esta ahora en {con.pos():.1f} grados respecto a casa.")
    r = preguntar("¿Esta el brazo en CASA (posicion de referencia)? [S/n] ", "s").lower()
    if r.startswith("n"):
        llevar_a_mano(con, "Lleva el brazo a CASA")
        con.orden("z", ["# casa"])
        print("   Casa fijada aqui.")


TECLAS = {"a": -1, "d": 1, "aa": -3, "dd": 3, "aaa": -8, "ddd": 8}


def llevar_a_mano(con, que):
    print(f"\n{que}. Escribe y pulsa Intro:")
    print("   d / a     un poquito hacia + / hacia -       dd / aa   mas     ddd / aaa   mucho")
    print("   (Intro sin nada = ya esta)")
    while True:
        r = preguntar("   > ").lower()
        if not r:
            return con.pos()
        if r not in TECLAS:
            print("   usa d, dd, ddd, a, aa, aaa o Intro"); continue
        n = TECLAS[r]
        ms = 60 * abs(n) if abs(n) < 8 else 600
        l = con.orden(f"j {85 if n > 0 else -85} {ms}", ["# pos"], timeout=5)
        print(f"     ahora en {float(l.split()[2]):.1f} grados ({l.split()[3]} cuentas)")


# =================================================================== 1) calibracion
def calibrar(con, args):
    print("""
CALIBRACION DEL HOMBRO
  CPR = cuentas que da el encoder cuando el eje de salida da una vuelta entera (360 grados).
  Sirve para pasar de cuentas a grados. Aqui lo calculamos girando el hombro un angulo que tu midas.
  Un consejo: el angulo mas facil de medir es 90 grados (brazo horizontal) con una escuadra o
  con una app de nivel del movil apoyada en el brazo.""")
    cfg = con.estado()
    print(f"  Ahora: CPR {cfg['CPR']:.0f}, inv {cfg['inv']:.0f}, encinv {cfg['encinv']:.0f}, limites {cfg['lim']}")
    con.orden("lim -360 360")              # sin limites mientras calibramos
    con.orden("p", ["# parado"])

    llevar_a_mano(con, "PASO 1: lleva el brazo a CASA (la posicion que quieras como 0, p. ej. recto hacia arriba)")
    con.orden("z", ["# casa"])
    print("   Casa = 0 grados.")

    llevar_a_mano(con, "PASO 2: gira el hombro hacia el lado que quieras que sea POSITIVO hasta un angulo que "
                       "puedas medir (90 = horizontal)")
    x = float(preguntar("   ¿Cuantos grados REALES lo has girado desde casa? [90] ", "90").replace(",", "."))
    l = con.orden(f"cal {abs(x)}", ["# cal", "# ERROR"])
    if l.startswith("# ERROR"):
        print("   No se ha movido casi: revisa el encoder (D36/D39) y repite."); return
    cpr = int(l.split()[2].split("=")[1])
    print(f"   CPR = {cpr}  (teorico para un JGB37-520 de 20 rpm ~{CPR_TEORICO})")
    if abs(cpr - CPR_TEORICO) / CPR_TEORICO > 0.1:
        print("   OJO: difiere mas de un 10 % del teorico. Si el angulo estaba bien medido, puede que la reductora sea otra"
              " o que el encoder pierda pasos. Repite la calibracion para comprobarlo.")

    print("\nPASO 3: compruebo solo si el motor gira hacia el lado bueno (se movera un poquito)...")
    l = con.orden("sentido", ["# sentido", "# ERROR"], timeout=10)
    print("  ", l[2:])

    print("\nPASO 4: LIMITES. Ahora 'd' mueve hacia + y 'a' hacia -.")
    for intento in range(3):
        hi = llevar_a_mano(con, "Lleva el hombro al punto MAS ALEJADO SEGURO del lado + (sin chocar ni tensar cables)")
        lo = llevar_a_mano(con, "Ahora al punto MAS ALEJADO SEGURO del lado - (si no puede pasar de casa, dejalo en casa)")
        if hi - lo >= 20 and hi > 5:
            break
        print(f"   Eso da {lo:.1f} .. {hi:.1f}: el lado + tiene que quedar por encima de casa y el - por debajo"
              " (o en casa), con al menos 20 grados entre los dos. Otra vez.")
    else:
        print("   Sin limites validos: no guardo nada."); return
    lo, hi = min(lo + 3, 0.0), max(hi - 3, 0.0)                # 3 grados de margen, casa siempre dentro
    con.orden(f"lim {lo:.1f} {hi:.1f}")
    print(f"   Limites: {lo:.1f} .. {hi:.1f} grados")

    print("\nPASO 5: vuelvo a casa con el PID...")
    con.prueba("pid 0 4000")
    print(f"   Hombro en {con.pos():.2f} grados. Mira si el brazo esta en casa.")
    if preguntar("   ¿Ha vuelto bien a casa? [S/n] ", "s").lower().startswith("n"):
        print("   Entonces el CPR no es bueno: repite la calibracion midiendo el angulo con cuidado."); return
    con.orden("guardar", ["# guardado"])
    print(f"\nGUARDADO en la ESP32 (CPR {cpr}, limites {lo:.1f}..{hi:.1f}). mando_brazo tambien lo usara.")
    print("Siguiente:  python ensayo_hombro.py pid")


# =================================================================== 2) pruebas PID frente a sin PID
MODOS = [  # nombre para la memoria, clave, ordenes de ajuste, orden de movimiento
    ("PID con rampa 40 °/s (como el mando)", "pid_rampa", ["rampa 40"], "pid"),
    ("PID con escalon", "pid_escalon", ["rampa 0"], "pid"),
    ("Sin PID (contando)", "sin_pid", [], "cnt"),
]


def puntos_validos(con, puntos):
    lo, hi = con.cfg["lim"]
    ok = [p for p in puntos if lo <= p <= hi]
    for p in set(puntos) - set(ok):
        print(f"   {p} grados esta fuera de los limites ({lo:.0f}..{hi:.0f}): lo quito")
    return ok


def pruebas_pid(con, args):
    con.estado()
    comprobar_casa(con)
    puntos = puntos_validos(con, args.puntos)
    rep = puntos_validos(con, [args.rep])
    if not puntos or not rep:
        sys.exit("No hay puntos dentro de los limites (usa --puntos y --rep).")
    if args.zm is not None:
        con.orden(f"zm {args.zm}")
    ses = nueva_sesion(con, "pid")
    print(f"\nGuardando en {ses}")
    medidas = {}
    for nombre, clave, ajustes, mov in MODOS:
        print(f"\n=== {nombre} ===")
        for a in ajustes:
            con.orden(a)
        T = 15000                                        # como mucho; para 1 s despues de quedarse quieto
        con.prueba(f"{mov} 0 {T}")                      # arranca desde casa
        for P in puntos:                                 # escalones de subida y bajada
            for dest, etiqueta in ((P, "sube"), (0, "baja")):
                d, ok = con.prueba(f"{mov} {dest} {T}")
                if len(d):
                    guardar_csv(os.path.join(ses, f"escalon_{clave}_{P:g}_{etiqueta}.csv"), d, con.cfg["CPR"])
                print(f"   escalon a {dest:g} ({etiqueta} desde {0 if dest else P:g}): "
                      f"{'ok' if ok else 'CORTADO'}  final {d[-1, 2] * 360 / con.cfg['CPR']:.2f}" if len(d) else "   sin datos")
                if not ok:
                    con.prueba(f"{mov} 0 {T}")
        P = rep[0]
        print(f"   Repetibilidad: {args.veces} veces a {P:g} grados")
        medidas[clave] = []
        for i in range(args.veces):
            d, ok = con.prueba(f"{mov} {P} {T}")
            if len(d):
                guardar_csv(os.path.join(ses, f"repe_{clave}_{i + 1:02d}.csv"), d, con.cfg["CPR"])
            fin = np.mean(d[-100:, 2]) * 360 / con.cfg["CPR"] if len(d) else float("nan")
            linea = f"     {i + 1:2d}: encoder {fin:.2f} grados"
            if args.medir:
                m = preguntar(linea + "   -> angulo MEDIDO con el movil (Intro = saltar): ")
                medidas[clave].append(float(m.replace(",", ".")) if m else None)
            else:
                print(linea)
            con.prueba(f"{mov} 0 {T}")
    con.orden("rampa 40")
    json.dump(medidas, open(os.path.join(ses, "medidas_manuales.json"), "w"), indent=1)
    print("\nPruebas terminadas. Saco el informe...")
    informe_pid(ses)


def metricas_escalon(t, ang, A0, A, banda=2.0):
    paso = A - A0
    y = (ang - A0) / paso if paso else np.zeros_like(ang)
    def primero(cond):
        i = np.argmax(cond)
        return t[i] - t[0] if cond.any() else np.nan
    t10, t90 = primero(y >= 0.1), primero(y >= 0.9)
    fuera = np.abs(ang - A) > banda
    if not fuera[-1]:
        i = len(t) - 1 - np.argmax(fuera[::-1]) if fuera.any() else -1
        t_est = (t[i + 1] if i + 1 < len(t) else t[-1]) - t[0] if i >= 0 else 0.0
    else:
        t_est = np.nan
    final = ang[t >= t[-1] - 0.5]
    se_mueve = np.abs(ang - np.mean(final)) > 0.2
    t_quieto = (t[len(t) - np.argmax(se_mueve[::-1])] - t[0]) if se_mueve.any() and se_mueve[::-1].argmax() > 0 else np.nan
    return {"t_subida": t90 - t10, "t_establec": t_est, "t_quieto": t_quieto,
            "sobreosc": max(0.0, (np.max(y) - 1) * 100) if paso else 0.0,
            "sobreosc_grados": max(0.0, (np.max(y) - 1) * abs(paso)) if paso else 0.0,
            "error_reg": float(np.mean(final) - A)}


def informe_pid(ses):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    os.makedirs(INFORME, exist_ok=True)
    info = json.load(open(os.path.join(ses, "sesion.json")))
    medidas = json.load(open(os.path.join(ses, "medidas_manuales.json"))) if os.path.exists(
        os.path.join(ses, "medidas_manuales.json")) else {}
    archivos = sorted(os.listdir(ses))
    md = [f"# Ensayos del hombro ({info['fecha']})", "",
          f"CPR {info['CPR']:.0f}, codo a {info['codo']:.0f} grados, limites {info['lim'][0]:.0f}..{info['lim'][1]:.0f} grados. "
          f"PID: Kp {info['kp']}, Ki {info['ki']}, Kd {info['kd']}, PWM minimo {info['f']:.0f}, zona muerta {info['zm']} grados. "
          f"Sin PID (contando): rapido {info['cv']:.0f}, lento {info['cvl']:.0f}, zona de frenado {info['czf']:.0f} grados, "
          f"tolerancia {info['ctol']} grados.", "",
          "Medidas con el encoder del motor (antes de la reductora): no ven la holgura de la reductora ni de la brida.", "",
          "## Respuesta a escalones", "",
          "t establecimiento = desde que se manda hasta que entra y se queda a ±2° del objetivo. "
          "t quieto = hasta que deja de moverse (±0,2°). Error en régimen = media del último 0,5 s − objetivo.", "",
          "| Modo | Escalón | t subida 10-90 % (s) | t establecimiento ±2° (s) | t quieto (s) | Sobreoscilación (°) | Error en régimen (°) |",
          "|---|---|---|---|---|---|---|"]
    resumen = {}
    fig, ejes = plt.subplots(1, len(MODOS), figsize=(5 * len(MODOS), 4), sharey=True)
    colores = plt.cm.viridis(np.linspace(0, 0.85, 8))
    for (nombre, clave, _, _), ax in zip(MODOS, np.atleast_1d(ejes)):
        filas = []
        esc = [a for a in archivos if a.startswith(f"escalon_{clave}_")]
        for j, a in enumerate(sorted(esc, key=lambda s: (float(s.split("_")[-2]), s.endswith("baja.csv")))):
            d = leer_csv(os.path.join(ses, a))
            P = float(a.split("_")[-2]); sube = a.endswith("sube.csv")
            A0, A = (0.0, P) if sube else (P, 0.0)
            m = metricas_escalon(d["t"], d["ang"], d["ang"][0], A)
            m["pwm_max"] = float(np.max(np.abs(d["u"])))
            filas.append(m)
            md.append(f"| {nombre} | {A0:g} → {A:g} | {m['t_subida']:.2f} | {m['t_establec']:.2f} | {m['t_quieto']:.2f} | "
                      f"{m['sobreosc_grados']:.2f} | {m['error_reg']:+.2f} |")
            ax.plot(d["t"], d["ang"], color=colores[j % 8], lw=1.3, label=f"{A0:g}→{A:g}")
            ax.axhline(A, color=colores[j % 8], lw=0.6, ls=":")
        ax.set_title(nombre, fontsize=10); ax.set_xlabel("tiempo (s)"); ax.grid(alpha=0.3)
        if filas:
            resumen[clave] = {k: float(np.nanmean([f[k] for f in filas])) for k in filas[0]}
            resumen[clave]["error_reg_abs"] = float(np.mean([abs(f["error_reg"]) for f in filas]))
    np.atleast_1d(ejes)[0].set_ylabel("ángulo del hombro (°)")
    np.atleast_1d(ejes)[-1].legend(fontsize=7, loc="lower right")
    fig.tight_layout(); fig.savefig(os.path.join(INFORME, "escalones_hombro.png"), dpi=130); plt.close(fig)

    md += ["", "## Medias por modo", "",
           "| Modo | t subida (s) | t establecimiento (s) | t quieto (s) | Sobreoscilación (°) | \\|Error en régimen\\| medio (°) | PWM máximo |",
           "|---|---|---|---|---|---|---|"]
    for nombre, clave, _, _ in MODOS:
        if clave in resumen:
            r = resumen[clave]
            md.append(f"| {nombre} | {r['t_subida']:.2f} | {r['t_establec']:.2f} | {r['t_quieto']:.2f} | {r['sobreosc_grados']:.2f} | "
                      f"{r['error_reg_abs']:.2f} | {r['pwm_max']:.0f} |")

    # repetibilidad
    md += ["", "## Precisión y repetibilidad (ir varias veces al mismo punto desde casa)", "",
           "Error = posición final − objetivo. Repetibilidad = 3 × desviación típica (como ISO 9283).", "",
           "| Modo | Objetivo (°) | N | Error medio (°) | Desv. típica (°) | Rango (°) | Repetibilidad 3σ (°) |",
           "|---|---|---|---|---|---|---|"]
    fig, ax = plt.subplots(figsize=(7, 4))
    for k, (nombre, clave, _, _) in enumerate(MODOS):
        rep = sorted(a for a in archivos if a.startswith(f"repe_{clave}_"))
        if not rep:
            continue
        finales, objetivo = [], None
        for a in rep:
            d = leer_csv(os.path.join(ses, a))
            objetivo = d["obj"][-1]
            finales.append(np.mean(d["ang"][d["t"] >= d["t"][-1] - 0.5]))
        e = np.array(finales) - objetivo
        md.append(f"| {nombre} (encoder) | {objetivo:g} | {len(e)} | {e.mean():+.2f} | {e.std(ddof=1) if len(e) > 1 else 0:.2f} | "
                  f"{np.ptp(e):.2f} | {3 * (e.std(ddof=1) if len(e) > 1 else 0):.2f} |")
        resumen.setdefault(clave, {})["repe_3s"] = float(3 * e.std(ddof=1)) if len(e) > 1 else 0.0
        resumen[clave]["error_medio"] = float(e.mean())
        x = k + np.random.default_rng(k).uniform(-0.12, 0.12, len(e))
        ax.scatter(x, e, s=22, label="encoder" if k == 0 else None, color="C0")
        man = [m for m in medidas.get(clave, []) if m is not None]
        if man:
            em = np.array(man) - objetivo
            md.append(f"| {nombre} (medido a mano) | {objetivo:g} | {len(em)} | {em.mean():+.2f} | "
                      f"{em.std(ddof=1) if len(em) > 1 else 0:.2f} | {np.ptp(em):.2f} | {3 * (em.std(ddof=1) if len(em) > 1 else 0):.2f} |")
            ax.scatter(k + 0.3 + np.random.default_rng(k + 9).uniform(-0.06, 0.06, len(em)), em, s=22, marker="x",
                       color="C3", label="medido a mano" if k == 0 else None)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xticks(range(len(MODOS))); ax.set_xticklabels([m[0] for m in MODOS], fontsize=8)
    ax.set_ylabel("error final (°)"); ax.set_title("Repetibilidad: llegadas al mismo punto"); ax.grid(alpha=0.3)
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(os.path.join(INFORME, "repetibilidad_hombro.png"), dpi=130)
    plt.close(fig)

    md += ["", "Gráficas: `escalones_hombro.png`, `repetibilidad_hombro.png`.", ""]
    open(os.path.join(INFORME, "resultados_pid.md"), "w", encoding="utf-8").write("\n".join(md))
    json.dump(resumen, open(os.path.join(INFORME, "resultados_pid.json"), "w"), indent=1)
    print("\n".join(md))
    print(f"\nInforme en {INFORME}")


# =================================================================== 3) recogida de datos para el gemelo
def recoger_datos(con, args):
    con.estado()
    comprobar_casa(con)
    ses = nueva_sesion(con, "datos")
    lo, hi = con.cfg["lim"]
    centro = (lo + hi) / 2
    print(f"\nGuardando en {ses}. Banda de movimiento: {lo:.0f}..{hi:.0f} grados (centro {centro:.0f}).")
    print("Puedes parar en cualquier momento con Ctrl+C (el brazo se frena).")
    pruebas = [("x1", "escalones de PWM", 40), ("x2", "PWM pseudoaleatorio", 40), ("x3", "barrido senoidal", 40),
               ("x4 %d" % int(args.minutos * 60), f"movimientos aleatorios {args.minutos:g} min", args.minutos * 60 + 40)]
    try:
        for orden, nombre, tmax in pruebas:
            con.prueba(f"pid {centro:.1f} 3000")
            print(f"   {orden.split()[0]}: {nombre}...", flush=True)
            d, ok = con.prueba(orden, timeout=tmax)
            if len(d):
                guardar_csv(os.path.join(ses, f"{orden.split()[0]}.csv"), d, con.cfg["CPR"])
            print(f"      {len(d)} muestras {'ok' if ok else '(cortada)'}")
    except KeyboardInterrupt:
        con.enviar("p"); print("\nParado.")
    con.prueba("pid 0 4000")
    print("Datos guardados. Siguiente:  python ensayo_hombro.py gemelo")


# =================================================================== 4) identificacion + red + graficas
def cargar_serie(ruta):
    import gemelo_hombro as G
    d = leer_csv(ruta)
    return d["u"].astype(int), d["ang"], G.derivada(d["ang"])


def gemelo(args):
    import gemelo_hombro as G
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    os.makedirs(INFORME, exist_ok=True)
    sesiones = sorted(os.listdir(DATOS)) if os.path.isdir(DATOS) else []
    ses_datos = [s for s in sesiones if s.endswith("_datos") and os.path.exists(os.path.join(DATOS, s, "x1.csv"))]
    ses_pid = [s for s in sesiones if s.endswith("_pid")]
    if args.sesion:
        ses_datos = [s for s in ses_datos if args.sesion in s] or ses_datos
    if not ses_datos:
        sys.exit("No hay datos: primero  python ensayo_hombro.py datos")
    print(f"Sesiones de datos: {', '.join(ses_datos)}")
    entreno, valid = [], []
    for s in ses_datos:
        for x in ("x1", "x2", "x4"):
            r = os.path.join(DATOS, s, f"{x}.csv")
            if os.path.exists(r):
                u, th, w = cargar_serie(r)
                if x == "x4":       # el ultimo 20 % del aleatorio no se usa para entrenar
                    n = int(len(u) * 0.8)
                    entreno.append((u[:n], th[:n], w[:n])); valid.append((u[n:], th[n:], w[n:]))
                else:
                    entreno.append((u, th, w))
        r = os.path.join(DATOS, s, "x3.csv")
        if os.path.exists(r):
            valid.append(cargar_serie(r))

    print("\n1) Identificando el modelo fisico del hombro (unos minutos)...")
    p, rms = G.ajustar(entreno)
    pv = [p[k] for k in G.NOMBRES]
    e_val0, _ = G.error_tramos(pv, valid)
    print("   Parametros:", ", ".join(f"{k}={v}" for k, v in p.items()))
    print(f"   Error en tramos de 1 s: validacion {e_val0:.2f} grados")

    print("\n2) Entrenando la red neuronal residual...")
    X, Y = G.datos_red(pv, entreno)
    Xv, Yv = G.datos_red(pv, valid, maximo=8000)
    print(f"   {len(X)} muestras de entreno, {len(Xv)} de validacion")
    red = G.MLP(X.shape[1]); red.entrenar(X, Y, epocas=args.epocas, Xv=Xv, yv=Yv)

    res = {"parametros": p, "error_ajuste": rms}
    print("\n3) Comparando gemelo sin red / con red / real (tramos de 1 s con el PWM real):")
    tabla = []
    for nombre, series in (("entreno", entreno), ("validacion", valid)):
        e0, _ = G.error_tramos(pv, series); e1, _ = G.error_tramos(pv, series, red)
        tabla.append((nombre, e0, e1)); res[f"tramos_{nombre}"] = [e0, e1]
        print(f"   {nombre:10s} sin red {e0:.3f}   con red {e1:.3f} grados ({(1 - e1 / e0) * 100:+.0f} %)")

    json.dump({"motor": "hombro", "parametros": p, "error_ajuste_grados": rms,
               "error_validacion_grados": e_val0}, open(os.path.join(AQUI, "modelo_hombro.json"), "w"), indent=2)
    j = red.a_json(); j["error"] = res
    json.dump(j, open(os.path.join(AQUI, "red_hombro.json"), "w"), indent=1)
    open(os.path.join(AQUI, "red_hombro.h"), "w").write(red.a_cabecera())

    # --- grafica 1: chirp de validacion, tramos de 1 s
    r = os.path.join(DATOS, ses_datos[-1], "x3.csv")
    if os.path.exists(r):
        u, th, w = cargar_serie(r)
        _, (U, TH, A0) = G.error_tramos(pv, [(u, th, w)])
        _, (_, _, A1) = G.error_tramos(pv, [(u, th, w)], red)
        t = np.arange(TH.size) * G.DT
        fig, ax = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
        ax[0].plot(t, TH.ravel(), "k", lw=1.2, label="real")
        ax[0].plot(t, A0.ravel(), "--", color="C1", lw=1, label=f"gemelo sin red ({np.sqrt(np.mean((A0 - TH) ** 2)):.2f}° RMS)")
        ax[0].plot(t, A1.ravel(), ":", color="C2", lw=1.6, label=f"gemelo con red ({np.sqrt(np.mean((A1 - TH) ** 2)):.2f}° RMS)")
        ax[0].set_ylabel("ángulo (°)"); ax[0].legend(fontsize=8); ax[0].grid(alpha=0.3)
        ax[0].set_title("Barrido senoidal (validación, no usado para entrenar). El gemelo recibe el mismo PWM, tramos de 1 s")
        ax[1].plot(t, (A0 - TH).ravel(), color="C1", lw=0.8, label="error sin red")
        ax[1].plot(t, (A1 - TH).ravel(), color="C2", lw=0.8, label="error con red")
        ax[1].set_ylabel("error (°)"); ax[1].set_xlabel("tiempo (s)"); ax[1].grid(alpha=0.3); ax[1].legend(fontsize=8)
        fig.tight_layout(); fig.savefig(os.path.join(INFORME, "gemelo_chirp.png"), dpi=130); plt.close(fig)

    # --- grafica 2: lazo cerrado, el gemelo hace las mismas pruebas de PID que el brazo
    md_lc = []
    if ses_pid:
        ses = os.path.join(DATOS, ses_pid[-1]); info = json.load(open(os.path.join(ses, "sesion.json")))
        cfg = {k: info[k] for k in ("kp", "ki", "kd", "f", "zm", "vmax", "vsuj", "adel", "cv", "cvl", "czf", "ctol", "crep", "lim")}
        casos = [a for a in sorted(os.listdir(ses)) if a.startswith("escalon_") and a.endswith("sube.csv")]
        fig, ejes = plt.subplots(len(MODOS), 1, figsize=(10, 3.2 * len(MODOS)), sharex=True)
        errs = {"sin red": [], "con red": []}
        for (nombre, clave, _, mov), ax in zip(MODOS, np.atleast_1d(ejes)):
            c2 = dict(cfg); c2["rampa"] = 40 if clave == "pid_rampa" else 0
            for j, a in enumerate(x for x in casos if x.startswith(f"escalon_{clave}_")):
                d = leer_csv(os.path.join(ses, a)); P = float(a.split("_")[-2]); n = len(d["t"])
                S0, _ = G.lazo_cerrado(pv, None, c2, info["CPR"], mov, P, d["ang"][0], n)
                S1, _ = G.lazo_cerrado(pv, red, c2, info["CPR"], mov, P, d["ang"][0], n)
                e0, e1 = np.sqrt(np.mean((S0 - d["ang"]) ** 2)), np.sqrt(np.mean((S1 - d["ang"]) ** 2))
                errs["sin red"].append(e0); errs["con red"].append(e1)
                md_lc.append(f"| {nombre} | 0 → {P:g} | {e0:.2f} | {e1:.2f} |")
                ax.plot(d["t"], d["ang"], "k", lw=1.3, label="real" if j == 0 else None)
                ax.plot(d["t"], S0, "--", color="C1", lw=1, label="gemelo sin red" if j == 0 else None)
                ax.plot(d["t"], S1, ":", color="C2", lw=1.6, label="gemelo con red" if j == 0 else None)
            ax.set_title(nombre, fontsize=10); ax.set_ylabel("ángulo (°)"); ax.grid(alpha=0.3); ax.legend(fontsize=8)
        np.atleast_1d(ejes)[-1].set_xlabel("tiempo (s)")
        fig.suptitle("El gemelo hace la misma prueba que el brazo (mismo control y objetivo, sin mirar el brazo)", fontsize=10)
        fig.tight_layout(); fig.savefig(os.path.join(INFORME, "gemelo_lazo_cerrado.png"), dpi=130); plt.close(fig)
        res["lazo_cerrado"] = {k: float(np.mean(v)) for k, v in errs.items() if v}

    # --- informe
    md = ["# Gemelo digital del hombro", "", "## Modelo físico identificado", "",
          "aceleración = K·u_ef + g1·sin θ + g2·cos θ − (b [+ bf con freno])·ω − c·tanh(ω/5),   u_ef = signo(u)·max(|u| − u0, 0)", "",
          "| Parámetro | Valor | Significado |", "|---|---|---|"]
    sig = {"K": "ganancia del PWM (°/s² por unidad de PWM)", "b": "rozamiento viscoso (1/s)", "c": "rozamiento seco (°/s²)",
           "u0": "zona muerta del motor (PWM)", "bf": "frenado extra en corto (1/s)", "g1": "gravedad, término seno (°/s²)",
           "g2": "gravedad, término coseno (°/s²)"}
    md += [f"| {k} | {v} | {sig[k]} |" for k, v in p.items()]
    md += ["", "## Gemelo sin red frente a gemelo con red", "",
           "Error RMS del ángulo simulado frente al real, simulando tramos de 1 s con el mismo PWM que recibió el brazo.", "",
           "| Datos | Gemelo sin red (°) | Gemelo con red (°) | Mejora |", "|---|---|---|---|"]
    md += [f"| {n} | {a:.3f} | {b:.3f} | {(1 - b / a) * 100:+.0f} % |" for n, a, b in tabla]
    if md_lc:
        md += ["", "### Lazo cerrado: el gemelo repite las pruebas de PID", "",
               "| Modo | Escalón | Error RMS sin red (°) | Error RMS con red (°) |", "|---|---|---|---|"] + md_lc
    md += ["", "Gráficas: `gemelo_chirp.png`, `gemelo_lazo_cerrado.png`. Red: 5 entradas (ω, PWM, freno, sin θ, cos θ),"
           " 2 capas ocultas de 16 (tanh), salida = aceleración que le falta al modelo. Validación = barrido senoidal y el"
           " último 20 % de los movimientos aleatorios (nunca vistos al entrenar).", ""]
    open(os.path.join(INFORME, "resultados_gemelo.md"), "w", encoding="utf-8").write("\n".join(md))
    print("\n".join(md))
    print(f"\nGuardado: modelo_hombro.json, red_hombro.json, red_hombro.h e informe en {INFORME}")


# =================================================================== main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", choices=["calibrar", "pid", "datos", "gemelo", "todo", "informe"])
    ap.add_argument("--puerto", default="COM5")
    ap.add_argument("--puntos", type=float, nargs="+", default=[30, 60, 90])
    ap.add_argument("--rep", type=float, default=45)
    ap.add_argument("--veces", type=int, default=10)
    ap.add_argument("--medir", action="store_true")
    ap.add_argument("--zm", type=float, default=None)
    ap.add_argument("--minutos", type=float, default=5)
    ap.add_argument("--epocas", type=int, default=150)
    ap.add_argument("--sesion", default="")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(errors="replace")      # consola de Windows sin algunos simbolos
    except AttributeError:
        pass
    sys.path.insert(0, AQUI)
    if args.que == "gemelo":
        return gemelo(args)
    if args.que == "informe":       # rehace el informe de la ultima sesion de PID
        s = sorted(x for x in os.listdir(DATOS) if x.endswith("_pid"))
        return informe_pid(os.path.join(DATOS, s[-1]))
    con = Conexion(args.puerto)
    try:
        if args.que == "calibrar":
            calibrar(con, args)
        if args.que in ("pid", "todo"):
            pruebas_pid(con, args)
        if args.que in ("datos", "todo"):
            recoger_datos(con, args)
    except KeyboardInterrupt:
        con.enviar("p"); print("\nParado (motor frenado).")
    if args.que == "todo":
        gemelo(args)


if __name__ == "__main__":
    main()
