"""
Autoajuste del PID del motor M1 (base).

Habla por USB con la ESP32 (que debe tener cargado pid_m1.ino), hace pruebas de
escalon, mide lo bien o mal que sale cada una y va cambiando Kp, Ki y Kd hasta
encontrar la mejor combinacion.

Uso (con el Serial Monitor del Arduino IDE CERRADO, que si no el puerto esta ocupado):
    pip install pyserial matplotlib
    python autotune_pid.py COM5

Antes de lanzarlo: marca en la referencia, bateria conectada e interruptor en I.
Para pararlo en cualquier momento: Ctrl+C (el script apaga el motor al salir).
"""
import csv
import sys
import time

import serial

PUERTO = sys.argv[1] if len(sys.argv) > 1 else "COM5"
ESCALON = 90.0            # grados de cada prueba (va a 90 y vuelve a 0)
ITERACIONES = 12          # rondas de busqueda (cada ronda ~6 pruebas de ~7 s)
INICIO = {"kp": 4.0, "ki": 0.0, "kd": 0.10}
LIMITES = {"kp": (0.5, 40.0), "ki": (0.0, 20.0), "kd": (0.0, 2.0)}
LIMITE_SEGURIDAD = 60.0   # si se pasa del objetivo mas de esto, se aborta la prueba

# Pesos de la nota (cuanto mas baja, mejor)
W_ITAE, W_SOBRE, W_FINAL, W_TEMBLOR = 1.0, 2.0, 5.0, 0.5


def abrir():
    s = serial.Serial(PUERTO, 115200, timeout=0.5)
    time.sleep(2.0)            # la ESP32 se reinicia al abrir el puerto
    s.reset_input_buffer()
    return s


def enviar(s, orden):
    s.write((orden + "\n").encode())
    s.flush()


def poner_ganancias(s, g):
    for k in ("kp", "ki", "kd"):
        enviar(s, f"{k} {g[k]:.4f}")
        time.sleep(0.05)
    time.sleep(0.2)
    s.reset_input_buffer()


def escalon(s, objetivo):
    """Lanza 'e objetivo' y devuelve una lista de (t, objetivo, angulo, pwm)."""
    s.reset_input_buffer()
    enviar(s, f"e {objetivo:.1f}")
    datos, t, inicio = [], 0.0, time.time()
    while time.time() - inicio < 8:
        linea = s.readline().decode(errors="ignore").strip()
        if not linea:
            continue
        if linea.startswith("# final"):
            break
        partes = linea.split(",")
        if len(partes) == 3:
            try:
                ob, an, pw = float(partes[0]), float(partes[1]), int(partes[2])
            except ValueError:
                continue                       # cabecera "objetivo,angulo,pwm"
            datos.append((t, ob, an, pw))
            t += 0.01                          # el ESP32 imprime cada 10 ms
            if abs(an - ob) > abs(ESCALON) + LIMITE_SEGURIDAD:
                enviar(s, "p")
                print("   !! Se ha ido demasiado lejos: motor apagado")
                return None
    time.sleep(0.3)
    s.reset_input_buffer()
    return datos


def nota(datos, desde):
    """Puntua una prueba: error acumulado, sobreoscilacion, error final y temblor."""
    if not datos or len(datos) < 50:
        return 1e6, {}
    objetivo = datos[0][1]
    salto = abs(objetivo - desde) or 1.0
    signo = 1 if objetivo > desde else -1
    itae = sum(t * abs(ob - an) for t, ob, an, _ in datos) * 0.01 / salto
    pasado = max(0.0, max(signo * (an - objetivo) for _, _, an, _ in datos))
    sobre = 100.0 * pasado / salto
    final = abs(datos[-1][1] - datos[-1][2])
    ultimos = [pw for t, _, _, pw in datos if t > datos[-1][0] - 1.0]
    temblor = sum(1 for a, b in zip(ultimos, ultimos[1:]) if a * b < 0)
    total = W_ITAE * itae + W_SOBRE * sobre + W_FINAL * final + W_TEMBLOR * temblor
    return total, {"itae": itae, "sobre%": sobre, "final": final, "temblor": temblor}


def evaluar(s, g, registro):
    poner_ganancias(s, g)
    ida = escalon(s, ESCALON)
    vuelta = escalon(s, 0.0) if ida is not None else None
    if ida is None or vuelta is None:
        poner_ganancias(s, INICIO)
        enviar(s, "g 0")
        time.sleep(3)
        registro.append({**g, "nota": 1e6})
        return 1e6, None
    n1, d1 = nota(ida, 0.0)
    n2, d2 = nota(vuelta, ESCALON)
    total = (n1 + n2) / 2
    print(f"   Kp={g['kp']:.3f} Ki={g['ki']:.3f} Kd={g['kd']:.3f}  ->  nota {total:7.2f}  "
          f"(sobre {d1.get('sobre%', 0):.1f}%, error final {d1.get('final', 0):.2f} grados)")
    registro.append({**g, "nota": total, **{f"ida_{k}": v for k, v in d1.items()}})
    return total, ida


def acotar(k, v):
    lo, hi = LIMITES[k]
    return min(hi, max(lo, v))


def main():
    print(f"Conectando a {PUERTO}...")
    s = abrir()
    enviar(s, "z")
    time.sleep(0.3)
    registro = []
    mejor = dict(INICIO)
    mejor_nota, mejor_curva = evaluar(s, mejor, registro)
    factor = 1.6
    try:
        for it in range(ITERACIONES):
            print(f"\nRonda {it + 1}/{ITERACIONES}  (mejor nota hasta ahora: {mejor_nota:.2f})")
            mejora = False
            for k in ("kp", "kd", "ki"):
                candidatos = [mejor[k] * factor, mejor[k] / factor]
                if mejor[k] == 0:
                    candidatos = [{"kp": 1.0, "kd": 0.05, "ki": 0.5}[k]]
                for v in candidatos:
                    prueba = dict(mejor)
                    prueba[k] = acotar(k, v)
                    if prueba == mejor:
                        continue
                    n, curva = evaluar(s, prueba, registro)
                    if n < mejor_nota:
                        mejor, mejor_nota, mejor_curva, mejora = prueba, n, curva, True
                        break
            if not mejora:
                factor = 1 + (factor - 1) / 2
                print(f"   Sin mejora: afino mas (factor {factor:.2f})")
                if factor < 1.05:
                    break
    except KeyboardInterrupt:
        print("\nInterrumpido.")
    finally:
        poner_ganancias(s, mejor)
        enviar(s, "g 0")
        time.sleep(2)
        enviar(s, "p")
        s.close()

    print("\n==============================")
    print(f"MEJOR: kp {mejor['kp']:.3f}   ki {mejor['ki']:.3f}   kd {mejor['kd']:.3f}   (nota {mejor_nota:.2f})")
    print("Escribelos en el monitor (kp ..., ki ..., kd ...) o pasamelos y los dejo fijos.")
    with open("autotune_registro.csv", "w", newline="") as f:
        campos = sorted({c for r in registro for c in r})
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(registro)
    print("Todas las pruebas guardadas en autotune_registro.csv")

    if mejor_curva:
        with open("autotune_mejor_curva.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t", "objetivo", "angulo", "pwm"])
            w.writerows(mejor_curva)
        try:
            import matplotlib.pyplot as plt
            t = [d[0] for d in mejor_curva]
            fig, (a1, a2) = plt.subplots(2, 1, sharex=True, figsize=(8, 6))
            a1.plot(t, [d[1] for d in mejor_curva], "--", label="objetivo")
            a1.plot(t, [d[2] for d in mejor_curva], label="angulo")
            a1.set_ylabel("grados"); a1.legend(); a1.grid(True)
            a2.plot(t, [d[3] for d in mejor_curva], color="tab:orange")
            a2.set_ylabel("PWM"); a2.set_xlabel("s"); a2.grid(True)
            fig.suptitle(f"Mejor PID: Kp={mejor['kp']:.2f} Ki={mejor['ki']:.2f} Kd={mejor['kd']:.3f}")
            plt.tight_layout(); plt.savefig("autotune_mejor_curva.png"); plt.show()
        except ImportError:
            pass


if __name__ == "__main__":
    main()
