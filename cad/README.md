# CAD

El diseño está en **Onshape** (documento público *LUCAS brazo FINAL*):
https://cad.onshape.com/documents/05f69c641db5b0a56f0e6c09/w/cc39fe68d84fd95ce7183668/e/96ed0f6265f3a8f1ca38f3ed

`onshape_stl/` tiene todas las piezas de *Assembly 1* del modelo final, exportadas una por archivo (STL binario, mm).
Cada pieza está en su propio sistema de coordenadas, no en su posición del ensamblaje.

El único cambio respecto al primer modelo es el **antebrazo** (`Part 1 (6).stl`): se recortó el alojamiento superior para que
el MG90S del codo pueda con él. Distancia codo → muñeca: 104,3 → 52,0 mm; volumen 277 → 101 cm³; masa estimada
(PETG al 45 % + servo de la muñeca) 172 → 71 g.

El modelo simplificado por eslabones que usan el gemelo y el dashboard está en `gemelo_digital/brazo/` (URDF + mallas)
y `dashboard/mallas/`.
