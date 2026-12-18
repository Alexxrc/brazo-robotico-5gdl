const pptxgen = require('pptxgenjs');
const SK = process.argv[2];
const { applyTheme } = require(SK + '/scripts/apply_theme.js');
const FIG = '../figuras/';
const OUT = '../Presentacion_Brazo_Robotico.pptx';
const THEME = { name: 'Brazo PID', headFontFace: 'Calibri', bodyFontFace: 'Calibri',
  colors: { dk1: '1F2937', lt1: 'FFFFFF', dk2: '0B2E2B', lt2: 'EEF6F5', accent1: '0F766E', accent2: 'C2410C',
    accent3: '6B7280', accent4: '14B8A6', accent5: 'F59E0B', accent6: '334155', hlink: '0F766E', folHlink: '6B7280' } };
const pres = new pptxgen(); pres.layout = 'LAYOUT_16x9';
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = 'Brazo robótico de 5 GDL con control PID';
const C = pres.SchemeColor;
pres.defineSlideMaster({ title: 'CONTENIDO', background: { color: 'FFFFFF' },
  objects: [{ placeholder: { options: { name: 'title', type: 'title', x: 0.5, y: 0.28, w: 9, h: 0.7, fontSize: 28, bold: true, color: C.text2, valign: 'middle', margin: 0 }, text: '' } }],
  slideNumber: { x: 9.2, y: 5.25, w: 0.5, h: 0.25, fontSize: 10, color: C.accent3 } });
pres.defineSlideMaster({ title: 'OSCURA', background: { color: '0B2E2B' },
  objects: [{ placeholder: { options: { name: 'title', type: 'title', x: 0.5, y: 1.2, w: 5.2, h: 1.6, fontSize: 36, bold: true, color: C.background1, valign: 'bottom', align: 'left', margin: 0 }, text: '' } }] });

let n = 0;
const tb = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, margin: 0, valign: 'top', objectName: 'txt' + (n++) }, o));
const card = (s, x, y, w, h, fill) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.background2 }, line: { color: fill || C.background2 }, objectName: 'card' + (n++) });
const circ = (s, x, y, d, txt, col) => { s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: col || C.accent1 }, line: { color: col || C.accent1 }, objectName: 'c' + (n++) });
  tb(s, txt, { x, y, w: d, h: d, align: 'center', valign: 'middle', fontSize: 14, bold: true, color: C.background1 }); };
const img = (s, f, x, y, w, h, o) => s.addImage(Object.assign({ path: FIG + f, x, y, w, h, objectName: 'img' + (n++), altText: f }, o || {}));
const cap = (s, t, x, y, w) => tb(s, t, { x, y, w, h: 0.3, fontSize: 10, color: C.accent3, italic: true });
const slide = (titulo, sec, master) => { const s = pres.addSlide({ masterName: master || 'CONTENIDO', sectionTitle: sec }); s.addText(titulo, { placeholder: 'title' }); return s; };

// ---------- 1 portada
pres.addSection({ title: 'Introducción' });
let s = slide('Brazo robótico de 5 GDL con control PID', 'Introducción', 'OSCURA');
tb(s, 'Robot\'s Control Architectures · UC3M\nPráctica de grupo: montaje y control de una plataforma robótica', { x: 0.5, y: 3.0, w: 5.2, h: 0.8, fontSize: 14, color: 'A7D7D2' });
tb(s, 'Alejandro · Héctor · Lucas', { x: 0.5, y: 4.3, w: 5.2, h: 0.35, fontSize: 14, color: C.background1, bold: true });
img(s, 'dashboard_3d.png', 5.9, 1.55, 3.8, 2.31);
s.addNotes('Presentamos nuestro brazo de 5 grados de libertad. Dos articulaciones (base y hombro) llevan motores DC con encoder y un PID propio; codo, muñeca y pinza son servos. Lo manejamos con un mando de PS4 o desde un dashboard web con cinemática inversa. Al final haremos la prueba en directo de apilar cubos.');

// ---------- 2 requisitos
s = slide('Cumplimos todos los requisitos del enunciado', 'Introducción');
const req = [['5 GDL', 'base, hombro, codo, muñeca y pinza (mínimo pedido: 3)'], ['2 DC con PID', 'base y hombro, JGB37-520 con encoder, PID a 200 Hz'],
  ['Homing', 'manual por referencia: home conocido y cero de encoders'], ['168,48 €', 'material comprado, dentro de 150–180 €'],
  ['Apilar cubos', 'IK + secuencia "recoger y dejar"'], ['Extras', 'GUI 3D, mando PS4, PID por optimización, gemelo + red neuronal']];
req.forEach((r, i) => { const x = 0.5 + (i % 3) * 3.07, y = 1.25 + Math.floor(i / 3) * 1.95;
  card(s, x, y, 2.85, 1.75); circ(s, x + 0.2, y + 0.22, 0.42, '✓');
  tb(s, r[0], { x: x + 0.75, y: y + 0.22, w: 2.0, h: 0.42, fontSize: 18, bold: true, color: C.accent1, valign: 'middle' });
  tb(s, r[1], { x: x + 0.2, y: y + 0.8, w: 2.5, h: 0.85, fontSize: 14 }); });
s.addNotes('Repaso de requisitos: al menos 3 GDL (tenemos 5), dos DC en lazo cerrado con PID (base y hombro), sensores con homing, presupuesto entre 150 y 180 euros y la tarea de apilar cubos. Además hicimos los extras que valora el enunciado: interfaz gráfica, mando y estimación del PID por optimización, no a ojo.');

// ---------- 3 plataforma
pres.addSection({ title: 'Plataforma y hardware' });
s = slide('Plataforma: 2 motores DC en lazo cerrado y 3 servos', 'Plataforma y hardware');
img(s, 'dashboard_3d.png', 0.5, 1.2, 4.3, 2.61);
cap(s, 'Modelo 3D del dashboard, con las mallas del CAD de Onshape', 0.5, 3.9, 4.3);
const art = [['Base', 'DC 37 rpm + encoder', '−178,5° a 135,7°'], ['Hombro', 'DC 20 rpm + encoder', '−85° a 86,9°'], ['Codo', 'servo MG90S', '−90° a 65°'], ['Muñeca', 'servo MG90S', '−90° a 90°'], ['Pinza (TPU)', 'servo MG90S', '0 a 30°']];
const rows = [[{ text: 'Articulación', options: { bold: true, color: C.background1, fill: { color: C.accent1 } } }, { text: 'Actuador', options: { bold: true, color: C.background1, fill: { color: C.accent1 } } }, { text: 'Rango medido', options: { bold: true, color: C.background1, fill: { color: C.accent1 } } }]]
  .concat(art.map((a, i) => a.map((v, j) => ({ text: v, options: { bold: j === 0, fill: { color: i % 2 ? 'FFFFFF' : 'EEF6F5' } } }))));
s.addTable(rows, { x: 5.1, y: 1.2, w: 4.4, colW: [1.25, 1.75, 1.4], fontSize: 12, color: '1F2937', border: { type: 'solid', pt: 0.5, color: 'D1D5DB' }, rowH: 0.4, objectName: 'tablaArt' });
tb(s, 'Cotas del CAD: hombro a 119 mm del suelo, brazo 122 mm, antebrazo 52 mm, pinza 90 mm. Cambios: soportes para el JGB37-520 y antebrazo acortado para el MG90S.', { x: 5.1, y: 3.75, w: 4.4, h: 1.1, fontSize: 14 });
s.addNotes('El diseño está en Onshape. Lo adaptamos a motores DC en base y hombro, que son las articulaciones en lazo cerrado. El codo empezó con un MG90S que no levantaba el antebrazo: con las masas del CAD necesitaba unos 1,6 kg·cm sin carga, justo el límite del servo. En vez de comprar uno más grande, acortamos el antebrazo de 104 a 52 milímetros y bajó de 172 a 71 gramos; ahora el codo necesita unos 0,7 kg·cm y el mismo MG90S va perfecto. Los rangos de la tabla los medimos en el brazo real con el cero en el brazo recto hacia arriba.');

// ---------- 4 hardware y presupuesto
s = slide('Hardware elegido y presupuesto', 'Plataforma y hardware');
img(s, 'foto_electronica.jpg', 0.5, 1.2, 3.5, 2.63);
cap(s, 'Electrónica dentro de la base', 0.5, 3.9, 3.5);
tb(s, '168,48 €', { x: 4.4, y: 1.15, w: 5.1, h: 0.8, fontSize: 44, bold: true, color: C.accent2 });
tb(s, 'material comprado (187,48 € − 19 € de descuento)', { x: 4.4, y: 1.95, w: 5.1, h: 0.3, fontSize: 12, color: C.accent3 });
tb(s, [
  { text: 'ESP32: ', options: { bold: true } }, { text: 'Bluetooth para el mando, interrupciones para 2 encoders, PWM por hardware', options: { breakLine: true } },
  { text: 'TB6612FNG: ', options: { bold: true } }, { text: 'un puente H doble para los dos DC', options: { breakLine: true } },
  { text: 'JGB37-520 12 V: ', options: { bold: true } }, { text: 'reductora metálica + encoder Hall', options: { breakLine: true } },
  { text: 'LiPo 3S + UBEC 5/6 V 3 A: ', options: { bold: true } }, { text: '12 V a motores, 5 V a servos y lógica' }],
  { x: 4.4, y: 2.45, w: 5.1, h: 2.4, fontSize: 14, paraSpaceAfter: 6 });
s.addNotes('Elegimos una ESP32 en vez del Arduino UNO del ejemplo porque necesitamos leer dos encoders en cuadratura por interrupción, generar cinco PWM y conectar el mando por Bluetooth a la vez. Un único TB6612 maneja los dos motores DC. El hombro lleva el motor de 20 rpm porque carga contra la gravedad y necesita más par; la base, el de 37 rpm. El total comprado es 187,48 € con un descuento de 19 €, es decir, 168,48 €. El servo del codo se compró después y su precio es estimado.');

// ---------- 5 arquitectura
s = slide('Arquitectura: el PC planifica y la ESP32 controla', 'Plataforma y hardware');
img(s, 'arquitectura.png', 0.9, 1.1, 8.2, 3.8);
s.addNotes('El PC no controla los motores: solo planifica (cinemática inversa, trayectorias) y manda objetivos por USB. El lazo de control corre en la ESP32 a 200 Hz, así que si el PC se cuelga el brazo sigue sujeto. La ESP32 devuelve telemetría a 50 Hz, que usamos para el 3D, las gráficas y el ensayo. El mando y el dashboard pueden usarse a la vez: manda el último que mueve.');

// ---------- 6 encoders y homing
pres.addSection({ title: 'Movimiento' });
s = slide('Encoders en cuadratura x4 y homing por referencia', 'Movimiento');
const st6 = [['44', 'cuentas por vuelta del motor (11 pulsos × 4 flancos)'], ['11 880', 'CPR de la base (44 × reducción ≈ 270)'], ['0,03°', 'por cuenta en la base · 0,016° en el hombro']];
st6.forEach((v, i) => { const y = 1.2 + i * 1.22; card(s, 0.5, y, 4.2, 1.05);
  tb(s, v[0], { x: 0.7, y: y + 0.12, w: 1.6, h: 0.8, fontSize: 28, bold: true, color: C.accent1, valign: 'middle' });
  tb(s, v[1], { x: 2.3, y: y + 0.12, w: 2.25, h: 0.8, fontSize: 14, valign: 'middle' }); });
tb(s, 'Homing manual por referencia', { x: 5.2, y: 1.2, w: 4.3, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
['Se coloca el brazo en el home: recto hacia arriba, sobre sus marcas (posición conocida en vueltas/cuentas).', 'Al encender, o con la orden z, las cuentas se ponen a 0: ese es el cero de base y hombro.', 'Desde ahí valen los rangos guardados en la memoria de la ESP32, que no dejan chocar ni enredar cables.']
  .forEach((t, i) => { circ(s, 5.2, 1.8 + i * 1.0, 0.4, String(i + 1)); tb(s, t, { x: 5.75, y: 1.78 + i * 1.0, w: 3.75, h: 0.9, fontSize: 14 }); });
s.addNotes('El encoder Hall da 11 pulsos por vuelta del motor en dos canales desfasados 90 grados. Leemos los cuatro flancos de A y B por interrupción con una tabla de transiciones: 44 cuentas por vuelta del motor; la tabla también detecta saltos imposibles por ruido. Multiplicado por la reducción da el CPR: 11 880 en la base, unas 22 000 en el hombro. Como el encoder es incremental hace falta homing. El nuestro es manual por referencia: ponemos el brazo en una posición conocida y le decimos al firmware que está ahí. La mejora sería un final de carrera para hacerlo automático.');

// ---------- 7 IK
s = slide('Cinemática inversa: geometría cerrada', 'Movimiento');
img(s, 'ik_plano.png', 0.5, 1.1, 4.0, 3.75);
tb(s, [
  { text: '1. Base: ', options: { bold: true, color: C.accent1 } }, { text: 'θb = atan2(y, x)', options: { breakLine: true } },
  { text: '2. Codo (ley del coseno): ', options: { bold: true, color: C.accent1 } }, { text: 'cos θc = (r² + z² − L1² − L2²) / (2·L1·L2)', options: { breakLine: true } },
  { text: '3. Hombro: ', options: { bold: true, color: C.accent1 } }, { text: 'θh = atan2(r, z) − atan2(L2·sen θc, L1 + L2·cos θc)', options: { breakLine: true } },
  { text: '4. Elegir: ', options: { bold: true, color: C.accent1 } }, { text: 'hasta 4 soluciones; se quedan las que caben en los rangos y gana la más cercana a la postura actual' }],
  { x: 4.8, y: 1.2, w: 4.7, h: 2.9, fontSize: 14, paraSpaceAfter: 8 });
card(s, 4.8, 4.2, 4.7, 0.65);
tb(s, 'Comprobación: (217,9; 0; 203,7) mm → θh = 38,68°, θc = 55,45° → directa = el mismo punto', { x: 4.95, y: 4.25, w: 4.45, h: 0.55, fontSize: 12, valign: 'middle' });
s.addNotes('La muñeca solo gira sobre sí misma, así que la posición de la punta la deciden base, hombro y codo: tres incógnitas, tres coordenadas. Primero la base apunta al objetivo con atan2. Queda un problema plano de dos eslabones: L1 el brazo y L2 el antebrazo más la pinza. El codo sale de la ley del coseno; si el coseno se sale de ±1 el punto está fuera de alcance. Hay dos soluciones, codo arriba y abajo, y otras dos girando la base 180 grados y alcanzando por detrás. Nos quedamos con las que caben en los rangos y la más cercana a la postura actual. Los ángulos se miden desde la vertical porque nuestro cero es el brazo recto hacia arriba.');

// ---------- 8 trayectorias
s = slide('Planificación de trayectorias en tres niveles', 'Movimiento');
const tr = [['Rampa articular', 'En la ESP32: el objetivo avanza a 40 °/s y el PID lo sigue. Sin escalones de referencia ni saturaciones bruscas. Servos a 120 °/s.'],
  ['Línea recta', 'En el PC: la recta se trocea cada 50 ms (40 mm/s), IK en cada punto. Se rechaza antes de mover si un punto no es alcanzable o la base salta > 25°.'],
  ['Secuencia de puntos', '"Recoger y dejar": arriba → coger → arriba → dejar, con pausa en cada punto. Es la base de la tarea de apilar cubos.']];
tr.forEach((t, i) => { const x = 0.5 + i * 3.07; card(s, x, 1.25, 2.85, 3.5); circ(s, x + 0.2, 1.45, 0.5, String(i + 1), i === 1 ? C.accent2 : C.accent1);
  tb(s, t[0], { x: x + 0.2, y: 2.1, w: 2.5, h: 0.45, fontSize: 18, bold: true, color: C.text2 });
  tb(s, t[1], { x: x + 0.2, y: 2.6, w: 2.5, h: 2.05, fontSize: 14 }); });
s.addNotes('Planificamos en tres niveles. En el más bajo, la ESP32 no da un escalón al PID: mueve el objetivo con una rampa de 40 grados por segundo, lo que da movimientos suaves y evita que el integrador se cargue. Si queremos que la punta vaya en línea recta, el PC divide la recta en puntos cada 50 ms, resuelve la IK en cada uno y los manda en secuencia; antes de mover comprueba que todos sean alcanzables. Para la tarea encadenamos puntos: arriba, coger, arriba, dejar.');

// ---------- 9 PID implementación
pres.addSection({ title: 'Control' });
s = slide('PID implementado desde cero en la ESP32', 'Control');
img(s, 'bloques_pid.png', 0.9, 1.0, 8.2, 2.68);
const pc = [['D sobre la medida', 'sin "patada" al mover el objetivo'], ['Anti-windup', 'integración condicional + límite'], ['Zona muerta', 'base 1°, hombro 2°, con histéresis'], ['PWM mínimo 24', 'vence el rozamiento seco']];
pc.forEach((t, i) => { const x = 0.5 + i * 2.3; card(s, x, 3.85, 2.15, 1.15);
  tb(s, t[0], { x: x + 0.15, y: 3.95, w: 1.9, h: 0.4, fontSize: 14, bold: true, color: C.accent1 });
  tb(s, t[1], { x: x + 0.15, y: 4.35, w: 1.9, h: 0.6, fontSize: 12 }); });
s.addNotes('u = Kp·e + Ki·integral de e − Kd·velocidad. La derivada la calculamos sobre la velocidad medida y filtrada, no sobre el error, para que al mover el objetivo no haya un pico. El anti-windup: el integrador solo acumula si la salida no está saturada o si el error empuja en sentido contrario, y además está acotado. La zona muerta: cuando el error es menor que 1 grado en la base o 2 en el hombro, el PID afina hasta un cuarto de la zona o 400 ms y luego frena en corto; así no zumba. Y si el PID pide menos de 24 de PWM aplicamos 24, porque por debajo el motor no se mueve.');

// ---------- 10 optimización
s = slide('Ganancias obtenidas por optimización, no a ojo', 'Control');
const op = [['Identificar', 'Datos reales del motor (escalones, PRBS, chirp). Modelo con zona muerta y rozamientos. Error de validación 0,34°.'],
  ['Optimizar', 'Nelder-Mead sobre el modelo con la copia exacta del PID. Coste: ITAE + sobreoscilación + error final + temblor.'],
  ['Robustez', '9 motores (±20 % de K, rozamiento ×0,5/×2) y escalones de 2 a 180°. Se minimiza nominal + media + peor caso.']];
op.forEach((t, i) => { const x = 0.5 + i * 3.07; card(s, x, 1.15, 2.85, 1.85);
  tb(s, t[0], { x: x + 0.15, y: 1.25, w: 2.55, h: 0.38, fontSize: 16, bold: true, color: C.accent1 });
  tb(s, t[1], { x: x + 0.15, y: 1.63, w: 2.6, h: 1.35, fontSize: 12 }); });
img(s, 'pid_m1_sim.png', 0.5, 3.15, 5.6, 1.68);
tb(s, 'Kp 13,31 · Ki 0,53 · Kd 0,341', { x: 6.3, y: 3.2, w: 3.2, h: 0.5, fontSize: 18, bold: true, color: C.accent2 });
tb(s, 'Coste 2,95 frente a 5,44 del autoajuste previo en el robot. Orden real de 90° → 89,85°.', { x: 6.3, y: 3.75, w: 3.2, h: 1.0, fontSize: 14 });
s.addNotes('Este es uno de los extras que pide el enunciado. Primero identificamos el motor de la base con datos reales: le metimos escalones, una señal pseudoaleatoria y un barrido senoidal, y ajustamos un modelo de segundo orden con zona muerta, rozamiento viscoso y seco. Con ese modelo, el optimizador Nelder-Mead prueba ganancias y mide un coste: error integrado ponderado por el tiempo, sobreoscilación, error final y temblor. Para no ajustar a un motor perfecto, el coste se evalúa en nueve variantes del motor y se pondera el peor caso. Las gráficas: gris el PID anterior, azul el optimizado, líneas finas los motores alterados.');

// ---------- 11 ensayo resultados
pres.addSection({ title: 'Resultados' });
s = slide('Ensayo real: el PID es 4,6 veces más exacto', 'Resultados');
const big = [['1,6 mm', '7,4 mm', 'error medio de la punta'], ['100 %', '0 %', 'llegadas a < 5 mm'], ['1,84 s', '2,56 s', 'tiempo medio de llegada'], ['0,65 mm', '0,38 mm', 'repetibilidad RP (ISO 9283)']];
big.forEach((b, i) => { const y = 1.15 + i * 0.95; card(s, 0.5, y, 4.6, 0.82);
  tb(s, b[0], { x: 0.65, y: y + 0.08, w: 1.45, h: 0.66, fontSize: 24, bold: true, color: C.accent1, valign: 'middle' });
  tb(s, b[1], { x: 2.1, y: y + 0.08, w: 1.15, h: 0.66, fontSize: 18, bold: true, color: C.accent2, valign: 'middle' });
  tb(s, b[2], { x: 3.25, y: y + 0.08, w: 1.8, h: 0.66, fontSize: 12, valign: 'middle' }); });
tb(s, [{ text: 'con PID', options: { color: C.accent1, bold: true } }, { text: '   sin PID', options: { color: C.accent2, bold: true } }], { x: 0.65, y: 4.98, w: 3.5, h: 0.3, fontSize: 12 });
s.addChart(pres.charts.BAR, [{ name: 'Con PID', labels: ['P1 arriba', 'P2 coger', 'P3 arriba', 'P4 dejar'], values: [2.43, 0.79, 2.39, 0.72] },
  { name: 'Sin PID', labels: ['P1 arriba', 'P2 coger', 'P3 arriba', 'P4 dejar'], values: [8.18, 6.45, 8.13, 6.72] }],
  { x: 5.35, y: 1.1, w: 4.2, h: 3.9, barDir: 'col', chartColors: ['0F766E', 'C2410C'], showTitle: true, title: 'Exactitud AP por punto (mm)', titleFontSize: 12, titleColor: '1F2937', titleFontFace: '+mn-lt',
    showValue: true, dataLabelPosition: 'outEnd', dataLabelFontSize: 10, dataLabelFormatCode: '0.0', dataLabelFontFace: '+mn-lt', dataLabelColor: '1F2937',
    catAxisLabelColor: '6B7280', valAxisLabelColor: '6B7280', catAxisLabelFontSize: 10, valAxisLabelFontSize: 10, catAxisLabelFontFace: '+mn-lt', valAxisLabelFontFace: '+mn-lt',
    valGridLine: { color: 'E5E7EB', size: 0.5 }, catGridLine: { style: 'none' }, showLegend: true, legendPos: 'b', legendFontSize: 10, legendFontFace: '+mn-lt', valAxisMaxVal: 12, objectName: 'graficoAP' });
s.addNotes('El dashboard repite solo la secuencia recoger y dejar: 4 puntos, 10 veces con PID y 10 sin PID, 80 llegadas reales. En cada punto espera a que el brazo esté quieto y lee los encoders. Exactitud AP es la distancia del centro de las llegadas al punto mandado; repetibilidad RP es la distancia media al centro más tres desviaciones típicas, como define la ISO 9283. Con PID la punta queda a 1,6 mm de media y el 100 % de las llegadas dentro de 5 mm; sin PID, 7,4 mm y ninguna. Además el PID es un 28 % más rápido. Sin PID es algo más repetible porque comete siempre el mismo error.');

// ---------- 12 dispersión
s = slide('Sin PID se para siempre antes; el PID corrige', 'Resultados');
img(s, 'dispersion_llegadas.png', 0.5, 1.05, 9.0, 2.92);
tb(s, [{ text: 'Sin PID: ', options: { bold: true, color: C.accent2 } }, { text: 'frena al entrar en la tolerancia y se queda corto, siempre igual (repetible pero inexacto).', options: { breakLine: true } },
  { text: 'Con PID: ', options: { bold: true, color: C.accent1 } }, { text: 'sigue afinando dentro de la zona muerta; el hombro al subir queda 0,5–0,7° bajo, por eso P1 y P3 tienen ≈ 3 mm.' }],
  { x: 0.5, y: 4.1, w: 9.0, h: 0.95, fontSize: 14, paraSpaceAfter: 4 });
s.addNotes('Cada punto es una llegada, en milímetros respecto al punto mandado; el círculo es la tolerancia de 5 mm. Las naranjas, sin PID, están todas juntas pero fuera: el modo sin PID frena en cuanto entra en su tolerancia de 1,5 a 2 grados y la inercia no le basta. Las verdes, con PID, están dentro. P1 y P3 tienen más error porque el hombro sube contra la gravedad y se queda medio grado por debajo, dentro de su zona muerta de 2 grados, que pusimos por la holgura de la brida. Ojo: medimos con el encoder del motor, antes de la reductora, así que no vemos la holgura; el error real de la punta será algo mayor.');

// ---------- 13 curvas
s = slide('Curvas de respuesta reales a 50 Hz', 'Resultados');
img(s, 'curvas_movimiento.png', 1.0, 1.0, 8.0, 4.07);
s.addNotes('Mismo movimiento de P1 a P2, a la izquierda con PID, a la derecha sin PID. La línea discontinua es el objetivo que sigue el control: con PID es una rampa, sin PID un escalón. Con PID el ángulo real sigue la rampa con algo de retraso y llega sin sobreoscilación en algo más de un segundo; la sombra es el PWM, que baja suavemente al acercarse. Sin PID el PWM es todo o nada con dos velocidades: rápido, luego lento en los últimos 15 grados, y se para antes de llegar.');

// ---------- 14 gemelo
s = slide('Gemelo digital con red neuronal residual', 'Resultados');
img(s, 'red_m1.png', 0.5, 1.1, 5.2, 2.84);
cap(s, 'Validación con datos reales del motor de la base (chirp no usado al entrenar)', 0.5, 4.0, 5.2);
tb(s, '0,36° → 0,27°', { x: 6.0, y: 1.15, w: 3.5, h: 0.65, fontSize: 28, bold: true, color: C.accent1 });
tb(s, 'error del gemelo sin y con red (−25 %)', { x: 6.0, y: 1.8, w: 3.5, h: 0.3, fontSize: 12, color: C.accent3 });
tb(s, [{ text: 'Modelo físico + MLP 4→12→12→1 que predice la aceleración que le falta', options: { bullet: true, breakLine: true } },
  { text: 'Entradas: velocidad, PWM, freno, suelto', options: { bullet: true, breakLine: true } },
  { text: 'Hombro con gravedad: preparado, validado solo en simulación', options: { bullet: true } }],
  { x: 6.0, y: 2.3, w: 3.5, h: 2.5, fontSize: 14, paraSpaceAfter: 6 });
s.addNotes('El gemelo es el modelo físico que identificamos. Un modelo sencillo no captura holguras ni rozamientos que cambian con la velocidad, así que añadimos una red neuronal pequeña que aprende solo la diferencia: la aceleración que le falta al modelo. Con datos reales de la base, en una prueba que la red no vio al entrenar, el error baja de 0,36 a 0,27 grados. Probamos a meter el ángulo como entrada y sobreajustaba. Para el hombro está todo preparado con el término de gravedad, pero solo lo hemos validado en simulación.');

// ---------- 15 problemas
pres.addSection({ title: 'Cierre' });
s = slide('Problemas reales y cómo los resolvimos', 'Cierre');
const pr = [['La base perdía cuentas', 'el motor giraba dentro de su soporte', 'fijarlo por la reductora y la base a la mesa'],
  ['Holgura del hombro', 'brida con tornillo de plástico', 'zona muerta de 2° y brida metálica'],
  ['El codo no levantaba', 'MG90S sin margen de par', 'codo más pequeño y ligero'],
  ['Cables enredados', 'paso de cables fuera del eje', 'rangos guardados en la ESP32']];
pr.forEach((p, i) => { const y = 1.15 + i * 0.95; circ(s, 0.5, y + 0.12, 0.5, '!', C.accent2);
  tb(s, p[0], { x: 1.2, y: y + 0.05, w: 2.6, h: 0.7, fontSize: 16, bold: true, valign: 'middle' });
  tb(s, 'Causa: ' + p[1], { x: 3.9, y: y + 0.05, w: 2.8, h: 0.7, fontSize: 14, valign: 'middle' });
  tb(s, '→ ' + p[2], { x: 6.8, y: y + 0.05, w: 2.7, h: 0.7, fontSize: 14, color: C.accent1, bold: true, valign: 'middle' }); });
s.addNotes('Los problemas más importantes fueron mecánicos. La base parecía perder cuentas del encoder, y la causa real era que el cuerpo del motor giraba dentro de su soporte, así que el encoder medía bien un giro que no llegaba a la torreta. El hombro tiene holgura en la brida, que compensamos con una zona muerta de 2 grados. El MG90S del codo no tenía par con el primer diseño, así que hicimos el codo más pequeño. Y los cables de la base se enredaban, por eso guardamos rangos en la memoria de la ESP32.');

// ---------- 16 demo
s = slide('Demo en directo: apilar cubos', 'Cierre', 'OSCURA');
tb(s, [{ text: 'Home: brazo recto arriba sobre sus marcas → cero', options: { bullet: { type: 'number' }, breakLine: true } },
  { text: 'IK al cubo: arriba → bajar en línea recta → cerrar pinza', options: { bullet: { type: 'number' }, breakLine: true } },
  { text: 'Subir, ir sobre la pila, bajar y soltar', options: { bullet: { type: 'number' }, breakLine: true } },
  { text: 'Con mando PS4 o dashboard; PID on/off para comparar', options: { bullet: { type: 'number' } } }],
  { x: 5.9, y: 1.2, w: 3.7, h: 3.2, fontSize: 16, color: C.background1, paraSpaceAfter: 10 });
tb(s, 'PID: 1,6 mm frente a 7,4 mm, y un 28 % más rápido', { x: 0.5, y: 3.0, w: 5.2, h: 0.8, fontSize: 16, color: 'A7D7D2' });
s.addNotes('Conclusión: cumplimos los requisitos y medimos con datos reales que el PID es necesario para la exactitud. Ahora la demostración: hacemos homing poniendo el brazo en su marca, y apilamos los cubos con la secuencia recoger y dejar. Si da tiempo, desactivamos el PID con OPTIONS para que se vea la diferencia.');

pres.writeFile({ fileName: OUT }).then(async () => { await applyTheme(OUT, THEME); console.log('ok'); });
