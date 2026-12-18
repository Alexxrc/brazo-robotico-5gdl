import sys; sys.path.insert(0,'.')
from docx_util import *
from docx.enum.text import WD_BREAK
FIG='../figuras/'; PF='../../'
d=nuevo(10.5)
# ---------- portada compacta
p=d.add_paragraph(); p.paragraph_format.space_before=Pt(60); runs(p,'Robot\'s Control Architectures · UC3M',size=11,color=GREY)
p=d.add_paragraph(); r=p.add_run('Brazo robótico de 5 GDL de bajo coste con control PID'); r.bold=True; r.font.size=Pt(24); r.font.color.rgb=TEAL
P(d,'Memoria técnica de la práctica de grupo: montaje y control de una plataforma robótica',size=13,color=INK)
P(d,'Profesor: Adrián Prados · Fecha: diciembre de 2026',size=11,color=GREY)
P(d,'Equipo: Alejandro, Héctor, Lucas *(completar apellidos)*',size=11,color=GREY)
d.add_paragraph()
F(d,PF+'codigo/dashboard/captura_sim.png',15,'Modelo 3D del brazo en el dashboard (mallas exportadas de Onshape).')
P(d,'**Resumen.** Hemos construido un brazo de 5 grados de libertad (base, hombro, codo, muñeca y pinza) con dos motores DC JGB37-520 con encoder en lazo cerrado (base y hombro) y tres servos (codo, muñeca y pinza), gobernado por una ESP32. Cada motor DC tiene un PID a 200 Hz cuyas ganancias se obtuvieron por optimización (Nelder-Mead) sobre un modelo del motor identificado con datos reales. El brazo se maneja con un mando de PS4 o desde un dashboard web con cinemática inversa, trayectorias en línea recta y un ensayo automático de repetibilidad. En el ensayo real (80 llegadas) el PID lleva la punta a **1,6 mm** de media del punto mandado frente a **7,4 mm** sin PID, con repetibilidad ISO 9283 por debajo de 1 mm y llegadas un 28 % más rápidas. El coste del material comprado es de **168,48 €**.')
d.add_page_break()

# ---------- 1
H(d,'1. Objetivos y requisitos')
P(d,'El enunciado pide un brazo de bajo coste con pinza, al menos 3 GDL, 2 de ellos con motores DC en lazo cerrado mediante un PID, sensores de realimentación con un sistema de homing, un presupuesto de 150 a 180 € y la tarea final de apilar cubos. La Tabla 1 resume cómo los cumplimos.')
T(d,[['Requisito','Cómo lo cumplimos'],
 ['≥ 3 GDL con pinza','5 GDL: base y hombro (DC), codo, muñeca y pinza (servos).'],
 ['2 GDL DC en lazo cerrado con PID','Base y hombro: JGB37-520 con encoder Hall, PID propio en la ESP32 a 200 Hz.'],
 ['Sensores y homing','Encoders en cuadratura x4. Homing manual por referencia (apartado 4.3).'],
 ['Presupuesto 150–180 €','168,48 € de material comprado (apartado 3).'],
 ['PID implementado en el lenguaje elegido','C++ (Arduino) en la ESP32: anti-windup, derivada sobre la medida, zona muerta.'],
 ['Tarea: apilar cubos','Movimiento "Recoger y dejar" con IK; prueba en directo en clase.'],
 ['Extras valorados','GUI web con 3D e IK, mando PS4, PID estimado por optimización, gemelo digital con red neuronal, ensayo ISO 9283 automático.']],[5,11.5])
P(d,'*Tabla 1. Requisitos del enunciado y solución adoptada.*',size=9,color=GREY)

# ---------- 2
H(d,'2. Plataforma robótica y cambios en el CAD')
P(d,'El diseño está en Onshape. Partimos de un brazo de servos y lo adaptamos a motores DC con reductora en las dos articulaciones que deben ir en lazo cerrado. La cadena cinemática y las cotas que usa el software salen del CAD:')
T(d,[['Articulación','Actuador','Cota (mm)','Rango medido (°)'],
 ['Base (giro vertical)','JGB37-520, 37 rpm, encoder','eje a 77 del suelo','−178,5 a 135,7'],
 ['Hombro','JGB37-520, 20 rpm, encoder','eje a 118,7; brazo L1 = 122,0','−85 a 86,9'],
 ['Codo','Servo MG90S (codo rediseñado, más corto)','antebrazo 52,0','−90 a 65'],
 ['Muñeca (giro)','Servo MG90S','—','−90 a 90'],
 ['Pinza (TPU)','Servo MG90S','punta a 90 del eje de la muñeca','0 a 30']],[3.6,4.6,4.6,3.6])
P(d,'*Tabla 2. Articulaciones, actuadores y rangos medidos en el brazo real (cero = brazo recto hacia arriba).*',size=9,color=GREY)
P(d,'**Cambios principales en el CAD y en el montaje:**')
B(d,'Soportes de la base y del hombro para el motor JGB37-520 (Ø37 mm) y acoplamiento al eje de 6 mm con brida.')
B(d,'Codo: con el primer diseño el MG90S no levantaba el antebrazo. Con las masas del CAD de entonces (PETG al 45 %: torreta 329 g, brazo 450 g, antebrazo 172 g, pinza 36 g) el codo necesitaba ≈1,6 kg·cm sin carga, prácticamente el límite del MG90S. En vez de cambiar de servo, acortamos el antebrazo: en el modelo final de Onshape se recorta el alojamiento superior y la distancia codo–muñeca pasa de 104,3 a 52,0 mm. El antebrazo pasa de 172 g a 71 g (277 → 101 cm³ de PETG) y el par en el codo baja a ≈0,7 kg·cm (−58 %), así que el mismo MG90S lo mueve con margen.')
B(d,'Pinza impresa en TPU 95A para que agarre los cubos sin dañarlos; resto de piezas en PETG.')
B(d,'Electrónica alojada dentro de la base, con interruptor general accesible.')
nota(d,'**Equipo:** añadir aquí 1–2 capturas de Onshape de las piezas modificadas (soporte del motor, alojamiento del servo del codo) y una foto del brazo montado.')

# ---------- 3
H(d,'3. Selección de componentes y presupuesto')
P(d,'**Control:** ESP32 DevKit (240 MHz, dos núcleos, Bluetooth para el mando, interrupciones en cualquier pin y PWM por hardware) en lugar de un Arduino UNO, porque necesitamos leer dos encoders en cuadratura a alta frecuencia, generar 5 PWM y hablar con el mando a la vez. **Driver:** TB6612FNG (puente H doble MOSFET, 1,2 A continuos por canal, PWM hasta 100 kHz): un solo módulo controla los dos DC. **Motores:** JGB37-520 de 12 V con encoder Hall integrado, reductora metálica y soporte; 20 rpm (más par) en el hombro, que carga contra la gravedad, y 37 rpm en la base, que solo gira en horizontal. **Energía:** LiPo 3S (11,1 V) directa a los motores, UBEC de 5/6 V y 3 A para servos y lógica, interruptor XT60 y alarma de tensión de la LiPo.')
T(d,[['Componente','Cant.','Coste (€)'],
 ['ESP32 DevKit V1 (CP2102)','1','9,83'],['Batería LiPo 3S 1500 mAh','2','38,00'],['Driver TB6612FNG (pack de 2)','1','6,99'],
 ['Motor JGB37-520 12 V 20 rpm con encoder (hombro)','1','15,59'],['Motor JGB37-520 12 V 20 rpm con encoder (comprado para el codo, ahora de repuesto)','1','15,59'],
 ['Motor JGB37-520 12 V 37 rpm con encoder (base)','1','16,49'],['Bridas de acoplamiento 6 mm','5','8,60'],['Filamento PETG 2 × 1,1 kg','1','22,99'],
 ['Filamento TPU 95A 0,5 kg (pinza)','1','14,99'],['Tornillería M3 (900 piezas)','1','9,99'],['UBEC 5/6 V 3 A','1','6,99'],
 ['Interruptor XT60 30 A','1','9,63'],['Cable XT60 macho–hembra','1','3,81'],['Alarma de tensión LiPo (pack de 2)','1','7,99'],
 ['**Subtotal**','','**187,48**'],['Descuento aplicado','','−19,00'],['**Total comprado**','','**168,48**'],
 ['Servos MG90S (codo, muñeca, pinza)','3','ya disponibles']],[11,1.6,3.4],size=8.5)
P(d,'*Tabla 3. Presupuesto (hoja de compras del equipo, 5-dic). Los servos MG90S ya los teníamos.*',size=9,color=GREY)

# ---------- 4
H(d,'4. Electrónica y sensores')
H(d,'4.1 Conexiones',2)
P(d,'Canal A del TB6612 → base: PWMA D25, AIN1 D26, AIN2 D27, encoder A/B en D34/D35. Canal B → hombro: PWMB D14, BIN1 D13, BIN2 D4, encoder en D36/D39. STBY en D19. Servos: codo D23, muñeca D18, pinza D17. Los encoders se alimentan a 3,3 V para no superar la tensión de los pines de la ESP32, y todas las masas son comunes.')
F(d,FIG+'arquitectura.png',15.5,'Figura 1. Arquitectura de hardware y software.')
H(d,'4.2 Encoders y CPR',2)
P(d,'Cada motor lleva un encoder Hall de 11 pulsos por vuelta del motor con dos canales desfasados 90° (A y B). Leemos **los cuatro flancos** de A y B por interrupción (decodificación x4 con tabla de transiciones de 16 entradas), lo que da 44 cuentas por vuelta del motor; la tabla detecta además los saltos imposibles (ruido). Multiplicando por la reducción obtenemos las cuentas por vuelta del eje de salida (**CPR**): ≈ 44 × 270 = **11 880** en la base (37 rpm) y ≈ 44 × 506 ≈ 22 264 en el hombro (20 rpm; en el firmware 22 000, recalibrable con la orden `cal h 90`). La resolución angular es 360/CPR: **0,030°** por cuenta en la base y **0,016°** en el hombro. El ángulo es θ = cuentas · 360 / CPR.')
H(d,'4.3 Homing manual por referencia',2)
P(d,'Los encoders son incrementales: al encender solo saben cuánto se han movido, no dónde están. Usamos un **homing manual por referencia**: el brazo se coloca en una posición *home* conocida (brazo recto hacia arriba, con marcas en las piezas que fijan un número concreto de vueltas/cuentas de cada eje) y se indica al firmware que está ahí; al arrancar, o con la orden `z` / el botón "fijar cero", las cuentas se ponen a cero. A partir de esa referencia los rangos guardados en la memoria no volátil (NVS) de la ESP32 impiden que el brazo choque o tire de los cables. Un homing automático con final de carrera es la mejora natural (apartado 9).')

# ---------- 5
H(d,'5. Software: firmware, mando y dashboard')
P(d,'**Firmware** (`mando_brazo.ino`): cada motor DC es una estructura `Eje` con su PID, su modo alternativo sin PID ("contando"), sus rangos y protecciones. El lazo corre cada 5 ms (200 Hz). Los servos reciben pulsos de 500 a 2500 µs a 50 Hz y se mueven con una rampa de 120 °/s. Entiende órdenes por USB (`b 30`, `h 45`, `pid 0`, `lim`, `log 1`…) y el mando de PS4 por Bluetooth (Bluepad32): con PID, el joystick no manda PWM, sino que **mueve el objetivo** a 40 °/s (como mucho 10° por delante de la posición real) y el PID lo sigue; al soltar, el brazo se queda sujeto contra la gravedad. OPTIONS activa o quita el PID.')
P(d,'**Dashboard** (`dashboard.py` + navegador): servidor en Python con pyserial y una página con el brazo en 3D (three.js y las mallas del CAD), deslizadores por articulación, cinemática inversa, rangos, telemetría a 50 Hz y el ensayo de repetibilidad con sus gráficas, que guarda JSON y CSV.')
H(d,'5.1 Cinemática directa e inversa',2)
P(d,'Como la muñeca solo gira sobre su eje, la posición de la punta la deciden base, hombro y codo (3 incógnitas para 3 coordenadas). Con ángulos medidos desde la vertical, L1 = 122 mm y L2 = 52,0 + 90 = 142,0 mm (antebrazo + pinza) y el hombro a z₀ = 118,7 mm:')
P(d,'**Directa:** r = L1·sen θh + L2·sen(θh+θc);  z = z₀ + L1·cos θh + L2·cos(θh+θc);  x = r·cos θb, y = r·sen θb.')
P(d,'**Inversa:** θb = atan2(y, x); r = √(x²+y²); cos θc = (r² + (z−z₀)² − L1² − L2²)/(2·L1·L2) (ley del coseno; si |cos θc| > 1 el punto está fuera de alcance); θh = atan2(r, z−z₀) − atan2(L2·sen θc, L1 + L2·cos θc). Hay dos soluciones (codo arriba/abajo) y otras dos girando la base 180° y alcanzando "por detrás"; se descartan las que se salen de los rangos y se elige la más cercana a la postura actual. Comprobación: el punto (217,9; 0; 203,7) da θh = 38,68° y θc = 55,45°, y la directa devuelve el mismo punto. Con el codo entre −90° y 65°, la punta alcanza puntos entre ≈187 y 264 mm del hombro.')
F(d,FIG+'ik_plano.png',8.5,'Figura 2. Problema plano de dos eslabones tras girar la base.')
H(d,'5.2 Planificación de trayectorias',2)
P(d,'Hay tres niveles. (1) **Espacio articular:** cada DC sigue una referencia en rampa a 40 °/s generada en la ESP32, que evita escalones de referencia, saturaciones y sacudidas; los servos van con su rampa de 120 °/s. (2) **Línea recta cartesiana:** el dashboard trocea el segmento desde la punta real hasta el destino en puntos cada 50 ms (a 40 mm/s por defecto), resuelve la IK en cada uno y los envía en secuencia; si algún punto no es alcanzable o la base tendría que saltar más de 25° (paso cerca del eje vertical), la trayectoria se rechaza antes de mover nada. (3) **Secuencias de puntos** (p. ej. "Recoger y dejar": arriba–coger–arriba–dejar) con pausa en cada punto, que es la base de la tarea de apilar cubos.')

# ---------- 6
H(d,'6. Control PID de los motores DC')
H(d,'6.1 Modelo del motor e identificación',2)
P(d,'Para ajustar el PID con criterio identificamos el motor de la base con datos reales (escalones, PRBS, barrido senoidal *chirp* y movimiento libre a 200 Hz). El modelo es de segundo orden con zona muerta y rozamientos:')
P(d,'θ̈ = K·u_ef − b·ω − c·tanh(ω/5) − b_f·ω (solo frenando),  u_ef = signo(u)·máx(|u| − u₀, 0)')
P(d,'Ajuste por mínimos cuadrados con Nelder-Mead (solo numpy): K = 12,2 °/s² por unidad de PWM, b = 17,7 s⁻¹, c = 31,6 °/s², u₀ = 3,2, b_f = 4,3 s⁻¹. El error de validación (chirp, no usado para ajustar) es **0,34°**.')
H(d,'6.2 Ajuste de ganancias por optimización',2)
P(d,'En lugar de ajustar a mano, buscamos Kp, Ki, Kd y el PWM mínimo F con **Nelder-Mead** sobre el modelo, simulando la copia exacta del PID del firmware. La función de coste suma, para escalones de 2, 10, 45, 90 y 180°, el ITAE normalizado + 2 × sobreoscilación (%) + 5 × error final + 0,5 × cambios de signo del PWM (temblor). Para que sea **robusto** se evalúa en 9 motores (nominal y variantes con K ±20 %, b ±15 % y rozamiento ×0,5/×2) y se minimiza 0,5·nominal + 0,25·media + 0,25·peor caso, desde tres puntos de partida. Resultado: **Kp = 13,31, Ki = 0,53, Kd = 0,341, F = 24** (coste 2,95 frente a 5,44 del autoajuste anterior sobre el robot, Kp 6,4, Ki 0, Kd 0,1). Con estas ganancias, una orden de 90° en el motor real llegó a 89,85°. Las mismas ganancias se usan como punto de partida en el hombro.')
F(d,PF+'codigo/gemelo/pid_m1_sim.png',16,'Figura 3. Escalones simulados con el PID anterior (gris) y el optimizado (azul); líneas finas = motores ±20 %.')
H(d,'6.3 Implementación',2)
F(d,FIG+'bloques_pid.png',15,'Figura 4. Lazo de control de cada articulación DC.')
B(d,'**Ley de control:** u = Kp·e + Ki·∫e·dt − Kd·ω_f, con e = θref − θ. La derivada se calcula **sobre la medida** (velocidad filtrada ω_f = 0,8·ω_f + 0,2·ω), no sobre el error, para que mover la referencia no produzca "patadas".')
B(d,'**Anti-windup:** el integrador solo acumula si la salida no está saturada o si el error tira en sentido contrario a la saturación (integración condicional), y además se limita a ±PWMmáx/Ki. Se pone a cero al entrar en la zona muerta.')
B(d,'**PWM mínimo F = 24:** si |u| < F se aplica ±F, para vencer el rozamiento seco del motor y la reductora.')
B(d,'**Zona muerta con histéresis:** base 1°, hombro 2° (por la holgura de la brida). Al entrar, el PID sigue afinando hasta |e| ≤ zm/4 o 400 ms y luego frena en corto y deja de actuar; solo vuelve a actuar si |e| > 2·zm o si cambia el objetivo. Así el motor no zumba ni oscila alrededor del punto.')
B(d,'**Saturación:** 130 PWM moviéndose en la base, 160 en el hombro, 90 sujetando.')
B(d,'**Protecciones:** si el encoder no cuenta durante 1 s, si el motor se mueve en contra de lo que se le pide durante 0,6 s o si no llega en 3 s, se suelta el motor y se avisa.')
P(d,'**Modo "contando" (sin PID), para comparar:** va a PWM fijo rápido, frena a PWM lento en los últimos 15° y se para (freno en corto) en cuanto entra en la tolerancia (base 1,5°, hombro 2°). Es un control todo/nada con dos velocidades.')

# ---------- 7
H(d,'7. Ensayo de repetibilidad: PID frente a sin PID')
P(d,'**Método.** El dashboard ejecuta solo la secuencia "Recoger y dejar" (P1 arriba-centro (218, 0, 204) mm → P2 coger (210, −101, 88) → P3 arriba-centro → P4 dejar (210, 101, 88)), 10 repeticiones con PID y otras 10 sin PID, con el mismo brazo, carga y punto de salida. En cada punto espera a que base y hombro estén quietos (0,4 s sin moverse más de 0,15°), espera 0,5 s y promedia las 5 últimas lecturas de los encoders. La posición de la punta se calcula con la cinemática directa (codo = ángulo mandado). Se registran además todas las muestras a 50 Hz. Ensayo real del 14-12-2026 a las 14:52: 80 llegadas, ninguna fuera de tiempo.')
P(d,'**Métricas (ISO 9283).** Para cada punto se calcula el baricentro de las llegadas. **Exactitud AP** = distancia del baricentro al punto mandado. **Repetibilidad RP** = l̄ + 3·S_l, donde l es la distancia de cada llegada al baricentro y S_l su desviación típica. "% al punto mandado" = llegadas a menos de 5 mm del objetivo; "% al mismo punto" = llegadas a menos de 5 mm del baricentro.')
T(d,[['Métrica (80 llegadas)','Con PID','Sin PID'],
 ['Error medio de la punta al punto mandado','**1,59 mm**','7,37 mm'],
 ['Exactitud AP (ISO 9283)','1,58 mm','7,37 mm'],
 ['Repetibilidad RP (ISO 9283)','0,65 mm','0,38 mm'],
 ['% de llegadas a < 5 mm del punto mandado','**100 %**','0 %'],
 ['% de llegadas a < 5 mm del mismo punto','100 %','100 %'],
 ['Error medio |e| base / hombro','0,09° / 0,38°','0,72° / 1,65°'],
 ['Error máximo base / hombro','0,15° / 0,76°','0,88° / 1,93°'],
 ['Tiempo medio de llegada','**1,84 s**','2,56 s'],
 ['PWM máximo base / hombro','78 / 124','90 / 70']],[8,4,4])
P(d,'*Tabla 4. Resultados del ensayo real (ensayos/20261214_145200). Los ángulos son los medidos; la posición de la punta se calcula con la geometría final (antebrazo de 52 mm).*',size=9,color=GREY)
F(d,FIG+'resumen_barras.png',14,'Figura 5. Comparación global.')
F(d,FIG+'dispersion_llegadas.png',16.5,'Figura 6. Posición final de la punta respecto al punto mandado en cada llegada.')
T(d,[['Punto','AP con PID (mm)','RP con PID (mm)','AP sin PID (mm)','RP sin PID (mm)','t PID / sin PID (s)'],
 ['P1 arriba centro','2,43','0,91','8,18','0,49','2,03 / 3,09'],['P2 coger','0,79','0,30','6,45','0,21','1,65 / 2,04'],
 ['P3 arriba centro','2,39','0,65','8,13','0,29','2,04 / 3,09'],['P4 dejar','0,72','0,40','6,72','0,33','1,65 / 2,04']],[3.4,2.6,2.6,2.6,2.6,2.8])
P(d,'*Tabla 5. Resultados por punto.*',size=9,color=GREY)
F(d,FIG+'curvas_movimiento.png',16.5,'Figura 7. Curvas de respuesta reales del movimiento P1 → P2.')
F(d,FIG+'error_por_llegada.png',16,'Figura 8. Cuánto le falta a cada articulación al pararse (+ se queda corto, − se pasa).')
P(d,'**Análisis.**')
B(d,'**El PID mejora la exactitud 4,6 veces** (7,4 → 1,6 mm) y lleva el 100 % de las llegadas dentro de 5 mm. Sin PID el brazo se para siempre **antes** del objetivo (Figura 8): frena en cuanto entra en la tolerancia y la inercia no basta para completar el recorrido. El PID, en cambio, sigue corrigiendo dentro de la zona muerta.')
B(d,'**Sin PID es muy repetible pero inexacto:** RP 0,38 mm, porque comete siempre el mismo error. Un error sistemático se podría compensar con un desplazamiento fijo, pero cambiaría con la carga, la batería o el desgaste; el PID lo corrige midiendo.')
B(d,'**El RP con PID (0,65 mm) es algo mayor** porque el PID termina por tiempo (400 ms) o por llegar a zm/4, y el punto exacto de parada varía unas décimas de grado. Sigue siendo submilimétrico.')
B(d,'**El PID es un 28 % más rápido** (1,84 frente a 2,56 s) porque acelera y frena de forma continua siguiendo la rampa, en lugar de recorrer los últimos 15° a velocidad lenta.')
B(d,'**El hombro es el eje que más error deja:** al subir hacia P1 y P3 (contra la gravedad) se queda 0,5–0,7° por debajo, dentro de su zona muerta de 2° (elegida por la holgura de la brida). Por eso P1/P3 tienen AP ≈ 2,9 mm y P2/P4 < 1 mm. Bajar la zona muerta del hombro tras cambiar la brida reduciría este error.')
nota(d,'**Limitación del ensayo:** los errores se miden con el encoder del motor, que está **antes de la reductora**: no ve la holgura de la reductora ni de la brida, y el codo es un servo sin realimentación (se usa su ángulo mandado). Las cifras son, por tanto, la exactitud del control de las articulaciones; el error real de la punta será mayor. Una medida externa (cámara o comparador) es trabajo pendiente.')
P(d,'**Incidencia en un segundo ensayo (14:59).** Con los rangos de ese momento, la IK resolvió P4 con la solución "por detrás" (base −154°, hombro −68°, codo −54°): llega al mismo punto girando la base casi media vuelta, y cada llegada a P4 tardaba ≈4,5 s. El ensayo se paró a mano en la tercera repetición, con la base volviendo desde −154°, y no se usa en los resultados. Lección: en la tarea hay que fijar la preferencia de solución de la IK (por delante, codo arriba) para que los movimientos sean cortos y previsibles.')

# ---------- 8
H(d,'8. Gemelo digital y red neuronal residual')
P(d,'El gemelo es el modelo físico del apartado 6.1 (y el URDF del brazo para MuJoCo y el visor 3D). Ningún modelo físico simple captura todo (holguras, rozamientos que cambian con la velocidad, histéresis), así que añadimos una **red neuronal residual**: un perceptrón multicapa pequeño (4 → 12 → 12 → 1, tanh) que recibe velocidad, PWM, freno y "suelto" y predice la **aceleración que le falta al modelo**. Se entrena con los datos reales y se integra junto al modelo físico. En el motor de la base, en validación con el *chirp* (no usado al entrenar), el error del gemelo baja de **0,36° a 0,27°** (−25 %). Probamos a añadir el ángulo como entrada y la red sobreajustaba, por lo que se quitó. La red se exporta a C (`red_m1.h`).')
F(d,PF+'codigo/gemelo/red_m1.png',13.5,'Figura 9. Validación del gemelo de la base con datos reales: modelo físico frente a físico + red.')
P(d,'Para el hombro está preparado el mismo flujo con gravedad (g₁·sen θ + g₂·cos θ) y una red 5 → 16 → 16 → 1; de momento solo está validado en **simulación** (0,59° → 0,27°), pendiente de repetir con datos reales del hombro montado.')

# ---------- 9
H(d,'9. Problemas encontrados, conclusiones y trabajo futuro')
T(d,[['Problema','Causa','Solución'],
 ['La base "perdía" cuentas y daba vueltas','El cuerpo del motor giraba dentro de su soporte, y a veces todo el robot sobre la mesa','Fijar el motor por la cara M3 de la reductora y la base a la mesa'],
 ['Holgura en el hombro','Brida apretada con tornillo de plástico','Zona muerta de 2°; prisioneros metálicos + Loctite y brida metálica'],
 ['El codo no levantaba','MG90S sin margen de par con el codo original','Antebrazo acortado (104 → 52 mm, 172 → 71 g); el MG90S ya lo mueve bien'],
 ['Cables enredados en la base','Paso de cables fuera del eje','Rangos guardados en NVS que el firmware no deja pasar'],
 ['Ruido en encoders','D34–D39 sin pull-up interno','Decodificación con tabla que descarta saltos imposibles; pull-ups de 4,7 kΩ recomendados']],[4,5.4,7],size=8.5)
P(d,'**Conclusiones.** El brazo cumple los requisitos con margen: 5 GDL, dos DC en lazo cerrado con un PID implementado desde cero y ajustado por optimización sobre un modelo identificado, homing por referencia y un coste de 168,48 €. El ensayo automático demuestra con datos reales que el PID es necesario para la exactitud (1,6 mm frente a 7,4 mm) y además más rápido. Las herramientas desarrolladas (dashboard, IK, ensayo ISO 9283, gemelo) permiten medir cada cambio en lugar de suponerlo.')
P(d,'**Trabajo futuro:** homing automático con final de carrera; medir la punta con un sistema externo; identificar el hombro montado y reajustar su PID; feedforward de gravedad en el hombro a partir del gemelo; cambiar la brida para bajar la zona muerta a 1°.')
P(d,'**Código:** firmware, dashboard, scripts de identificación y optimización y datos de los ensayos en la carpeta `codigo/` y `ensayos/` del proyecto *(equipo: añadir el enlace al repositorio de GitHub)*.',size=10)
d.save('../Memoria_Brazo_Robotico.docx'); print('ok')
