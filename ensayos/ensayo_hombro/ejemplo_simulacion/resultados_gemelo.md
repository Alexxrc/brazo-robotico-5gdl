# Gemelo digital del hombro

## Modelo físico identificado

aceleración = K·u_ef + g1·sin θ + g2·cos θ − (b [+ bf con freno])·ω − c·tanh(ω/5),   u_ef = signo(u)·max(|u| − u0, 0)

| Parámetro | Valor | Significado |
|---|---|---|
| K | 6.5899 | ganancia del PWM (°/s² por unidad de PWM) |
| b | 20.6086 | rozamiento viscoso (1/s) |
| c | 1.0 | rozamiento seco (°/s²) |
| u0 | 12.5198 | zona muerta del motor (PWM) |
| bf | 65.5657 | frenado extra en corto (1/s) |
| g1 | 17.974 | gravedad, término seno (°/s²) |
| g2 | 33.4117 | gravedad, término coseno (°/s²) |

## Gemelo sin red frente a gemelo con red

Error RMS del ángulo simulado frente al real, simulando tramos de 1 s con el mismo PWM que recibió el brazo.

| Datos | Gemelo sin red (°) | Gemelo con red (°) | Mejora |
|---|---|---|---|
| entreno | 0.639 | 0.274 | +57 % |
| validacion | 0.587 | 0.270 | +54 % |

### Lazo cerrado: el gemelo repite las pruebas de PID

| Modo | Escalón | Error RMS sin red (°) | Error RMS con red (°) |
|---|---|---|---|
| PID con rampa 40 °/s (como el mando) | 0 → 30 | 1.15 | 0.38 |
| PID con rampa 40 °/s (como el mando) | 0 → 60 | 1.07 | 1.07 |
| PID con rampa 40 °/s (como el mando) | 0 → 90 | 0.85 | 1.08 |
| PID con escalon | 0 → 30 | 1.35 | 0.39 |
| PID con escalon | 0 → 60 | 1.04 | 0.34 |
| PID con escalon | 0 → 90 | 1.52 | 0.56 |
| Sin PID (contando) | 0 → 30 | 0.53 | 0.28 |
| Sin PID (contando) | 0 → 60 | 1.28 | 0.53 |
| Sin PID (contando) | 0 → 90 | 2.94 | 1.19 |

Gráficas: `gemelo_chirp.png`, `gemelo_lazo_cerrado.png`. Red: 5 entradas (ω, PWM, freno, sin θ, cos θ), 2 capas ocultas de 16 (tanh), salida = aceleración que le falta al modelo. Validación = barrido senoidal y el último 20 % de los movimientos aleatorios (nunca vistos al entrenar).
