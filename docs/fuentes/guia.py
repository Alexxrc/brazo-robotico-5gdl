import sys; sys.path.insert(0,'.')
from docx_util import *
FIG='../figuras/'
d=nuevo(10.5)
p=d.add_paragraph(); p.paragraph_format.space_before=Pt(30); r=p.add_run('Guía de estudio del brazo robótico'); r.bold=True; r.font.size=Pt(24); r.font.color.rgb=TEAL
P(d,'Todo lo que hay que saber para explicar la presentación y la memoria y responder al profesor',size=13)
P(d,'Robot\'s Control Architectures · UC3M · diciembre de 2026',size=10,color=GREY)
nota(d,'**Cómo usarla.** Lee primero el apartado 0 (el proyecto en un minuto y las cifras clave). Después cada apartado explica un tema de menos a más: la idea, cómo lo hicimos y por qué. El apartado 11 tiene las preguntas que probablemente hará el profesor con una respuesta corta lista para decir. El apartado 12 dice qué NO hemos medido, para no afirmar nada que no podamos demostrar.')

H(d,'0. El proyecto en un minuto')
P(d,'*"Hemos hecho un brazo de 5 grados de libertad. La base y el hombro llevan motores DC JGB37-520 con encoder, cada uno con un PID que hemos programado nosotros en una ESP32 a 200 Hz. Las ganancias no son a ojo: identificamos el motor con datos reales y las optimizamos con Nelder-Mead sobre ese modelo. Codo, muñeca y pinza son servos. Lo manejamos con un mando de PS4 o desde un dashboard web que calcula la cinemática inversa y hace trayectorias en línea recta. Para demostrar que el PID sirve hicimos un ensayo automático de 80 llegadas: con PID la punta queda a 1,6 mm del punto mandado, sin PID a 7,4 mm, y con PID llega un 28 % antes. Cuesta 168,48 €."*')
H(d,'Cifras que hay que saberse',2)
T(d,[['Dato','Valor','De dónde sale'],
 ['GDL','5 (2 DC + 3 servos)','base y hombro DC; codo, muñeca, pinza servos'],
 ['Frecuencia del PID','200 Hz (DT = 5 ms)','`DT = 0.005` en el firmware'],
 ['Ganancias','Kp 13,31 · Ki 0,53 · Kd 0,341 · F 24','optimización Nelder-Mead robusta'],
 ['Zona muerta','base 1°, hombro 2°','holgura de la brida del hombro'],
 ['Rampa del objetivo','40 °/s (servos 120 °/s)','planificación articular'],
 ['CPR','base 11 880; hombro ≈ 22 000','44 cuentas/vuelta motor × reducción'],
 ['Resolución','0,030°/cuenta base; 0,016° hombro','360 / CPR'],
 ['Geometría','hombro a 118,7 mm; L1 122 mm; L2 52,0 + 90 mm','CAD de Onshape (modelo final)'],
 ['Error de la punta (ensayo)','1,59 mm con PID / 7,37 mm sin PID','80 llegadas reales'],
 ['Repetibilidad RP','0,65 mm con PID / 0,38 mm sin PID','ISO 9283'],
 ['% llegadas a < 5 mm','100 % con PID / 0 % sin PID','ensayo'],
 ['Tiempo medio de llegada','1,84 s con PID / 2,56 s sin PID','ensayo (−28 %)'],
 ['Gemelo + red (base)','0,36° → 0,27° de error','validación con datos reales'],
 ['Presupuesto','168,48 €','187,48 € − 19 € de descuento']],[4.2,5.2,6.6])

# ---------------- 1
H(d,'1. Hardware: qué hay y por qué')
H(d,'1.1 Componentes',2)
B(d,'**ESP32 DevKit (HW-463C, chip USB CP2102).** Microcontrolador de 2 núcleos a 240 MHz. Lo elegimos frente al Arduino UNO del ejemplo del profesor porque: tiene Bluetooth (mando PS4 con la librería Bluepad32), interrupciones en cualquier pin (dos encoders en cuadratura), PWM por hardware en muchos canales (2 motores a 20 kHz y 3 servos a 50 Hz) y memoria no volátil (NVS) para guardar rangos y calibración. Funciona a 3,3 V.')
B(d,'**Driver TB6612FNG.** Dos puentes H con MOSFET, 1,2 A continuos (3,2 A de pico) por canal, hasta 15 V. Cada canal tiene PWM (velocidad) e IN1/IN2 (sentido). IN1=1, IN2=0 → un sentido; IN1=0, IN2=1 → el otro; IN1=IN2=1 → **freno en corto** (los dos bornes del motor unidos: la fuerza contraelectromotriz lo frena); con PWM a 0 y ambos a 0, el motor queda suelto. STBY a 1 habilita el chip. Lo preferimos al Pololu del ejemplo por precio y porque uno solo controla los dos DC.')
B(d,'**Motores JGB37-520 de 12 V con encoder Hall.** Motorreductor con engranajes metálicos y encoder magnético en el eje del motor. Hombro de 20 rpm (más reducción → más par, porque sujeta el brazo contra la gravedad) y base de 37 rpm (gira en horizontal, necesita menos par y conviene que sea más rápida).')
B(d,'**Servos.** Los tres son MG90S (codo, muñeca y pinza). Con el primer diseño el MG90S del codo no levantaba el antebrazo; en vez de poner un servo más grande, hicimos el codo más pequeño y ligero, y así va perfecto. Un servo lleva dentro su propio control de posición (potenciómetro + control), por eso no cuentan como "lazo cerrado" nuestro: el enunciado pide DC para las articulaciones en lazo cerrado.')
B(d,'**Alimentación.** LiPo 3S (3 celdas × 3,7 V = 11,1 V nominal, 12,6 V cargada) → interruptor XT60 de 30 A → 12 V para los motores. Un **UBEC** (regulador conmutado) da 5/6 V y 3 A para servos y lógica. Todas las masas (GND) unidas: sin masa común las señales no tienen referencia. Alarma de tensión para no descargar la LiPo por debajo de ≈3,3 V/celda.')
H(d,'1.2 Pines',2)
T(d,[['Función','Base (canal A)','Hombro (canal B)'],['PWM','D25','D14'],['Sentido IN1 / IN2','D26 / D27','D13 / D4'],['Encoder A / B','D34 / D35','D36 (VP) / D39 (VN)'],['Común','STBY D19','servos: codo D23, muñeca D18, pinza D17']],[5,5,6])
P(d,'Los pines D34–D39 de la ESP32 son **solo entrada y no tienen resistencia de pull-up interna**, por eso son buenos para encoders pero sensibles al ruido. El cable del motor (6 hilos): rojo M1, blanco M2 (potencia del motor), negro GND, azul VCC del encoder (3,3 V), amarillo A, verde B.')
H(d,'1.3 Servos',2)
P(d,'Un servo se manda con un pulso cada 20 ms (50 Hz). La anchura del pulso dice el ángulo: 1500 µs es el centro. Nosotros usamos 500–2500 µs para ±90°, es decir **11,11 µs por grado**: pulso = 1500 + ángulo·11,11 (en la pinza, 500 + ángulo·11,11, con 0 = cerrada). En la ESP32 el PWM de los servos es de 14 bits a 50 Hz; el de los motores DC, de 8 bits (0–255) a 20 kHz, por encima del oído humano para que no piten.')

# ---------------- 2
H(d,'2. Encoders, cuadratura y CPR')
P(d,'**Qué es.** Un encoder incremental de efecto Hall: un imán en el eje del motor y dos sensores que dan dos ondas cuadradas, A y B, desfasadas 90° (un cuarto de periodo). Por eso se llama **en cuadratura**. Con una sola señal sabríamos cuánto gira, pero no hacia dónde; con dos, el orden de los flancos da el sentido (A sube antes que B → un sentido; B antes que A → el contrario).')
P(d,'**x1, x2, x4.** Se puede contar solo un flanco de A (x1), los dos flancos de A (x2) o los cuatro flancos de A y B (x4). Nosotros usamos **x4**: interrupción en cada cambio de A y de B, y una tabla de 16 entradas indexada por (estado anterior AB, estado nuevo AB) que devuelve +1, −1 o 0. Si cambian A y B a la vez (transición imposible), la tabla da 0 y se cuenta como "inválido": así detectamos ruido o pérdidas.')
P(d,'**CPR (counts per revolution)** = cuentas por vuelta del **eje de salida**. Encoder de 11 pulsos por vuelta del motor × 4 flancos = 44 cuentas por vuelta del motor; multiplicado por la reducción de la reductora: base ≈ 44 × 270 = **11 880**; hombro ≈ 44 × 506 ≈ 22 264 (el firmware usa 22 000 y se puede recalibrar con `cal h 90`: giras 90° reales y el firmware calcula el CPR). Ángulo = cuentas × 360 / CPR. Resolución = 360 / CPR = 0,030° en la base y 0,016° en el hombro: el encoder no es lo que limita la precisión.')
nota(d,'**Importante:** el encoder está en el eje del **motor**, antes de la reductora. Por eso tiene mucha resolución, pero **no ve la holgura** de la reductora ni de la brida. Si el eje de salida tiene juego, el encoder dice "estoy en 45°" aunque el brazo baile ±1°. Por eso pusimos una zona muerta de 2° en el hombro y por eso nuestras cifras de exactitud son de la articulación, no de la punta medida desde fuera.')
P(d,'**Calibración del CPR (`cal`).** Si el CPR teórico no coincide (reductoras con relaciones no exactas), se pone el eje en el cero (`z`), se gira un ángulo conocido (90°) y se manda `cal h 90`: CPR = cuentas × 360 / 90. Se guarda en NVS.')

# ---------------- 3
H(d,'3. Homing')
P(d,'**Por qué hace falta.** Un encoder incremental solo cuenta lo que se mueve desde que se encendió: al arrancar vale 0 esté donde esté el brazo. Si encendemos con el brazo inclinado, todo el sistema creerá que ese es el cero y los ángulos, la IK y los límites estarán desplazados.')
P(d,'**Qué hicimos: homing manual por referencia.** Definimos una posición *home* conocida: brazo recto hacia arriba, con marcas en las piezas que corresponden a un número concreto de vueltas/cuentas de cada eje. Colocamos el brazo ahí y se lo indicamos al firmware: al encender, la posición actual es el cero, y también se puede fijar con la orden `z` (o `z b`, `z h` para un eje) o con el botón "fijar cero" del dashboard. Desde ese cero se aplican los rangos guardados en la ESP32.')
P(d,'**Ventajas y límites.** Es sencillo, no necesita hardware y es repetible si las marcas son buenas. Su límite es el error humano al colocar el brazo (estimamos que del orden de 1°, no lo hemos medido) y que si el motor patina (como pasó con la base girando dentro de su soporte) el cero se pierde. **Mejora:** homing automático con un final de carrera o un sensor Hall en cada eje: el motor gira despacio hasta activar el sensor y ahí pone el cero; o un encoder absoluto (magnético AS5600) en el eje de salida.')

# ---------------- 4
H(d,'4. Cinemática directa e inversa')
P(d,'**Convenio.** Ángulos en grados, 0 = brazo recto hacia arriba, medidos desde la vertical. Origen en el suelo bajo la base. z₀ = 77 + 41,74 = 118,7 mm (altura del hombro), L1 = 122,0 mm (hombro → codo), L2 = 52,0 + 90 = 142,0 mm (codo → punta de la pinza; la muñeca solo gira sobre el eje del antebrazo, así que no cambia la posición de la punta).')
F(d,FIG+'ik_plano.png',9,'Problema plano de dos eslabones.')
H(d,'4.1 Directa (ángulos → posición)',2)
P(d,'r = L1·sen θh + L2·sen(θh + θc);  z = z₀ + L1·cos θh + L2·cos(θh + θc);  x = r·cos θb;  y = r·sen θb.')
P(d,'Se lee así: el brazo forma ángulo θh con la vertical y el antebrazo forma θh + θc (el codo se suma al hombro). r es la distancia horizontal desde el eje de la base. La base solo gira ese plano.')
H(d,'4.2 Inversa (posición → ángulos), paso a paso',2)
B(d,'**Base:** θb = atan2(y, x). Con eso el problema 3D se reduce a un problema plano con r = √(x² + y²) y z\' = z − z₀.',num=True)
B(d,'**Codo:** el triángulo hombro–codo–punta tiene lados L1, L2 y D = √(r² + z\'²). Por la ley del coseno: cos θc = (r² + z\'² − L1² − L2²) / (2·L1·L2). Si |cos θc| > 1 el punto está **fuera de alcance** (demasiado lejos o demasiado cerca). θc = ±acos(…): dos soluciones, codo arriba y codo abajo.',num=True)
B(d,'**Hombro:** θh = atan2(r, z\') − atan2(L2·sen θc, L1 + L2·cos θc). El primer término es el ángulo de la recta hombro→punta; el segundo, cuánto se desvía el brazo de esa recta por estar el codo doblado.',num=True)
B(d,'**Elegir solución:** además se prueban las soluciones con la base girada 180° y r negativo ("alcanzar por detrás"), y la base ±360° si sus límites pasan de ±180°. Se descartan las que violan algún rango, se prefiere la configuración de codo elegida (arriba/abajo) y, entre las válidas, la más cercana a la postura actual (suma de |Δθ|), para no hacer movimientos largos.',num=True)
P(d,'**Ejemplo numérico (P1 del ensayo):** (x, y, z) = (217,9; 0; 203,7). θb = 0; r = 217,9; z\' = 85,0. cos θc = (217,9² + 85,0² − 122² − 142²) / (2·122·142) = 0,567 → θc = 55,45°. θh = atan2(217,9; 85,0) − atan2(142·sen 55,45°; 122 + 142·cos 55,45°) = 68,69° − 30,01° = 38,68°. La directa con (0°; 38,68°; 55,45°) devuelve (217,9; 0; 203,7) mm.')
H(d,'4.3 Espacio de trabajo y singularidades',2)
B(d,'Distancia punta–hombro: máxima L1 + L2 = 264 mm (codo recto); con el codo a ±90°, √(L1² + L2²) = 187 mm. Con el codo limitado a −90°…65°, la punta solo llega a puntos entre ≈187 y 264 mm del hombro: es un "anillo", no una esfera llena.')
B(d,'**Singularidades:** (a) punta sobre el eje de la base (r = 0): θb queda indefinido (cualquier giro de base vale); la IK conserva la base actual y la línea recta se rechaza si la base tendría que saltar > 25°. (b) codo recto (θc = 0) o en el borde del alcance: las dos soluciones se juntan y pequeños cambios de posición piden grandes cambios de ángulo.')
B(d,'Por qué no usamos Denavit-Hartenberg: para 3 articulaciones con esta geometría (base + brazo plano de 2 eslabones) la solución geométrica cerrada es exacta, inmediata y fácil de comprobar. DH se usaría para cadenas más generales; nuestra directa es equivalente a la de DH con esos parámetros.')

# ---------------- 5
H(d,'5. Planificación de trayectorias')
P(d,'Planificar es decidir **por dónde y a qué ritmo** va el brazo de A a B. Lo hacemos en tres niveles:')
B(d,'**Rampa en espacio articular (ESP32).** Cuando llega `h 45`, el PID no recibe un escalón de 0 a 45°: el objetivo interno avanza a 40 °/s (cada 5 ms suma 0,2°) hasta llegar a 45°. Ventajas: el error nunca es grande → el PWM no se satura, el integrador no se carga (menos *windup*), no hay sacudidas y la velocidad es predecible. Es un perfil de velocidad constante; la aceleración real la limitan la inercia y el propio PID, de modo que la forma real se parece a un trapecio. Los servos tienen su propia rampa de 120 °/s.')
B(d,'**Línea recta cartesiana (dashboard).** Para que la punta vaya en recta de p₀ a p₁: L = |p₁ − p₀|, n = ⌈L / (v·dt)⌉ con v = 40 mm/s y dt = 50 ms; puntos pᵢ = p₀ + (p₁ − p₀)·i/n; IK en cada pᵢ (partiendo de la solución anterior, para que sea continua); se envían uno cada 50 ms. Antes de mover se comprueba que todos los puntos sean alcanzables y que la base no salte más de 25° entre puntos (cerca del eje vertical). Si falla, no se mueve nada.')
B(d,'**Secuencia de puntos.** "Recoger y dejar": arriba-centro (218, 0, 204) → coger (210, −101, 88) → arriba-centro → dejar (210, 101, 88), con pausa en cada punto. Es la estructura de la tarea de apilar cubos: aproximarse por arriba, bajar, cerrar la pinza, subir, trasladar, bajar, abrir.')
P(d,'**Ojo, para no equivocarse:** en el ensayo los puntos se mandan articulación por articulación (cada una con su rampa), no en línea recta. Cada articulación llega en su tiempo, así que la trayectoria de la punta es una curva, no una recta: lo que importa ahí es dónde se para. Mejoras posibles: perfiles trapezoidales o polinomios cúbicos/quínticos sincronizados (todas las articulaciones empiezan y acaban a la vez, con velocidad y aceleración nulas en los extremos).')

# ---------------- 6
H(d,'6. El PID: teoría, implementación y ajuste')
H(d,'6.1 Teoría en corto',2)
P(d,'Error e = θref − θ. La salida (PWM) es u = Kp·e + Ki·∫e dt + Kd·de/dt.')
T(d,[['Término','Qué hace','Si lo subes…'],['P (Kp)','empuja proporcional al error: corrige deprisa','respuesta más rápida, pero más sobreoscilación; solo con P queda error en régimen si hay rozamiento o gravedad'],
 ['I (Ki)','acumula el error pasado: elimina el error en régimen','quita el error final, pero más lento y oscilante; riesgo de windup'],
 ['D (Kd)','frena según la velocidad: amortigua','menos sobreoscilación, pero amplifica el ruido del encoder']],[2.2,6,7.8])
P(d,'**Por qué hace falta realimentación** (lo pregunta el enunciado): si solo mandamos "PWM X durante T segundos", la carga, la gravedad, el rozamiento y la batería cambian cuánto se mueve, y el error se acumula. Con el encoder medimos dónde está realmente y corregimos. Nuestro ensayo lo demuestra: el modo sin PID (que sí usa el encoder, pero sin corregir al final) se queda a 7,4 mm.')
F(d,FIG+'bloques_pid.png',15,'Lazo de control de cada articulación DC.')
H(d,'6.2 Implementación (función `paso()` del firmware, cada 5 ms)',2)
B(d,'**Lectura:** ángulo = cuentas·360/CPR; velocidad = (ángulo − ángulo anterior)/DT, filtrada: ω_f = 0,8·ω_f + 0,2·ω (filtro paso bajo de primer orden, constante de tiempo ≈ 20 ms) para que la D no amplifique el ruido de cuantización.')
B(d,'**Ley de control:** u = Kp·e + Ki·I − Kd·ω_f. La D va **sobre la medida** (−Kd·ω), no sobre el error: si el objetivo cambia de golpe, de/dt sería enorme ("derivative kick"); la velocidad real no salta. Mientras el objetivo está quieto, −dθ/dt = de/dt, así que es la misma D.')
B(d,'**Anti-windup:** windup = el integrador sigue acumulando mientras la salida está saturada (el motor ya da todo lo que puede) y luego provoca una gran sobreoscilación. Nosotros (1) solo integramos si |u| < PWMmáx **o** si el error tiene signo contrario a u (integración condicional / *clamping*), (2) acotamos I a ±PWMmáx/Ki y (3) ponemos I a 0 al entrar en la zona muerta y al enganchar un eje. Además la rampa hace que el error sea pequeño y casi nunca saturemos.')
B(d,'**PWM mínimo F = 24:** si 0 < |u| < 24 se aplica ±24. Por debajo de ese PWM el motor no vence el rozamiento seco (la "zona muerta" del motor), y el PID se quedaría empujando sin moverse. Con Kp = 13,31, el término P solo pasa de 24 con errores mayores de ≈1,8°: para errores pequeños es F quien mueve y la I quien termina de corregir.')
B(d,'**Zona muerta con histéresis (1° base, 2° hombro):** cuando |e| ≤ zm y el motor está casi quieto (|ω_f| < 5 °/s), el PID sigue afinando hasta |e| ≤ zm/4 o 400 ms; entonces frena en corto, pone I = 0 y deja de actuar. Solo vuelve a actuar si |e| > 2·zm (histéresis: umbral de salida distinto del de entrada, para no entrar y salir continuamente) o si cambia el objetivo. Sin zona muerta, con holgura mecánica el PID oscilaría (*hunting*) y el motor zumbaría y se calentaría.')
B(d,'**Saturación:** PWM máximo moviéndose 130 (base) / 160 (hombro) y 90 sujetando: limita corriente, par y velocidad por seguridad.')
B(d,'**Protecciones:** el encoder no cambia en 1 s con el motor empujando → "ATASCADO o el encoder NO CUENTA"; el motor se mueve (> 15 °/s) en contra del error durante 0,6 s → "va AL REVÉS" (cable o encoder invertido); no llega en 3 s → "no consigue llegar". En todos los casos se suelta el motor. Así un fallo de cableado no hace que el motor gire sin fin.')
B(d,'**Con el mando:** el joystick no da PWM: mueve el objetivo a 40 °/s × posición del joystick, sin dejar que se adelante más de 10° a la posición real; al soltar, el objetivo se queda y el PID sujeta (el hombro no se cae).')
H(d,'6.3 El modo "contando" (sin PID) con el que comparamos',2)
P(d,'Va a PWM fijo rápido (base 90, hombro 70), en los últimos 15° baja a PWM lento (45 / 35) y en cuanto el error entra en la tolerancia (1,5° / 2°) frena en corto y para. Si se pasa, corrige a velocidad lenta (como mucho 4 cambios de sentido). Es un control todo/nada con dos velocidades: sí usa el encoder, pero no corrige proporcionalmente ni integra el error.')
H(d,'6.4 Cómo obtuvimos las ganancias',2)
B(d,'**Primer intento, autoajuste en el robot** (`autotune_pid.py`): el PC lanzaba escalones de 90° y cambiaba Kp, Ki, Kd buscando la mejor nota. Dio Kp 6,4, Ki 0, Kd 0,1. Era lento y desgastaba el robot.',num=True)
B(d,'**Identificación del motor:** firmware `identificacion_m1` aplica PWM conocidos y registra el ángulo a 200 Hz con cuatro señales: escalones, PRBS (secuencia pseudoaleatoria binaria, excita muchas frecuencias), *chirp* (seno de frecuencia creciente) y movimiento libre. Modelo: θ̈ = K·u_ef − b·ω − c·tanh(ω/5) (− b_f·ω frenando), u_ef = signo(u)·máx(|u| − u₀, 0). K = ganancia del PWM, b = rozamiento viscoso, c = rozamiento seco (tanh es una versión suave del signo), u₀ = zona muerta del motor, b_f = frenado extra en corto. Ajuste por mínimos cuadrados con Nelder-Mead; validación con el chirp, que no se usa para ajustar: **0,34°** de error.',num=True)
B(d,'**Optimización (`ajuste_pid_sim.py`):** se simula el motor con la **copia exacta** del PID del firmware (mismo F, saturación, DT). Coste por escalón = ITAE/|salto| + 2·sobreoscilación (%) + 5·|error final| + 0,5·cambios de signo del PWM. ITAE = ∫ t·|e| dt: castiga el error que dura, más cuanto más tarde. Escalones de 2, 10, 45, 90 y 180°.',num=True)
B(d,'**Robustez:** el modelo nunca es perfecto, así que el coste se evalúa en 9 motores: el nominal y 8 variantes (K ×0,8/×1,2; b ×0,85/×1,15; rozamiento seco y u₀ ×0,5/×2). Coste total = 0,5·nominal + 0,25·media + 0,25·peor. Se optimiza Kp, Ki, Kd y F con Nelder-Mead desde 3 puntos de partida (para no quedarse en un mínimo local).',num=True)
B(d,'**Resultado:** Kp 13,31, Ki 0,53, Kd 0,341, F 24 (coste 2,95 frente a 5,44 del autoajuste). En el robot: orden de 90° → 89,85°.',num=True)
P(d,'**Nelder-Mead** en una frase: método de optimización sin derivadas que mueve un "símplex" (n+1 puntos en el espacio de parámetros; aquí 5 puntos para 4 ganancias) reflejando, expandiendo o contrayendo el peor punto hacia los mejores hasta que todos dan casi el mismo coste. Sirve para funciones con ruido o no derivables, como un coste que sale de simulaciones con saturaciones.')
P(d,'**Por qué no Ziegler-Nichols:** exige llevar el sistema al límite de oscilación (peligroso para el brazo) y supone un sistema lineal; el nuestro tiene zona muerta, rozamiento seco, saturación y holgura. El método por modelo + optimización respeta esas no linealidades y es uno de los extras que pide el enunciado.')
P(d,'**Hombro:** usa las mismas ganancias como punto de partida (con zona muerta de 2°). No hemos identificado todavía el hombro montado con datos reales; está preparado (`ensayo_hombro`) con un modelo que añade la gravedad.')
P(d,'**Unidades:** e en grados, u en PWM (−255…255). Kp = 13,31 PWM/°; Ki = 0,53 PWM/(°·s); Kd = 0,341 PWM/(°/s).')

# ---------------- 7
H(d,'7. El ensayo de repetibilidad y los informes')
H(d,'7.1 Cómo se hace',2)
B(d,'En el dashboard, sección "Ensayo": se elige el movimiento ("Recoger y dejar", 4 puntos), N = 10 repeticiones, modos con PID y sin PID, tolerancias 5 mm y 1°.')
B(d,'El programa (`correr_ensayo` en dashboard.py) activa `log 1` (la ESP32 manda cada 20 ms: ms, ángulo, objetivo y PWM de base y hombro), pone `pid 1`, va al último punto y empieza.')
B(d,'Para cada punto: manda las articulaciones, espera a que **base y hombro estén quietos** (ventana de 0,4 s sin variar más de 0,15° y con la rampa terminada), apunta el tiempo, espera 0,5 s, y promedia las 5 últimas muestras del encoder. Si en 10 s no se para, se marca "no llegó".')
B(d,'Calcula la punta con la cinemática directa (el codo, sin encoder, con su ángulo mandado) y repite todo con `pid 0`.')
B(d,'Guarda `ensayos/AAAAMMDD_HHMMSS.json` (todo), `_llegadas.csv` (una fila por llegada) y `_curvas.csv` (todas las muestras a 50 Hz), y abre las gráficas. Nuestro ensayo bueno es **20261214_145200** (80 llegadas, 0 fuera de tiempo).')
H(d,'7.2 Las métricas (ISO 9283) explicadas',2)
P(d,'La norma ISO 9283 define cómo medir robots industriales. Para un punto mandado, con n llegadas P₁…Pₙ:')
B(d,'**Baricentro** G = media de las llegadas (el "centro" de la nube de puntos).')
B(d,'**Exactitud de posición AP** = |G − punto mandado|: cuánto se desvía *de media* del sitio pedido. Mide el error sistemático.')
B(d,'**Repetibilidad RP** = l̄ + 3·S_l, con lᵢ = |Pᵢ − G|, l̄ su media y S_l su desviación típica: radio de la esfera que contiene casi todas las llegadas alrededor de su propio centro. Mide la dispersión, no si acierta.')
B(d,'**Error medio** = media de |Pᵢ − punto mandado| (en nuestro caso casi igual que AP porque la dispersión es muy pequeña).')
B(d,'**% al punto mandado** = % de llegadas a menos de 5 mm del punto mandado. **% al mismo punto** = % a menos de 5 mm de G. **% articulaciones** = % con base y hombro a menos de 1° de su objetivo.')
P(d,'**Analogía de la diana:** exactitud = que los dardos estén centrados en la diana; repetibilidad = que estén juntos entre sí. Sin PID: dardos muy juntos pero fuera del centro (repetible, inexacto). Con PID: juntos y en el centro.')
H(d,'7.3 Resultados y cómo interpretarlos',2)
T(d,[['','Con PID','Sin PID'],['Error medio punta','1,59 mm','7,37 mm'],['AP','1,58 mm','7,37 mm'],['RP','0,65 mm','0,38 mm'],['% a < 5 mm del mandado','100 %','0 %'],['% a < 5 mm del mismo punto','100 %','100 %'],['% articulaciones a < 1°','100 %','0 %'],['|e| base / hombro','0,09° / 0,38°','0,72° / 1,65°'],['Máximo base / hombro','0,15° / 0,76°','0,88° / 1,93°'],['Tiempo medio','1,84 s','2,56 s']],[6,5,5])
F(d,FIG+'dispersion_llegadas.png',16,'Llegadas respecto al punto mandado.')
F(d,FIG+'error_por_llegada.png',16,'Error con signo según el sentido del movimiento: + se queda corto.')
B(d,'**Sin PID se queda siempre corto** (todas las naranjas por encima de 0 en la gráfica): frena en cuanto entra en la tolerancia (1,5° base, 2° hombro) y la inercia no le basta. El error es casi idéntico cada vez, por eso RP es pequeño (0,38 mm). Error de 1,65° en el hombro × brazo de palanca de ≈235 mm ≈ 7 mm en la punta.')
B(d,'**Con PID** la base acaba a ±0,1° y el hombro a 0,15–0,7°. El hombro, al subir hacia P1/P3 contra la gravedad, se queda 0,5–0,7° por debajo: el PID termina por los 400 ms de afinado antes de bajar de zm/4 = 0,5°. Por eso P1/P3 tienen AP ≈ 2,9 mm y P2/P4 < 1 mm. Si se pregunta cómo mejorarlo: bajar la zona muerta del hombro (tras cambiar la brida) o dar más tiempo de afinado, o añadir feedforward de gravedad.')
B(d,'**RP con PID (0,65 mm) algo mayor que sin PID:** el PID acaba en un punto que varía unas décimas (por tiempo o al cruzar zm/4); el todo/nada para siempre en el mismo sitio. Ambos son submilimétricos.')
B(d,'**Tiempo:** el PID es un 28 % más rápido porque frena de forma progresiva; el modo contando hace los últimos 15° a PWM lento. Ojo: el tiempo incluye los 0,4 s de la ventana que confirma que está quieto.')
B(d,'**Porcentajes:** 100 % frente a 0 % de llegadas a < 5 mm del mandado. Mejora de exactitud: 7,37/1,59 ≈ 4,6 veces (−78 %).')
F(d,FIG+'curvas_movimiento.png',16,'Curvas de respuesta del movimiento P1 → P2.')
P(d,'**Cómo leer las curvas:** discontinua = objetivo que sigue el control (rampa con PID, escalón sin PID); línea gruesa = ángulo real; sombra = PWM. Con PID: sigue la rampa con retraso (normal: el error es lo que genera el PWM), sin sobreoscilación, PWM que baja suave al llegar. Sin PID: PWM a dos niveles (rápido/lento) y se para antes.')
H(d,'7.4 El segundo ensayo (14:59), por si preguntan',2)
P(d,'Se lanzó otro ensayo y la IK resolvió el punto "dejar" con la solución **por detrás** (base −154°, hombro −68°, codo −54°): llega al mismo punto girando la base casi media vuelta, y cada llegada a P4 tardaba ≈ 4,5 s. Se paró a mano en la tercera repetición cuando la base volvía desde −154° y no se usa en los resultados (9 llegadas, interrumpido). Lección: para la tarea hay que fijar la preferencia de la IK (por delante, codo arriba).')

# ---------------- 8
H(d,'8. Gemelo digital y red neuronal')
P(d,'**Gemelo digital** = modelo del robot que se comporta como el real: le das el mismo PWM y predice el mismo movimiento. Sirve para ajustar el PID sin desgastar el robot, probar cambios y detectar fallos (si el real se aparta del gemelo, algo pasa). El nuestro tiene dos partes: el **modelo dinámico del motor** (apartado 6.4) y el **modelo geométrico** (URDF con las mallas de Onshape, para MuJoCo y el visor 3D).')
P(d,'**Red residual.** El modelo físico no captura todo (holguras, rozamientos que cambian con la velocidad y la temperatura). En vez de pedirle a una red que lo aprenda todo (necesitaría muchos datos), le pedimos solo **lo que le falta al modelo**: aceleración real = aceleración del modelo + red(entradas). Es un MLP (perceptrón multicapa) 4 → 12 → 12 → 1 con activación tanh. Entradas: velocidad, PWM, freno, suelto. Objetivo de entrenamiento: el error de velocidad del modelo a 50 ms. Datos: los de la identificación de la base.')
B(d,'Validación con el chirp (no visto al entrenar): error del gemelo **0,36° → 0,27°** (−25 %).')
B(d,'Probamos a meter el ángulo como entrada y **sobreajustaba** (aprendía de memoria la posición en vez de la física), así que lo quitamos: la red debe depender de cosas que generalizan.')
B(d,'Se exporta a C (`red_m1.h`) para poder usarla en la ESP32 (por ejemplo como *feedforward*); eso no está hecho.')
B(d,'Hombro: preparado con gravedad (términos g₁·sen θ + g₂·cos θ) y red 5 → 16 → 16 → 1 (añade sen θ y cos θ). **Solo validado en simulación** (0,59° → 0,27°); falta con datos reales.')
P(d,'**La red corrige al gemelo, no al control:** el PID del robot no usa la red. La red hace que la simulación se parezca más al robot real.')

# ---------------- 9
H(d,'9. Dashboard y mando')
B(d,'**Dashboard** (`python dashboard.py`, se abre en http://localhost:8000; `--sim` sin robot): 3D con las mallas del CAD (real sólido, objetivo fantasma), deslizadores por articulación, IK con X/Y/Z (teclas W/S, A/D, Q/E), "en línea recta", rangos (mín/máx aquí, guardados en la ESP32), botón PID on/off, PARAR (espacio), ensayo y gráficas.')
B(d,'**Mando PS4:** joystick izquierdo base (↔) y hombro (↕); derecho codo (↕) y muñeca (↔); L2/R2 abrir/cerrar pinza; OPTIONS PID on/off. Si se desconecta, los DC frenan y se sueltan. Mando y dashboard a la vez: manda el último que mueve.')
B(d,'**Órdenes serie útiles:** `b 30`, `h -20`, `c 45`, `m 0`, `pz 15`, `casa`, `p` (parar), `z` (cero), `pid 0/1`, `kp/ki/kd/f/zm [b|h] X`, `cal h 90`, `lim`, `limaqui c max`, `log 1`, `?`.')

# ---------------- 10
H(d,'10. Problemas encontrados y lo que aprendimos')
T(d,[['Problema','Causa real','Qué hicimos / qué haríamos'],
 ['La base parecía perder cuentas (180° físicos daban muy pocas)','El cuerpo del motor giraba dentro de su soporte; a veces todo el robot giraba sobre la mesa','Fijar el motor por la cara M3 de la reductora y la base a la mesa. Lección: antes de culpar al software, comprobar la mecánica'],
 ['El hombro "baila"','Brida apretada con tornillo de plástico','Zona muerta 2°; prisioneros metálicos + Loctite 243 y brida metálica'],
 ['El codo no levantaba','MG90S (≈1,8 kg·cm) frente a ≈1,6 kg·cm necesarios sin carga con el codo original: sin margen','Acortar el antebrazo (104 → 52 mm, 172 → 71 g): ≈0,7 kg·cm; el MG90S ya lo mueve bien'],
 ['Cables de la base se enredan','Paso de cables fuera del eje de giro','Rangos guardados en NVS'],
 ['Ruido en encoders','D34–D39 sin pull-up','Tabla x4 que descarta saltos; recomendado pull-ups 4,7 kΩ y condensador en el motor'],
 ['IK elige soluciones raras','Varias soluciones válidas','Preferencia de codo y "más cercana a la postura actual"']],[4.4,5,6.6],size=8.5)

# ---------------- 11
H(d,'11. Preguntas probables del profesor (con respuesta)')
QA=[
('¿Por qué necesitáis realimentación si podéis mandar posiciones?','Porque sin medir, la carga, la gravedad, el rozamiento y la batería cambian lo que se mueve el motor y el error se acumula. Con el encoder medimos la posición real y el PID corrige. Lo medimos: sin corrección final la punta queda a 7,4 mm; con PID, a 1,6 mm.'),
('¿Qué articulaciones están en lazo cerrado y por qué esas?','Base y hombro, con motores DC y encoder. El hombro es la que más sufre (gravedad) y la base la de mayor recorrido. Codo, muñeca y pinza son servos, que tienen su propio control interno; el enunciado exige DC para el lazo cerrado.'),
('¿Qué es el CPR y cómo lo calculasteis?','Cuentas por vuelta del eje de salida. 11 pulsos por vuelta del motor × 4 flancos (cuadratura x4) = 44, por la reducción: 11 880 en la base (≈270:1) y ≈22 000 en el hombro (≈506:1). Se puede recalibrar girando 90° reales con `cal`.'),
('¿Qué significa x4?','Contamos los flancos de subida y bajada de A y de B: 4 cuentas por pulso. Da 4 veces más resolución que contar solo los flancos de subida de A, y el orden de A y B da el sentido.'),
('¿Qué resolución tenéis?','0,030° por cuenta en la base y 0,016° en el hombro. No es lo que limita: lo limita la holgura mecánica, que el encoder no ve porque está antes de la reductora.'),
('¿Cómo hacéis el homing?','Manual por referencia: colocamos el brazo en una posición home conocida (recto hacia arriba sobre sus marcas) y le indicamos al firmware que está ahí, poniendo las cuentas a cero al encender o con `z`. La mejora sería un final de carrera para hacerlo automático.'),
('¿Qué pasa si se enciende fuera del home?','Todo queda desplazado: ángulos, IK y rangos. Por eso siempre se enciende en la marca o se hace `z` en ella. Un homing automático lo evitaría.'),
('Explicad vuestro PID.','u = Kp·e + Ki·∫e − Kd·ω filtrada, a 200 Hz, con derivada sobre la medida, anti-windup por integración condicional y límite, PWM mínimo de 24 para vencer el rozamiento, saturación y zona muerta con histéresis (1° base, 2° hombro). El objetivo llega con rampa de 40 °/s.'),
('¿Qué es el windup y cómo lo evitáis?','Cuando la salida está saturada el integrador sigue acumulando error y después provoca una sobreoscilación grande. Solo integramos si no estamos saturados o si el error va en contra de la saturación, limitamos el integrador a ±PWMmáx/Ki y lo ponemos a cero en la zona muerta. La rampa además evita errores grandes.'),
('¿Por qué la derivada sobre la medida?','Para evitar el "derivative kick": si el objetivo cambia de golpe, de/dt es enorme. La velocidad real no salta. Con objetivo fijo es la misma derivada. Además la filtramos (ω_f = 0,8·ω_f + 0,2·ω).'),
('¿Para qué la zona muerta? ¿No perdéis precisión?','Con holgura y rozamiento seco, un PID sin zona muerta oscila alrededor del punto (hunting) y el motor zumba y se calienta. Dentro de la zona muerta el PID todavía afina hasta zm/4 o 400 ms. El coste es un error residual: en el hombro 0,15–0,7°.'),
('¿Cómo ajustasteis las ganancias?','Identificamos el motor con datos reales (escalones, PRBS, chirp) y un modelo con zona muerta y rozamientos (validación 0,34°). Simulando la copia exacta del PID del firmware, minimizamos con Nelder-Mead un coste (ITAE + sobreoscilación + error final + temblor) en 9 variantes del motor para que sea robusto. Resultado Kp 13,31, Ki 0,53, Kd 0,341.'),
('¿Por qué no Ziegler-Nichols?','Necesita llevar el sistema a oscilación sostenida (peligroso) y supone un sistema lineal; el nuestro tiene zona muerta, rozamiento seco y saturación. El ajuste por modelo y optimización las tiene en cuenta.'),
('¿Qué es ITAE?','Integral del tiempo por el valor absoluto del error: ∫ t·|e| dt. Penaliza los errores que duran mucho; favorece respuestas que se asientan rápido sin oscilar.'),
('¿Las ganancias del hombro son las mismas que las de la base?','Sí, como punto de partida, porque el hombro no está identificado aún con datos reales. Funcionan (100 % de llegadas a < 5 mm), pero lo correcto sería identificar el hombro montado y reoptimizar, y añadir feedforward de gravedad.'),
('¿Cuánto sobreoscila?','En las curvas reales del ensayo, prácticamente nada: con la rampa y la zona muerta el PID llega sin pasarse de forma apreciable (la base se pasa ≈0,1°).'),
('Explicad la cinemática inversa.','Base: atan2(y, x). Queda un brazo plano de dos eslabones (L1 = 122, L2 = 142 mm). El codo por la ley del coseno; el hombro como el ángulo de la recta hacia la punta menos la desviación debida al codo. Hay hasta 4 soluciones; nos quedamos con las que caben en los rangos y la más cercana a la postura actual.'),
('¿Qué pasa si el punto está fuera de alcance?','|cos θc| > 1: la IK lo dice ("demasiado lejos/cerca") y no se manda nada. Con el codo limitado la punta solo alcanza entre ≈187 y 264 mm del hombro.'),
('¿Tenéis singularidades?','Sí: sobre el eje de la base (r = 0) la base queda indefinida, y con el codo recto o en el borde del alcance. En línea recta rechazamos trayectorias en las que la base saltaría más de 25°.'),
('¿Cómo planificáis trayectorias?','Tres niveles: rampa articular de 40 °/s en la ESP32; línea recta cartesiana troceada cada 50 ms con IK en cada punto en el PC (con comprobación previa de alcance); y secuencias de puntos como "recoger y dejar".'),
('¿La punta va en línea recta en el ensayo?','No: en el ensayo se mandan las articulaciones directamente, cada una con su rampa, así que la punta hace una curva. La línea recta es una opción aparte del dashboard. En el ensayo lo que medimos es dónde se para.'),
('¿Qué son AP y RP?','ISO 9283. AP: distancia entre el centro de las llegadas y el punto mandado (exactitud). RP: distancia media al centro + 3 desviaciones típicas (repetibilidad).'),
('¿Por qué sin PID es más repetible?','Porque se para siempre igual de corto: un error sistemático muy constante. Repetible pero inexacto. Con PID la parada final varía unas décimas, pero acierta: 1,6 frente a 7,4 mm.'),
('Si sin PID es repetible, ¿por qué no compensáis el error con un offset?','Porque ese error depende de la carga, la tensión de la batería, la velocidad y el desgaste; el offset valdría para unas condiciones. El PID mide y corrige siempre.'),
('¿Cómo medís la posición de la punta?','Con los encoders de base y hombro y el ángulo mandado del codo, por cinemática directa. No con un sensor externo: no vemos la holgura de reductora y brida. Las cifras son de exactitud articular proyectada a la punta. Es una limitación que reconocemos.'),
('¿Qué significan los porcentajes?','% al punto mandado: llegadas a menos de 5 mm del objetivo (100 % con PID, 0 % sin). % al mismo punto: a menos de 5 mm del centro de sus llegadas (100 % en ambos).'),
('¿Por qué P1 y P3 tienen más error que P2 y P4?','En P1/P3 el hombro sube contra la gravedad y el PID termina medio grado por debajo, dentro de su zona muerta. Medio grado con ≈300 mm de palanca son ≈3 mm.'),
('¿Qué es el gemelo digital?','Un modelo que responde como el robot real al mismo PWM: el modelo dinámico identificado del motor más el modelo geométrico (URDF). Lo usamos para ajustar el PID sin desgastar el robot.'),
('¿Qué hace la red neuronal?','Aprende el residuo: la aceleración que el modelo físico no explica. MLP 4-12-12-1. Con datos reales de la base baja el error del gemelo de 0,36° a 0,27° en una prueba que no vio al entrenar.'),
('¿Por qué residual y no una red que lo haga todo?','Porque la física ya explica casi todo con pocos parámetros; la red solo corrige lo que falta, necesita menos datos y generaliza mejor. Cuando metimos el ángulo, sobreajustaba.'),
('¿Usa el PID la red?','No. La red mejora el gemelo. Usarla como feedforward en la ESP32 es trabajo futuro (ya está exportada a C).'),
('¿Por qué ESP32 y no Arduino UNO?','Bluetooth para el mando, más pines con interrupción y PWM por hardware, más velocidad para dos encoders x4 y un lazo a 200 Hz, y memoria no volátil para rangos y calibración.'),
('¿Cómo funciona el TB6612?','Dos puentes H. Por canal: PWM para la magnitud, IN1/IN2 para el sentido; IN1 = IN2 = 1 es freno en corto. STBY habilita. Lo alimentamos a 12 V de la LiPo.'),
('¿Qué diferencia hay entre frenar en corto y soltar?','En corto se unen los bornes del motor: la fuerza contraelectromotriz genera corriente que frena. Suelto, el motor gira libre por inercia. Nosotros frenamos en corto al llegar.'),
('¿Por qué 20 rpm en el hombro?','Más reducción → más par para sostener el brazo contra la gravedad (el hombro necesita ≈0,8 N·m con el brazo horizontal según las masas estimadas del CAD). La base no carga contra la gravedad y va mejor a 37 rpm.'),
('¿Qué pasó con el codo?','Con el primer diseño el MG90S no levantaba el antebrazo (hacían falta ≈1,6 kg·cm sin carga, sin margen). Pensamos en un servo más fuerte, pero al final acortamos el antebrazo en Onshape: de 104 a 52 mm entre codo y muñeca y de 172 a 71 g. El par en el codo baja a ≈0,7 kg·cm, así que el mismo MG90S lo mueve con margen y no hace falta un UBEC aparte.'),
('¿Cuánto cuesta y cumplís el presupuesto?','168,48 € del material comprado (187,48 € menos 19 € de descuento), dentro de 150–180 €. Los tres servos MG90S ya los teníamos.'),
('¿Qué protecciones tiene?','Rangos por articulación guardados en la ESP32 (frena en los últimos 15° y no deja pasar), PWM limitado, y se suelta el motor si el encoder no cuenta, si va al revés o si no llega. Botón/tecla de PARAR. Si se pierde el mando, los DC frenan.'),
('¿Qué mejoraríais?','Homing automático con final de carrera; medir la punta con un sensor externo; identificar el hombro y añadir feedforward de gravedad; brida metálica para bajar la zona muerta; perfiles de trayectoria sincronizados (quínticos).'),
('¿El control corre en el PC o en el micro?','En la ESP32. El PC solo planifica y manda objetivos; si el PC se cuelga, el brazo sigue sujeto.'),
('¿Cómo resolvisteis que la base "perdiera cuentas"?','No era el encoder: el cuerpo del motor giraba dentro de su soporte. El encoder medía bien el giro del motor, pero la torreta no lo seguía. Se fija el motor por la reductora y la base a la mesa.'),
]
for q,a in QA:
    p=d.add_paragraph(); p.paragraph_format.space_after=Pt(1); p.paragraph_format.keep_with_next=True; r=p.add_run('P: '+q); r.bold=True; r.font.color.rgb=TEAL
    P(d,'R: '+a)

# ---------------- 12
H(d,'12. Lo que NO hemos medido (no afirmarlo)')
B(d,'La posición real de la punta con un sistema externo: las cifras del ensayo vienen de los encoders + cinemática directa.')
B(d,'La identificación del hombro montado y su gemelo con datos reales (los resultados del hombro son de **simulación**).')
B(d,'El error del homing manual (lo estimamos del orden de 1°, sin medir).')
B(d,'Las masas reales de las piezas (las del CAD suponen PETG al 45 % y 180 g por motor).')
B(d,'El CPR exacto del hombro (22 000 en el firmware frente a ≈22 264 teórico; se calibra con `cal h 90`).')

# ---------------- 13
H(d,'13. Guion de la presentación (qué decir en cada diapositiva)')
G=[('1. Portada','Qué es el brazo y qué vamos a enseñar.'),('2. Requisitos','Cada requisito y cómo lo cumplimos, más los extras.'),
('3. Plataforma','Qué es DC y qué es servo, rangos medidos, rediseño del codo para el MG90S.'),('4. Hardware y presupuesto','Por qué ESP32 y TB6612, por qué 20/37 rpm, 168,48 €.'),
('5. Arquitectura','El PC planifica, la ESP32 controla a 200 Hz; telemetría a 50 Hz.'),('6. Encoders y homing','Cuadratura x4, 44 cuentas, CPR, resolución; homing manual por referencia en 3 pasos.'),
('7. IK','Base con atan2, codo con ley del coseno, hombro; elección de solución; ejemplo numérico.'),('8. Trayectorias','Rampa 40 °/s, línea recta cada 50 ms, secuencia recoger y dejar.'),
('9. PID','La ley de control y los 4 detalles: D sobre medida, anti-windup, zona muerta, PWM mínimo.'),('10. Optimización','Identificar → optimizar → robustez; ganancias y coste.'),
('11. Ensayo','Método, AP/RP, 1,6 frente a 7,4 mm, 100 % frente a 0 %, 28 % más rápido.'),('12. Dispersión','Sin PID se para corto siempre; el PID corrige; por qué P1/P3 tienen más error.'),
('13. Curvas','Rampa frente a escalón; PWM suave frente a todo/nada.'),('14. Gemelo','Modelo + red residual, 0,36° → 0,27°; hombro solo en simulación.'),
('15. Problemas','Motor girando en el soporte, brida, servo del codo, cables.'),('16. Demo','Homing, recoger y dejar, PID on/off con OPTIONS.')]
T(d,[['Diapositiva','Mensaje']]+[[a,b] for a,b in G],[4,12])
P(d,'Las notas del orador de cada diapositiva (en el .pptx) tienen el texto completo para leer.',size=9.5,color=GREY)

# ---------------- 14
H(d,'14. Glosario')
for t,s_ in [('GDL / DoF','grado de libertad: cada articulación que se mueve de forma independiente.'),('Lazo cerrado','control que mide la salida y la compara con el objetivo.'),
 ('PWM','modulación por ancho de pulso: la fracción de tiempo encendido fija la tensión media.'),('Puente H','4 interruptores que permiten invertir la tensión en el motor.'),
 ('Encoder incremental','sensor que cuenta pasos desde el encendido; no sabe la posición absoluta.'),('Cuadratura','dos señales desfasadas 90° que dan sentido y 4 cuentas por pulso.'),
 ('CPR','cuentas por vuelta del eje de salida.'),('Homing','fijar la referencia de posición al arrancar.'),('IK / FK','cinemática inversa / directa.'),
 ('Windup','acumulación del integrador durante la saturación.'),('Zona muerta','banda de error en la que el control no actúa.'),('Histéresis','umbrales distintos para entrar y salir de un estado.'),
 ('ITAE','∫ t·|e| dt, criterio de calidad de la respuesta.'),('Nelder-Mead','optimizador sin derivadas basado en un símplex.'),('PRBS / chirp','señales de identificación: pseudoaleatoria binaria / seno de frecuencia creciente.'),
 ('ISO 9283','norma de medida de prestaciones de robots: AP (exactitud) y RP (repetibilidad).'),('Gemelo digital','modelo que replica el comportamiento del robot real.'),('MLP','red neuronal de capas totalmente conectadas.'),
 ('NVS','memoria no volátil de la ESP32 (se conserva al apagar).'),('UBEC','regulador conmutado que baja la tensión de la batería a 5/6 V.')]:
    P(d,f'**{t}:** {s_}')
d.save('../Guia_de_estudio_Brazo_Robotico.docx'); print('ok')
