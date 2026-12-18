# Visualización interactiva del brazo

Página web que explica el proyecto de forma visual. **Abre `index.html` con doble click**: funciona sin internet y sin servidor
(three.js va empaquetado dentro de `visor.js` y las mallas dentro de `modelo.js`).

Si el repositorio se publica con GitHub Pages (Settings → Pages → rama `main`, carpeta `/ (root)`), queda en
`https://<usuario>.github.io/<repo>/visualizacion/`.

## Qué tiene

- **Explorar piezas:** el brazo en 3D con las 27 piezas del ensamblaje final de Onshape. Click en una pieza → se sale de su sitio
  y el panel dice qué es, para qué sirve y lo que aprendimos con ella. Deslizadores para mover las 5 articulaciones dentro de sus
  rangos reales, despiece y una demo con el movimiento «Recoger y dejar» del ensayo real.
- **Cómo se monta:** 9 pasos; las piezas de cada paso entran volando a su sitio.
- **Electrónica y cables:** los 21 cables de los motores y servos van por el brazo, entran en la base y salen por la ventana hasta la
  mesa de electrónica (batería, interruptor, palancas, UBEC, TB6612, protoboard y ESP32), más los 22 cables de la mesa.
  Click en un cable → se resalta, el resto se atenúa (opacidad ajustable) y «Seguir el recorrido» lo recorre con una bola de luz.
  Al mover una articulación parpadean los cables que trabajan.
- **Juega con el PID:** simulación del motor de la base con el modelo identificado (`gemelo_digital/modelo_m1.json`) y el mismo PID del
  firmware, frente al modo sin PID «contando».
- **Resultados reales** del ensayo de repetibilidad (`ensayos/datos_reales/20261214_145200_geometria_final.json`).
- **Hueco para el vídeo:** guarda el vídeo como `media/video.mp4` y aparece solo. Para YouTube, pon el identificador en
  `VIDEO_YOUTUBE` dentro de `index.html`.

El motor de la base no está en el CAD y la mesa de electrónica no es un modelo real: se dibujan de forma esquemática.
Los pines y colores de los cables son los del esquema (`electronica/esquema.html`).

## Modificarla

Las fuentes están en `fuente/`:

| Archivo | Qué es |
|---|---|
| `datos.js` | Todos los textos: piezas, pasos de montaje, componentes, rutas y destino de cada cable |
| `app.js` | Escena 3D, selección, despiece, montaje y cables |
| `pid.js`, `resultados.js` | Simulación del PID y gráfica del ensayo |
| `build_modelo.py` | Genera `modelo.js` desde `dashboard/mallas/` y los datos del ensayo |

```bash
cd visualizacion/fuente
npm install
npm run build                       # vuelve a generar ../visor.js
python build_modelo.py ../modelo.js # solo si cambian las mallas o el ensayo (pip install trimesh numpy scipy)
```
