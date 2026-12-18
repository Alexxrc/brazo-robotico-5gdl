# Ensayos del hombro (2026-12-14T11:42:52)

CPR 22000, codo a 0 grados, limites -100..100 grados. PID: Kp 13.31, Ki 0.53, Kd 0.341, PWM minimo 24, zona muerta 0.5 grados. Sin PID (contando): rapido 70, lento 35, zona de frenado 15 grados, tolerancia 1.0 grados.

Medidas con el encoder del motor (antes de la reductora): no ven la holgura de la reductora ni de la brida.

## Respuesta a escalones

t establecimiento = desde que se manda hasta que entra y se queda a ±2° del objetivo. t quieto = hasta que deja de moverse (±0,2°). Error en régimen = media del último 0,5 s − objetivo.

| Modo | Escalón | t subida 10-90 % (s) | t establecimiento ±2° (s) | t quieto (s) | Sobreoscilación (°) | Error en régimen (°) |
|---|---|---|---|---|---|---|
| PID con rampa 40 °/s (como el mando) | 0 → 30 | 0.76 | 1.14 | 1.49 | 0.00 | -0.46 |
| PID con rampa 40 °/s (como el mando) | 30 → 0 | 0.84 | 1.34 | 9.59 | 0.00 | +1.06 |
| PID con escalon | 0 → 30 | 0.65 | 0.87 | 1.25 | 0.00 | -0.46 |
| PID con escalon | 30 → 0 | 0.74 | 1.16 | 12.37 | 0.00 | +1.15 |
| Sin PID (contando) | 0 → 30 | 2.00 | 2.31 | 2.42 | 0.00 | -0.91 |
| Sin PID (contando) | 30 → 0 | 4.08 | 4.54 | 4.76 | 0.00 | +0.97 |

## Medias por modo

| Modo | t subida (s) | t establecimiento (s) | t quieto (s) | Sobreoscilación (°) | \|Error en régimen\| medio (°) | PWM máximo |
|---|---|---|---|---|---|---|
| PID con rampa 40 °/s (como el mando) | 0.80 | 1.24 | 5.54 | 0.00 | 0.76 | 124 |
| PID con escalon | 0.70 | 1.01 | 6.80 | 0.00 | 0.80 | 160 |
| Sin PID (contando) | 3.04 | 3.42 | 3.59 | 0.00 | 0.94 | 70 |

## Precisión y repetibilidad (ir varias veces al mismo punto desde casa)

Error = posición final − objetivo. Repetibilidad = 3 × desviación típica (como ISO 9283).

| Modo | Objetivo (°) | N | Error medio (°) | Desv. típica (°) | Rango (°) | Repetibilidad 3σ (°) |
|---|---|---|---|---|---|---|
| PID con rampa 40 °/s (como el mando) (encoder) | 45 | 3 | -0.47 | 0.01 | 0.02 | 0.03 |
| PID con rampa 40 °/s (como el mando) (medido a mano) | 45 | 2 | -0.65 | 0.35 | 0.50 | 1.06 |
| PID con escalon (encoder) | 45 | 3 | -0.46 | 0.01 | 0.02 | 0.03 |
| PID con escalon (medido a mano) | 45 | 3 | -0.30 | 0.62 | 1.20 | 1.87 |
| Sin PID (contando) (encoder) | 45 | 3 | -0.91 | 0.01 | 0.02 | 0.03 |
| Sin PID (contando) (medido a mano) | 45 | 3 | -0.73 | 0.25 | 0.50 | 0.75 |

Gráficas: `escalones_hombro.png`, `repetibilidad_hombro.png`.
