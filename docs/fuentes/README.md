# Fuentes de la documentación

Scripts que generaron las figuras, la memoria, la guía y la presentación. Ejecútalos **desde esta carpeta**
(las rutas son relativas: figuras en `../figuras/`, salida en `../`).

```bash
pip install matplotlib numpy python-docx
python analisis.py      # figuras del ensayo real (lee ../../ensayos/datos_reales/)
python diagramas.py     # diagramas de arquitectura y bloques del PID
python memoria.py       # ../Memoria_Brazo_Robotico.docx
python guia.py          # ../Guia_de_estudio_Brazo_Robotico.docx
npm install pptxgenjs && node deck.js <carpeta del skill pptx>   # ../Presentacion_Brazo_Robotico.pptx (usa su scripts/apply_theme.js para el tema)
```

Las figuras en inglés (`*_en.png`) y la presentación en inglés se generaron con variantes de estos scripts que no se conservan.
