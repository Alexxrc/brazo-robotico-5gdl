# Fotos y despiece

Renders del brazo hechos con las mallas del ensamblaje final de Onshape (script: `visualizacion/fuente/render.js`,
vistas en `visualizacion/fuente/vistas_render.json`). El motor de la base no está en el CAD: se dibuja con la forma del motor del hombro.

| | |
|---|---|
| ![Montado](01_brazo_montado.png) **Montado** | ![Montado, fondo oscuro](02_brazo_montado_oscuro.png) **Montado, fondo oscuro** |
| ![Despiece lateral](04_despiece_lateral.png) **Despiece lateral** | ![Despiece en blanco](05_despiece_blanco.png) **Despiece técnico** |
| ![Detalle de la pinza](06_detalle_pinza.png) **Muñeca y pinza** | ![Despiece vertical](03_despiece_vertical.png) **Despiece vertical** |

## Desglose de piezas

| Eslabón | Pieza | Archivo en `cad/onshape_stl/` | Tipo |
|---|---|---|---|
| Base | Placa inferior | `Part 1 (8).stl` | Impresa (PETG) |
| Base | Carcasa (con la ventana de salida de cables) | `Part 1 (1).stl` | Impresa (PETG) |
| Base | Rodamiento (jaula de bolas) | `Part 1 (11).stl` | Rodamiento |
| Base | Motor de la base (M1) | (no está en el CAD) | JGB37-520 12 V 37 rpm con encoder |
| Torreta | Plato giratorio | `Part 1 (2).stl` | Impresa (PETG) |
| Torreta | Cuerpo de la torreta | `Part 1 (4).stl` | Impresa (PETG) |
| Hombro | Motor del hombro (M2): reductora, motor y encoder | `Part 1 (5).stl`, `Part 2.stl`, `Part 3.stl` | JGB37-520 12 V 20 rpm con encoder |
| Hombro | Soporte del motor | `Part 1 (9).stl` | Impresa (PETG) |
| Hombro | Carcasas del eje (2 mitades) | `Part 1 (10).stl`, `Part 1.stl` | Impresa (PETG) |
| Hombro | Tapa lateral | `Part 1 (7).stl` | Impresa (PETG) |
| Hombro | Acople / brida del eje | `Part 4.stl` … `Part 7.stl` | Impresa + eje |
| Hombro | Tornillería M3 (tornillo, arandela, tuerca ×4) | `Part 11.stl` … `Part 22.stl` | Tornillería |
| Brazo | Brazo (hombro → codo, 122 mm) | `Part 1 (3).stl` | Impresa (PETG) |
| Codo | Módulo del codo (mismas piezas que el hombro en el CAD) | — | En el brazo real lo mueve un servo MG90S (S3) |
| Antebrazo | Antebrazo (codo → muñeca, 52 mm) | `Part 1 (6).stl` | Impresa (PETG) |
| Antebrazo | Servo de la muñeca (S4) | `REF servo muneca.stl` | MG90S |
| Pinza | Adaptador de la muñeca | `Adaptador muneca.stl` | Impresa (PETG) |
| Pinza | Base de la pinza | `Base gripper.stl` | Impresa (PETG) |
| Pinza | Servo de la pinza (S5) | `REF servo pinza.stl` | MG90S |
| Pinza | Dedo motriz (engranaje en el servo) | `Dedo A motriz (servo).stl` | Impresa (TPU) |
| Pinza | Dedo libre (gira en eje M3) | `Dedo B libre (eje M3).stl` | Impresa (TPU) |

Para verlo en 3D, desmontarlo pieza a pieza y seguir los cables: [`visualizacion/index.html`](../visualizacion/index.html).
