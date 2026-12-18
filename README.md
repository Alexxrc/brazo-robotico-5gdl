# Brazo robótico de 5 GDL con control PID, gemelo digital y red neuronal

Brazo robótico de bajo coste (168 €) diseñado en Onshape, impreso en 3D y gobernado por una **ESP32**.
Proyecto realizado en diciembre de 2026.

> [!WARNING]
> **Aviso:** la memoria del proyecto ([`docs/Memoria_Brazo_Robotico.pdf`](docs/Memoria_Brazo_Robotico.pdf)) ha sido generada con ayuda de una IA y podría contener errores.
> Si tienes cualquier duda, escribe a **[ruizcabelloalejandro04@gmail.com](mailto:ruizcabelloalejandro04@gmail.com)**.

![Modelo 3D del brazo en el dashboard](docs/figuras/dashboard_3d.png)

**Lo más destacado**

- 5 grados de libertad: base y hombro con **motores DC con encoder y PID propio a 200 Hz**; codo, muñeca y pinza con servos.
- Control con **mando de PS4** (Bluetooth, Bluepad32) o desde un **dashboard web 3D** con cinemática inversa y trayectorias en línea recta.
- Ganancias del PID obtenidas **optimizando sobre un modelo identificado** del motor (Nelder-Mead, robusto a ±20 % de error del modelo).
- **Gemelo digital** del brazo (modelo físico + **red neuronal residual** que corrige lo que el modelo no explica) y botón de sincronización con el brazo real.
- **Ensayo automático de repetibilidad** (ISO 9283) con y sin PID: el PID deja la punta a **1,6 mm** del punto mandado frente a **7,4 mm** sin PID.

---

## Fotos y despiece

![Despiece lateral del brazo](fotos/04_despiece_lateral.png)

| | | |
|---|---|---|
| ![Montado](fotos/01_brazo_montado.png) | ![Montado, fondo oscuro](fotos/02_brazo_montado_oscuro.png) | ![Muñeca y pinza](fotos/06_detalle_pinza.png) |

Más renders y el **desglose pieza a pieza** (qué archivo del CAD es cada una) en [`fotos/`](fotos/).

---

## Visualización interactiva

**[Ver la visualización 3D online](https://alexxrc.github.io/brazo-robotico-5gdl/visualizacion/)** · o abre [`visualizacion/index.html`](visualizacion/index.html) en local (funciona sin internet).
Puedes desmontar el brazo pieza a pieza en 3D, ver cómo se monta, seguir cada cable desde el motor hasta su pin de la ESP32,
jugar con las ganancias del PID y ver los resultados reales del ensayo. Detalles en [`visualizacion/LEEME.md`](visualizacion/LEEME.md).

| Click en una pieza para saber qué es | Click en un cable para seguir su recorrido |
|---|---|
| ![Explorar piezas](docs/figuras/visualizacion_3d.png) | ![Electrónica y cables](docs/figuras/visualizacion_cables.png) |

---

## Índice

1. [Resultados](#resultados)
2. [Hardware](#hardware)
3. [Lista de componentes](#lista-de-componentes)
4. [Arquitectura del software](#arquitectura-del-software)
5. [Estructura del repositorio](#estructura-del-repositorio)
6. [Puesta en marcha](#puesta-en-marcha)
7. [Cómo llegamos hasta aquí](#cómo-llegamos-hasta-aquí)
8. [Limitaciones y mejoras](#limitaciones-y-mejoras)
9. [Documentación](#documentación)

---

## Resultados

Ensayo real "Recoger y dejar": 4 puntos × 10 repeticiones con PID y otras tantas sin PID (80 llegadas).
Datos en bruto en [`ensayos/datos_reales/`](ensayos/datos_reales/). Los ángulos son los medidos por los encoders; la posición
de la punta se calcula con la geometría final del brazo (antebrazo de 52 mm), en `20261214_145200_geometria_final.json`.

| Métrica (punta de la pinza)            | Con PID     | Sin PID ("contando") |
|----------------------------------------|-------------|----------------------|
| Error medio respecto al punto mandado  | **1,59 mm** | 7,37 mm              |
| Repetibilidad RP (ISO 9283)            | **0,65 mm** | 0,38 mm              |
| Llegadas a menos de 5 mm del objetivo  | **100 %**   | 0 %                  |
| Tiempo medio de llegada                | **1,84 s**  | 2,56 s               |

Sin PID el brazo se para siempre en el mismo sitio (buena repetibilidad), pero **se queda corto**; el PID corrige ese error
y además llega un 28 % antes.

![Resumen del ensayo](docs/figuras/resumen_barras.png)
![Curvas de movimiento de base y hombro](docs/figuras/curvas_movimiento.png)

Gemelo digital del motor de la base: el modelo físico identificado reproduce el ángulo real con ~0,35° de error;
con la red residual baja a ~0,27° en datos de validación.

---

## Hardware

| Articulación | Actuador | Control | Rango medido (cero = brazo recto arriba) |
|---|---|---|---|
| Base | JGB37-520 12 V 37 rpm con encoder Hall | PID (o "contando") | −178,5° a 135,7° |
| Hombro | JGB37-520 12 V 20 rpm con encoder Hall | PID (o "contando") | −85° a 86,9° |
| Codo | Servo MG90S (antebrazo acortado a 52 mm, 71 g) | Servo | −90° a 65° |
| Muñeca (giro) | Servo MG90S | Servo | −90° a 90° |
| Pinza (TPU) | Servo MG90S | Servo | 0 a 30° |

- **Control:** ESP32 DevKit V1 (CP2102). **Driver:** un TB6612FNG para los dos motores DC.
- **Servos:** tres MG90S (codo, muñeca y pinza), todos desde la misma UBEC.
- **Energía:** LiPo 3S 1500 mAh directa a los motores, UBEC 5/6 V 3 A para servos y lógica, interruptor XT60 y alarma de LiPo.
- **Encoders:** cuadratura x4 por interrupción (44 cuentas por vuelta del motor). CPR del eje de salida ≈ 11 880 (base) y ≈ 22 264 (hombro).
- **Cotas (modelo final de Onshape):** hombro a 118,7 mm del suelo, brazo 122 mm, antebrazo 52 mm, pinza 90 mm.
  La punta alcanza puntos entre ≈187 y 264 mm del eje del hombro.

**Pines**

| Señal | Pin ESP32 |
|---|---|
| Base: PWMA / AIN1 / AIN2 | D25 / D26 / D27 |
| Base: encoder A / B | D34 / D35 |
| Hombro: PWMB / BIN1 / BIN2 | D14 / D13 / D4 |
| Hombro: encoder A / B | D36 (VP) / D39 (VN) |
| STBY del TB6612 | D19 |
| Servos: codo / muñeca / pinza | D23 / D18 / D17 |

Encoders alimentados a 3,3 V; todas las masas comunes. Esquema interactivo completo en
[`electronica/esquema.html`](electronica/esquema.html) (ábrelo en el navegador).

![Esquema de conexiones](electronica/wiring_full_en.png)

## Lista de componentes

Precios pagados en diciembre de 2026 (pueden haber cambiado). Enlaces limpios, sin parámetros de seguimiento.

| Componente | Uso | Cant. | Coste (€) | Dónde |
|---|---|---|---|---|
| ESP32 DevKit V1 (CP2102) con placa de expansión | Control | 1 | 9,83 | [AliExpress](https://es.aliexpress.com/item/1005008503831020.html) |
| Batería LiPo 3S 11,1 V 1500 mAh (XT60) | Alimentación | 2 | 38,00 | [Amazon](https://www.amazon.es/dp/B07Y67MKQB) |
| Driver TB6612FNG (pack de 2) | Motores DC | 1 | 6,99 | [Amazon](https://www.amazon.es/dp/B09MN8F1SD) |
| Motor JGB37-520 12 V 20 rpm con encoder Hall y soporte | Hombro | 1 | 15,59 | [AliExpress](https://es.aliexpress.com/item/1005010660653527.html) |
| Motor JGB37-520 12 V 20 rpm con encoder Hall y soporte | Repuesto | 1 | 15,59 | [AliExpress](https://es.aliexpress.com/item/1005010660653527.html) |
| Motor JGB37-520 12 V 37 rpm con encoder Hall y soporte | Base | 1 | 16,49 | [AliExpress](https://es.aliexpress.com/item/1005010660653527.html) |
| Bridas de acoplamiento para eje de 6 mm (5 uds.) | Ejes de los motores | 1 | 8,60 | [Amazon](https://www.amazon.es/dp/B0CCP94GQB) |
| UBEC 5/6 V 3 A | Servos y lógica | 1 | 6,99 | [Amazon](https://www.amazon.es/dp/B089SH9YWV) |
| Interruptor general 30 A con XT60 | Alimentación | 1 | 9,63 | [AliExpress](https://es.aliexpress.com/item/1005007641506891.html) |
| Cable adaptador XT60 macho–hembra | Alimentación | 1 | 3,81 | [Amazon](https://www.amazon.es/dp/B0FQCJWZYH) |
| Alarma de tensión LiPo (pack de 2) | Protección de la batería | 1 | 7,99 | [Amazon](https://www.amazon.es/dp/B07DK3R4SY) |
| Filamento PETG JAYO 1,75 mm (2 × 1,1 kg) | Piezas impresas | 1 | 22,99 | [Amazon](https://www.amazon.es/dp/B0BHRHF95X) |
| Filamento TPU 95A JAYO 1,75 mm (0,5 kg) | Pinza | 1 | 14,99 | [Amazon](https://www.amazon.es/dp/B08BYKJ22J) |
| Tornillería M3 (900 piezas) | Montaje | 1 | 9,99 | [Amazon](https://www.amazon.es/dp/B0DSFWD6ZG) |
| Servo MG90S | Codo, muñeca y pinza | 3 | — | ya los teníamos |
| **Subtotal** | | | **187,48** | |
| Descuento | | | −19,00 | |
| **Total** | | | **168,48** | |

En el enlace de los motores JGB37-520 se elige la variante (12 V, 20 o 37 rpm, con soporte). Los precios de AliExpress incluyen el envío que pagamos.

---

## Arquitectura del software

![Arquitectura](docs/figuras/arquitectura.png)

- **Firmware** ([`firmware/mando_brazo`](firmware/mando_brazo/)): cada motor DC es una estructura `Eje` con su PID
  (anti-windup, derivada sobre la medida, zona muerta con histéresis y rampa del objetivo), su modo sin PID
  ("contando": rápido y luego frenado lento), rangos guardados en la NVS y protecciones (encoder que no cuenta,
  sentido invertido, no llega). Lazo a 200 Hz. Entiende el mando PS4 y órdenes por USB a la vez.
- **Dashboard** ([`dashboard/`](dashboard/)): servidor en Python (solo `pyserial`; `numpy` para el gemelo) y página
  web con three.js. Modelo 3D con las mallas del CAD, cinemática inversa, puntos guardados, rangos, ensayo de
  repetibilidad con gráficas, sincronización del gemelo y autotune.
- **Gemelo digital** ([`gemelo_digital/`](gemelo_digital/)): identificación del motor (escalones, PRBS, chirp),
  modelo físico con gravedad y rozamiento, red neuronal residual (MLP) y ajuste robusto del PID en simulación.
  URDF del brazo para MuJoCo.
- **Homing:** manual por referencia. Se enciende con el brazo recto hacia arriba sobre sus marcas (o se pulsa
  "fijar cero" / orden `z`) y esa posición es el cero de los encoders.

---

## Estructura del repositorio

```
├── firmware/
│   ├── mando_brazo/            ← FIRMWARE PRINCIPAL (mando PS4 + dashboard, PID en base y hombro)
│   │   └── sim/                  arnés para compilar el .ino real en Linux con motores simulados
│   ├── pruebas/                  sketches de prueba y diagnóstico (motores, servos, encoders, identificación)
│   └── versiones_anteriores/     evolución del control (pid_m1, ir_contando, pid_hombro, ...)
├── dashboard/                  dashboard web 3D con IK, ensayos, gemelo y autotune (LEEME.txt)
├── gemelo_digital/             identificación, modelo, red residual, ajuste del PID y URDF del brazo
│   ├── autotune/
│   ├── brazo/                    brazo.urdf + mallas
│   └── datos_m1/                 datos reales del motor de la base
├── ensayos/
│   ├── ensayo_hombro/            kit de ensayos del hombro (CPR, PID vs sin PID, datos para la red)
│   └── datos_reales/             ensayo de repetibilidad real del 14-dic (.json + CSV)
├── fotos/                      renders del brazo montado y despiezado + desglose de piezas
├── visualizacion/              página web 3D interactiva para explicar el proyecto (abrir index.html)
├── electronica/                esquema interactivo, cableado, protoboard y foto
├── cad/onshape_stl/            piezas del ensamblaje final de Onshape (STL, mm)
└── docs/                       memoria, presentaciones (ES/EN), guía de estudio, figuras y scripts que las generan
```

---

## Puesta en marcha

### 1. Firmware

1. Arduino IDE → *Board Manager* → instala **esp32_bluepad32** (para el mando PS4).
2. Placa: `esp32_bluepad32 > ESP32 Dev Module`. Abre `firmware/mando_brazo/mando_brazo.ino` y súbelo.
3. **Enciende con el brazo recto hacia arriba** (es el cero de base y hombro).
4. Empareja el mando: mantén SHARE + PS hasta que la luz parpadee rápido.

| Mando | Acción |
|---|---|
| Joystick izquierdo ↔ / ↕ | Base / hombro (con PID se mueve el objetivo y el PID lo sigue) |
| Joystick derecho ↕ / ↔ | Codo / muñeca |
| L2 / R2 | Abrir / cerrar pinza |
| OPTIONS | PID on/off en base y hombro |

Órdenes por el monitor serie (115200, *Newline*): `b 30`, `h -20`, `c 45`, `casa`, `p` (parar), `z` (fijar cero),
`pid b 0`, `lim`, `kp b 10`, `guardar`… La lista completa está al principio del `.ino`.

### 2. Dashboard

```bash
cd dashboard
python -m pip install pyserial numpy
python dashboard.py                 # puerto COM5 por defecto; otro: --puerto COM7
python dashboard.py --sim           # sin brazo, para probar
```

Se abre en `http://localhost:8000`. Instrucciones detalladas en [`dashboard/LEEME.txt`](dashboard/LEEME.txt).

### 3. Probar el firmware sin hardware (Linux)

```bash
cd firmware/mando_brazo
g++ -O2 -std=gnu++17 -Isim/include sim/sim_main.cpp -o sim_brazo
cd ../../dashboard
python dashboard.py --sim-firmware ../firmware/mando_brazo/sim_brazo
```

### 4. Gemelo digital

```bash
cd gemelo_digital
python identificar.py COM5      # con firmware/pruebas/identificacion_m1 cargado: captura y ajusta el modelo
(cd datos_m1 && python ../identificar.py --solo-ajuste)   # o solo ajusta con los datos ya guardados
python red_residual.py          # entrena la red residual con datos_m1/ y exporta red_m1.h
python ajuste_pid_sim.py        # busca ganancias robustas en simulación
```

---

## Cómo llegamos hasta aquí

1. **Electrónica.** Partimos de la electrónica de un compañero, la entendimos pieza a pieza y dibujamos un
   esquema pin a pin. Se probaron motores y servos por separado ([`firmware/pruebas`](firmware/pruebas/)).
2. **Configuración de actuadores.** Pasamos de 3 DC + 2 servos a **2 DC + 3 servos** para usar un solo driver.
3. **Encoders.** Lectura en cuadratura x4 con tabla de transiciones. Diagnosticamos que la base "perdía cuentas":
   en realidad el cuerpo del motor giraba dentro de su soporte.
4. **Primer PID e identificación** del motor de la base; ganancias optimizadas en simulación y validadas en el real.
5. **Gemelo digital**: URDF desde Onshape, modelo físico y red neuronal residual.
6. **"Contando"**: control sin PID rápido + frenado lento, útil como referencia para comparar.
7. **Codo**: con el primer diseño el MG90S no levantaba el antebrazo (hacían falta ≈1,6 kg·cm). En vez de poner un servo más grande,
   acortamos el antebrazo en Onshape (codo → muñeca de 104 a 52 mm, de 172 a 71 g): el codo pide ahora ≈0,7 kg·cm y el mismo MG90S va perfecto.
8. **Mando PS4 + dashboard con IK**, rangos guardados en la ESP32 y PID en base y hombro.
9. **Ensayos**: kit del hombro, ensayo de repetibilidad ISO 9283 automático y sincronización del gemelo con autotune.
10. **Entrega**: memoria, presentación en español e inglés y guía de estudio.

---

## Limitaciones y mejoras

- El encoder está **antes de la reductora**: no ve la holgura de la brida del hombro (≈0,5–0,7° al subir).
  Mejora: prisioneros metálicos + Loctite o brida metálica.
- **Homing manual**: la posición se pierde al apagar. Mejora: finales de carrera y homing automático.
- El codo es un servo sin realimentación; para la punta se usa su ángulo mandado.
- La sincronización del gemelo y el autotune del dashboard se han probado sobre todo en simulación.

---

## Documentación

| Documento | Descripción |
|---|---|
| [Memoria (PDF)](docs/Memoria_Brazo_Robotico.pdf) | Memoria técnica de 9 páginas (generada con ayuda de una IA: puede contener errores) |
| [Presentación (ES)](docs/Presentacion_Brazo_Robotico.pptx) | 16 diapositivas con notas |
| [Presentation (EN)](docs/Presentation_Robotic_Arm_EN.pptx) | 18 diapositivas, en inglés |
| [Guía de estudio (PDF)](docs/Guia_de_estudio_Brazo_Robotico.pdf) | Explicación de todo el proyecto + 40 preguntas |
| [`docs/fuentes/`](docs/fuentes/) | Scripts que generan las figuras, la memoria y la presentación |

---

## Contacto

Dudas sobre el proyecto: **[ruizcabelloalejandro04@gmail.com](mailto:ruizcabelloalejandro04@gmail.com)**

---

## Equipo

Alejandro Ruiz, Héctor Felip y Lucas Beltrán.

## Licencia

Código bajo licencia MIT (ver [`LICENSE`](LICENSE)). three.js se incluye con su propia licencia MIT
(`dashboard/lib/LICENSE_three.txt`).
