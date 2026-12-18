# Firmware (ESP32)

| Carpeta | Para qué sirve |
|---|---|
| `mando_brazo/` | **Firmware principal.** Mando PS4 (Bluepad32) + órdenes del dashboard. PID en base y hombro, servos con rampa, rangos en NVS. Placa `esp32_bluepad32 > ESP32 Dev Module`. |
| `mando_brazo/sim/` | Cabeceras falsas de Arduino y motores simulados para compilar el `.ino` real en Linux (`g++ -O2 -std=gnu++17 -Isim/include sim/sim_main.cpp -o sim_brazo`). |
| `pruebas/test_2motores` | Prueba de los dos motores DC y sus encoders. |
| `pruebas/test_servo` | Prueba de un servo (ángulo, µs, barrido, cambio de pin). |
| `pruebas/diagnostico_encoder` | Cuenta flancos de cada encoder para detectar cables o encoders fallando. |
| `pruebas/prueba_m1`, `velocidad_m1`, `posicion_m1` | Primeros pasos con el motor de la base: girar, medir velocidad, ir a una posición. |
| `pruebas/identificacion_m1` | Excitación (escalones, PRBS, chirp, libre) para identificar el modelo del motor (`gemelo_digital/identificar.py`). |
| `versiones_anteriores/pid_m1` | Primer PID de la base (ganancias Kp 13,31 · Ki 0,53 · Kd 0,341 · F 24). |
| `versiones_anteriores/ir_contando*` | Control sin PID: ir por cuentas, rápido y luego frenado lento. |
| `versiones_anteriores/pid_hombro` | PID solo del hombro combinado con "contando". |
| `versiones_anteriores/brazo_2dc_3servos` | Primer firmware completo con el dashboard original. |
| `versiones_anteriores/brazo_3dc_2servos` | Configuración inicial de 3 DC + 2 servos (descartada). |

Nota ESP32: no uses `inline` junto a `IRAM_ATTR` (da error de enlazado "dangerous relocation").
