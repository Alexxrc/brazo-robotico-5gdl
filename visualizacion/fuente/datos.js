// Textos y datos de la visualización. Todo lo que se puede leer al hacer click está aquí.

// ---------------------------------------------------------------- piezas del CAD
// tipo: impreso | motor | servo | tornilleria | rodamiento | electronica
export const PIEZAS = {
  base_placa: {nombre: 'Placa inferior de la base', tipo: 'impreso', paso: 1,
    desc: 'El disco de 193 mm que apoya en la mesa. Todo el brazo se apoya en él.',
    nota: 'Truco aprendido: atornilla o pega la base a la mesa. Al principio el brazo entero giraba sobre la mesa en vez de girar solo la torreta.'},
  base_carcasa: {nombre: 'Carcasa de la base', tipo: 'impreso', paso: 1,
    desc: 'Aloja el motor de la base. La ventana lateral es la salida de todos los cables hacia la electrónica.'},
  motor_base: {nombre: 'Motor de la base (M1)', tipo: 'motor', paso: 1, esquematico: true,
    desc: 'Motor DC JGB37-520 de 12 V y 37 rpm con reductora y encoder Hall. Gira la torreta. Lo controla el PID de la ESP32 a 200 Hz.',
    datos: ['Driver: TB6612FNG, canal A (PWMA D25, AIN1 D26, AIN2 D27)', 'Encoder: D34 y D35, cuadratura x4', '≈ 11 880 cuentas por vuelta del eje', 'Rango: −178,5° a 135,7°'],
    nota: 'No está en el CAD: aquí se dibuja en su sitio de forma esquemática. Nos dio guerra: el cuerpo del motor giraba dentro de su soporte y parecía que el encoder «perdía cuentas».'},
  base_corona: {nombre: 'Rodamiento de la base', tipo: 'rodamiento', paso: 2,
    desc: 'Jaula de bolas entre la base y la torreta. Aguanta el peso del brazo para que el eje del motor solo tenga que girar.'},
  tor_plato: {nombre: 'Plato giratorio', tipo: 'impreso', paso: 2,
    desc: 'Une el eje del motor de la base con la torreta. Apoya sobre el rodamiento.'},
  tor_cuerpo: {nombre: 'Cuerpo de la torreta', tipo: 'impreso', paso: 2,
    desc: 'Gira con la base (articulación 1) y sostiene el hombro.'},
  hom_motor: {nombre: 'Motor del hombro (M2)', tipo: 'motor', paso: 3,
    desc: 'Motor DC JGB37-520 de 12 V y 20 rpm. De izquierda a derecha: reductora, motor y encoder. Levanta todo el brazo, así que es el que más sufre por el peso.',
    datos: ['Driver: TB6612FNG, canal B (PWMB D14, BIN1 D13, BIN2 D4)', 'Encoder: D36 (VP) y D39 (VN)', '≈ 22 264 cuentas por vuelta del eje', 'Rango: −85° a 86,9°']},
  hom_acople: {nombre: 'Acople del eje del hombro', tipo: 'impreso', paso: 3,
    desc: 'Brida que une el eje de 6 mm (con cara plana en D) del motor con la carcasa del hombro.',
    nota: 'Con un tornillo de plástico la brida bailaba. Mejor un prisionero metálico M3 apretado contra la cara plana y una gota de Loctite 243.'},
  hom_soporte_motor: {nombre: 'Soporte del motor del hombro', tipo: 'impreso', paso: 3,
    desc: 'Sujeta la reductora del motor contra la torreta con cuatro tornillos M3.'},
  hom_tornillos: {nombre: 'Tornillería M3 del hombro', tipo: 'tornilleria', paso: 3,
    desc: 'Cuatro tornillos M3 con arandela y tuerca que fijan el motor a su soporte.'},
  hom_carcasa_a: {nombre: 'Carcasa del hombro (lado del motor)', tipo: 'impreso', paso: 4,
    desc: 'Media carcasa del eje del hombro. Las dos mitades encierran el acople.'},
  hom_carcasa_b: {nombre: 'Carcasa del hombro (lado opuesto)', tipo: 'impreso', paso: 4,
    desc: 'La otra media carcasa del eje del hombro.'},
  hom_tapa: {nombre: 'Tapa lateral del hombro', tipo: 'impreso', paso: 4,
    desc: 'Cierra el eje del hombro por el lado contrario al motor.'},
  brazo: {nombre: 'Brazo (hombro → codo)', tipo: 'impreso', paso: 5,
    desc: 'El eslabón largo: 122 mm entre el eje del hombro y el del codo. Impreso en PETG.'},
  codo_motor: {nombre: 'Motor del codo (en el CAD)', tipo: 'servo', paso: 6,
    desc: 'En el CAD el codo reutiliza el módulo del hombro y aparece la silueta de un JGB37. En el brazo real el codo lo mueve un servo MG90S (S3).',
    datos: ['Señal: D23', 'Alimentación: 5 V de la UBEC', 'Rango: −90° a 65°'],
    nota: 'El primer antebrazo pedía ≈1,6 kg·cm y el MG90S no podía. En vez de un servo más grande acortamos el antebrazo: ahora pide ≈0,7 kg·cm.'},
  codo_acople: {nombre: 'Acople del eje del codo', tipo: 'impreso', paso: 6,
    desc: 'Une el eje del actuador del codo con la carcasa.'},
  codo_soporte: {nombre: 'Soporte del actuador del codo', tipo: 'impreso', paso: 6,
    desc: 'Sujeta el actuador del codo contra el brazo.'},
  codo_tornillos: {nombre: 'Tornillería M3 del codo', tipo: 'tornilleria', paso: 6,
    desc: 'Tornillos M3 con arandela y tuerca del módulo del codo.'},
  codo_carcasa_a: {nombre: 'Carcasa del codo', tipo: 'impreso', paso: 6,
    desc: 'Media carcasa del eje del codo.'},
  codo_carcasa_b: {nombre: 'Carcasa del codo (lado opuesto)', tipo: 'impreso', paso: 6,
    desc: 'La otra media carcasa del eje del codo.'},
  codo_tapa: {nombre: 'Tapa lateral del codo', tipo: 'impreso', paso: 6,
    desc: 'Cierra el eje del codo.'},
  antebrazo: {nombre: 'Antebrazo (codo → muñeca)', tipo: 'impreso', paso: 7,
    desc: 'Eslabón del codo a la muñeca: 52 mm y 71 g con el servo de la muñeca.',
    nota: 'Rediseñado: antes medía 104 mm y pesaba 172 g. Al acortarlo, el MG90S del codo ya puede con él.'},
  servo_muneca: {nombre: 'Servo de la muñeca (S4)', tipo: 'servo', paso: 7,
    desc: 'Servo MG90S que gira la pinza sobre su eje.',
    datos: ['Señal: D18', 'Alimentación: 5 V de la UBEC', 'Rango: −90° a 90°']},
  pinza_adaptador: {nombre: 'Adaptador de la muñeca', tipo: 'impreso', paso: 8,
    desc: 'Une el eje del servo de la muñeca con la pinza.'},
  pinza_base: {nombre: 'Base de la pinza', tipo: 'impreso', paso: 8,
    desc: 'Cuerpo de la pinza: lleva el servo y los dos dedos.'},
  servo_pinza: {nombre: 'Servo de la pinza (S5)', tipo: 'servo', paso: 8,
    desc: 'Servo MG90S que abre y cierra los dedos.',
    datos: ['Señal: D17 (TX2)', 'Alimentación: 5 V de la UBEC', 'Rango: 0° (cerrada) a 30°']},
  dedo_a: {nombre: 'Dedo motriz', tipo: 'impreso', paso: 8,
    desc: 'Va montado en el eje del servo de la pinza. Su engranaje mueve el otro dedo.'},
  dedo_b: {nombre: 'Dedo libre', tipo: 'impreso', paso: 8,
    desc: 'Gira sobre un eje M3 y engrana con el dedo motriz, así los dos dedos cierran a la vez.'},
};

export const TIPOS = {
  impreso: 'Pieza impresa en 3D', motor: 'Motor DC con encoder', servo: 'Servo', tornilleria: 'Tornillería',
  rodamiento: 'Rodamiento', electronica: 'Electrónica',
};

// ---------------------------------------------------------------- pasos de montaje
export const PASOS = [
  {titulo: 'La base', texto: 'Se atornilla la carcasa a la placa inferior y se mete el motor de la base en vertical, con el eje hacia arriba. Que el cuerpo del motor no pueda girar dentro de su soporte: si gira, el encoder cuenta mal.'},
  {titulo: 'Rodamiento y torreta', texto: 'El rodamiento de bolas apoya la torreta sobre la base. El plato se fija al eje del motor con un prisionero contra la cara plana del eje.'},
  {titulo: 'Motor del hombro', texto: 'El JGB37 de 20 rpm va atornillado a su soporte con cuatro M3. La brida del eje es el punto débil: prisionero metálico y Loctite, nada de tornillos de plástico.'},
  {titulo: 'Cerrar el hombro', texto: 'Las dos medias carcasas y la tapa lateral encierran el acople. El hombro ya puede girar.'},
  {titulo: 'El brazo', texto: 'El eslabón de 122 mm se monta sobre el eje del hombro. Desde aquí todo lo que se añade pesa sobre el motor del hombro.'},
  {titulo: 'El codo', texto: 'El módulo del codo va en la punta del brazo. En el brazo real el codo lo mueve un servo MG90S (en el CAD aparece la silueta del motor del módulo original).'},
  {titulo: 'Antebrazo y muñeca', texto: 'El antebrazo corto (52 mm) lleva dentro el servo de la muñeca. Acortarlo fue lo que permitió usar un MG90S en el codo.'},
  {titulo: 'La pinza', texto: 'Adaptador en el servo de la muñeca, base de la pinza, servo de la pinza y los dos dedos engranados. El dedo motriz va en el servo y arrastra al libre.'},
  {titulo: 'Electrónica y cables', texto: 'Los cables bajan por el brazo, entran en la base y salen por la ventana hasta la mesa de electrónica. Se enciende con el brazo recto hacia arriba: esa postura es el cero (homing manual).'},
];

// ---------------------------------------------------------------- electrónica (coordenadas del brazo, mm, z arriba)
// caja: centro x,y; tamaño sx,sy,sz; z0 = altura de la cara de abajo
export const COMPONENTES = {
  tablero: {nombre: 'Tablero de la electrónica', c: [475, -20], s: [300, 250, 4], z0: 0, color: 0x2a2f36, sinClick: true},
  proto: {nombre: 'Protoboard', c: [470, -10], s: [170, 56, 9], z0: 4, color: 0xf2f2ee,
    desc: 'Reparte la alimentación. Fila roja de arriba: 5 V (de la UBEC). Fila roja de abajo: 3,3 V (del pin 3V3 de la ESP32). Filas azules: GND, todas unidas.',
    nota: 'Regla de oro: todas las masas unidas (batería, driver, UBEC, ESP32, encoders y servos). Si no, los servos no obedecen.'},
  tb: {nombre: 'Driver TB6612FNG', c: [430, -5], s: [21, 20, 1.6], z0: 21, color: 0xb3261e,
    desc: 'Doble puente H: convierte las señales de 3,3 V de la ESP32 en potencia de 12 V para los dos motores DC. Canal A = base, canal B = hombro.',
    datos: ['VM ← 12 V de la batería', 'VCC ← 3,3 V', 'STBY ← D19 (activa el driver)', 'Un solo TB6612 para los dos motores']},
  esp: {nombre: 'ESP32 DevKit V1', c: [470, 68], s: [52, 28, 1.6], z0: 12, color: 0x1d1f22,
    desc: 'El cerebro. Lee los encoders por interrupción, calcula el PID de base y hombro a 200 Hz, manda el PWM al driver y los pulsos a los servos. Habla con el mando PS4 por Bluetooth y con el dashboard por USB.',
    datos: ['Alimentada por VIN con 5 V de la UBEC', 'Saca 3,3 V para encoders y driver', 'Rangos guardados en su memoria (NVS)']},
  ubec: {nombre: 'UBEC 5 V / 3 A', c: [368, -60], s: [42, 24, 10], z0: 4, color: 0x3060c0,
    desc: 'Convertidor que baja los 12 V de la batería a 5 V para los tres servos y la ESP32.',
    nota: 'Los servos nunca al pin 5V de la ESP32 ni a 3,3 V: siempre a la fila de 5 V de la UBEC.'},
  lipo: {nombre: 'Batería LiPo 3S 1500 mAh', c: [372, -112], s: [72, 34, 24], z0: 4, color: 0xe0b020,
    desc: '11,1 V nominales (12,6 V cargada). Alimenta directamente los motores DC a través del driver. Lleva una alarma de tensión en el conector de balanceo.'},
  sw: {nombre: 'Interruptor XT60 (30 A)', c: [440, -116], s: [30, 16, 14], z0: 4, color: 0xc81e1e,
    desc: 'Corta el positivo de la batería. Todo el robot se enciende y se apaga desde aquí.'},
  p12: {nombre: 'Palanca +12 V', c: [492, -100], s: [22, 18, 12], z0: 4, color: 0xf08a24,
    desc: 'Conector de palanca que reparte el +12 V después del interruptor: al driver (VM) y a la UBEC.'},
  pgnd: {nombre: 'Palanca GND', c: [524, -100], s: [22, 18, 12], z0: 4, color: 0x3a3a3a,
    desc: 'Conector de palanca de la masa común. Todas las masas acaban aquí o en las filas azules.'},
  p5: {nombre: 'Palanca 5 V', c: [556, -100], s: [14, 18, 12], z0: 4, color: 0xf0c040,
    desc: 'Reparte los 5 V de la UBEC hacia la protoboard.'},
};

// pines de los módulos (se calculan en la app a partir de esto)
export const ESP_IZQ = ['EN', 'VP', 'VN', 'D34', 'D35', 'D32', 'D33', 'D25', 'D26', 'D27', 'D14', 'D12', 'D13', 'GND', 'VIN'];
export const ESP_DER = ['D23', 'D22', 'TX0', 'RX0', 'D21', 'D19', 'D18', 'D5', 'TX2', 'RX2', 'D4', 'D2', 'D15', 'GND', '3V3'];
export const TB_CTRL = ['PWMA', 'AIN2', 'AIN1', 'STBY', 'BIN1', 'BIN2', 'PWMB', 'GND'];
export const TB_POT = ['VM', 'VCC', 'GND', 'AO1', 'AO2', 'BO2', 'BO1', 'GND2'];

// ---------------------------------------------------------------- haces de cables que salen del brazo
// ruta: puntos [marco, x, y, z, etapa]; marco = eslabón al que va pegado el cable
const COMUN = [['base', 96, -38, 18, 'Sale por la ventana de la base'], ['base', 128, -41, 12], ['base', 170, -46, 3, 'Va por la mesa hasta la electrónica'], ['base', 260, -48, 3], ['base', 336, -40, 6]];
export const HACES = {
  M1: {nombre: 'Motor de la base (M1)', etiqueta: [0, 0, 40], marcoEtq: 'base', desp: [0, 0], ruta: [
    ['base', 0, 0, 12, 'Sale del encoder del motor de la base'], ['base', 30, -18, 10], ['base', 70, -32, 14], ...COMUN]},
  M2: {nombre: 'Motor del hombro (M2)', etiqueta: [-7, 70, 62], marcoEtq: 'torreta', desp: [3, 0], ruta: [
    ['torreta', -7, 79, 41.7, 'Sale del encoder del motor del hombro'], ['torreta', -7, 86, 26], ['torreta', -4, 62, 6, 'Baja por detrás de la torreta'],
    ['torreta', 0, 16, 0], ['base', 4, 6, 62, 'Entra en la base junto al eje'], ['base', 30, -16, 40], ['base', 70, -32, 22], ...COMUN]},
  S3: {nombre: 'Servo del codo (S3)', etiqueta: [12, -70, 145], marcoEtq: 'brazo', desp: [-3, 0], ruta: [
    ['brazo', 12, -80, 122, 'Sale del servo del codo'], ['brazo', 6, -60, 92], ['brazo', -22, -46, 60, 'Baja por el lado del brazo'], ['brazo', -18, -47, 18],
    ['brazo', 0, -48, 0, 'Cruza el hombro por su eje'], ['torreta', -14, -46, 18], ['torreta', -6, -22, 2],
    ['base', 6, -12, 62, 'Entra en la base junto al eje'], ['base', 34, -22, 40], ['base', 72, -33, 22], ...COMUN]},
  S4: {nombre: 'Servo de la muñeca (S4)', etiqueta: [-10, -10, 75], marcoEtq: 'antebrazo', desp: [0, 3], ruta: [
    ['antebrazo', -16, -6, 45, 'Sale del servo de la muñeca'], ['antebrazo', -34, 10, 24], ['antebrazo', -20, 44, 5],
    ['antebrazo', 0, 47, 0, 'Cruza el codo por su eje'], ['brazo', -30, 44, 100, 'Baja por detrás del brazo'], ['brazo', -45, 6, 70], ['brazo', -30, -40, 30],
    ['brazo', 0, -51, 0, 'Cruza el hombro por su eje'], ['torreta', -16, -49, 18], ['torreta', -8, -24, 2],
    ['base', 8, -14, 62, 'Entra en la base junto al eje'], ['base', 36, -24, 40], ['base', 74, -34, 22], ...COMUN]},
  S5: {nombre: 'Servo de la pinza (S5)', etiqueta: [-30, 0, 70], marcoEtq: 'pinza', desp: [0, -3], ruta: [
    ['pinza', -32, 0, 40, 'Sale del servo de la pinza'], ['pinza', -30, 0, 8], ['antebrazo', -30, 2, 50, 'Pasa la muñeca'], ['antebrazo', -36, 12, 22], ['antebrazo', -22, 46, 3],
    ['antebrazo', 0, 50, 0, 'Cruza el codo por su eje'], ['brazo', -33, 46, 100, 'Baja por detrás del brazo'], ['brazo', -48, 6, 70], ['brazo', -33, -42, 30],
    ['brazo', 0, -54, 0, 'Cruza el hombro por su eje'], ['torreta', -18, -52, 18], ['torreta', -10, -26, 2],
    ['base', 10, -16, 62, 'Entra en la base junto al eje'], ['base', 38, -26, 40], ['base', 76, -35, 22], ...COMUN]},
};

// ---------------------------------------------------------------- cables
// a: destino ('esp:D34', 'tb:AO1', 'riel:5V', 'riel:GND', 'riel:3V3', 'pal:12', 'pal:GND', 'pal:5', 'lipo:+', 'lipo:-', 'sw:in', 'sw:out', 'ubec:in+', ...)
// de (cables de la mesa): origen con la misma notación
export const GRUPOS = {
  M1: 'Motor de la base (M1)', M2: 'Motor del hombro (M2)', S3: 'Servo del codo (S3)', S4: 'Servo de la muñeca (S4)', S5: 'Servo de la pinza (S5)',
  mando: 'ESP32 → driver (señales de mando)', alim: 'Alimentación',
};
const motor = (h, nom, canal, encA, encB) => [
  {id: h + '_rojo', haz: h, color: '#d42a2a', a: 'tb:' + canal + 'O1', tipo: 'potencia', nombre: 'rojo · M+',
    que: `Potencia del motor (12 V troceados por PWM). Va a la salida ${canal}O1 del driver.`},
  {id: h + '_blanco', haz: h, color: '#e8e8e8', a: 'tb:' + canal + 'O2', tipo: 'potencia', nombre: 'blanco · M−',
    que: `El otro polo del motor. Según cuál de los dos lleve tensión, el motor gira en un sentido o en el otro. Va a ${canal}O2.`},
  {id: h + '_negro', haz: h, color: '#202020', a: 'riel:GND', tipo: 'gnd', nombre: 'negro · GND del encoder',
    que: 'Masa del encoder. Va a la fila azul (GND común).'},
  {id: h + '_azul', haz: h, color: '#2f6fe0', a: 'riel:3V3', tipo: 'alim', nombre: 'azul · VCC del encoder',
    que: 'Alimenta el encoder Hall a 3,3 V, para que sus pulsos sean seguros para la ESP32.'},
  {id: h + '_amarillo', haz: h, color: '#f2d22a', a: 'esp:' + encA, tipo: 'encoder', nombre: 'amarillo · encoder A',
    que: `Canal A del encoder → ${encA === 'VP' ? 'D36 (VP)' : encA}. Cada imán que pasa da un pulso: así la ESP32 sabe cuánto ha girado ${nom}.`},
  {id: h + '_verde', haz: h, color: '#2fae4a', a: 'esp:' + encB, tipo: 'encoder', nombre: 'verde · encoder B',
    que: `Canal B del encoder → ${encB === 'VN' ? 'D39 (VN)' : encB}. Va desfasado respecto al A: comparando los dos se sabe el sentido de giro (cuadratura x4).`},
];
const servo = (h, nom, pin, pinTxt) => [
  {id: h + '_naranja', haz: h, color: '#f08a24', a: 'esp:' + pin, tipo: 'senal', nombre: 'naranja · señal',
    que: `Señal del servo → ${pinTxt}. Un pulso cada 20 ms: su anchura (0,5 a 2,5 ms) dice el ángulo de ${nom}.`},
  {id: h + '_rojo', haz: h, color: '#d42a2a', a: 'riel:5V', tipo: 'alim', nombre: 'rojo · 5 V',
    que: 'Alimentación del servo, de la fila de 5 V de la UBEC (nunca de la ESP32).'},
  {id: h + '_marron', haz: h, color: '#6b3d1e', a: 'riel:GND', tipo: 'gnd', nombre: 'marrón · GND',
    que: 'Masa del servo. Tiene que ser común con la de la ESP32 o el servo no obedece.'},
];
const mando = (de, a, que) => ({id: 'm_' + de, haz: 'mando', color: '#3d8bfd', de: 'esp:' + de, a: 'tb:' + a, tipo: 'senal', nombre: `${de} → ${a}`, que});
export const CABLES = [
  ...motor('M1', 'la base', 'A', 'D34', 'D35'),
  ...motor('M2', 'el hombro', 'B', 'VP', 'VN'),
  ...servo('S3', 'el codo', 'D23', 'D23'),
  ...servo('S4', 'la muñeca', 'D18', 'D18'),
  ...servo('S5', 'la pinza', 'TX2', 'D17 (TX2)'),
  mando('D25', 'PWMA', 'Velocidad del motor de la base: PWM a 20 kHz. Cuanto más ancho el pulso, más fuerza.'),
  mando('D26', 'AIN1', 'Sentido del motor de la base (junto con AIN2).'),
  mando('D27', 'AIN2', 'Sentido del motor de la base. AIN1 = AIN2 = alto es freno en corto.'),
  mando('D19', 'STBY', 'Activa el driver. Si está a 0, los dos motores quedan sueltos.'),
  mando('D14', 'PWMB', 'Velocidad del motor del hombro: PWM a 20 kHz.'),
  mando('D13', 'BIN1', 'Sentido del motor del hombro (junto con BIN2).'),
  mando('D4', 'BIN2', 'Sentido del motor del hombro.'),
  {id: 'a_bat_pos', haz: 'alim', color: '#d42a2a', de: 'lipo:+', a: 'sw:in', tipo: 'bat', grueso: true, nombre: 'Batería + → interruptor', que: 'Positivo de la batería (11,1 V) al interruptor XT60.'},
  {id: 'a_sw_p12', haz: 'alim', color: '#d42a2a', de: 'sw:out', a: 'pal:12', tipo: 'bat', grueso: true, nombre: 'Interruptor → palanca +12 V', que: 'Después del interruptor, el +12 V se reparte con un conector de palanca.'},
  {id: 'a_bat_neg', haz: 'alim', color: '#202020', de: 'lipo:-', a: 'pal:GND', tipo: 'gnd', grueso: true, nombre: 'Batería − → palanca GND', que: 'Negativo de la batería: la masa común de todo el robot.'},
  {id: 'a_p12_vm', haz: 'alim', color: '#d42a2a', de: 'pal:12', a: 'tb:VM', tipo: 'bat', nombre: '+12 V → VM del driver', que: 'La tensión de potencia que el driver entrega a los motores.'},
  {id: 'a_p12_ubec', haz: 'alim', color: '#d42a2a', de: 'pal:12', a: 'ubec:in+', tipo: 'bat', nombre: '+12 V → entrada UBEC', que: 'La UBEC toma los 12 V para hacer 5 V.'},
  {id: 'a_gnd_ubec', haz: 'alim', color: '#202020', de: 'pal:GND', a: 'ubec:in-', tipo: 'gnd', nombre: 'GND → entrada UBEC', que: 'Masa de la UBEC.'},
  {id: 'a_ubec_p5', haz: 'alim', color: '#f08a24', de: 'ubec:out+', a: 'pal:5', tipo: 'alim', nombre: 'UBEC 5 V → palanca 5 V', que: 'Salida de 5 V de la UBEC (3 A como mucho).'},
  {id: 'a_p5_riel', haz: 'alim', color: '#f08a24', de: 'pal:5', a: 'riel:5V', tipo: 'alim', nombre: 'Palanca 5 V → fila 5 V', que: 'Lleva los 5 V a la fila roja de arriba de la protoboard, de donde comen los servos.'},
  {id: 'a_ubec_gnd', haz: 'alim', color: '#202020', de: 'ubec:out-', a: 'riel:GND', tipo: 'gnd', nombre: 'UBEC GND → fila GND', que: 'Masa de la salida de la UBEC.'},
  {id: 'a_pgnd_riel', haz: 'alim', color: '#202020', de: 'pal:GND', a: 'riel:GND', tipo: 'gnd', nombre: 'Palanca GND → fila GND', que: 'Une la masa de la batería con las filas azules: todo con la misma referencia.'},
  {id: 'a_esp_vin', haz: 'alim', color: '#f08a24', de: 'riel:5V', a: 'esp:VIN', tipo: 'alim', nombre: 'Fila 5 V → VIN de la ESP32', que: 'La ESP32 se alimenta con los 5 V de la UBEC por su pin VIN.'},
  {id: 'a_esp_gnd', haz: 'alim', color: '#202020', de: 'esp:GND', a: 'riel:GND', tipo: 'gnd', nombre: 'GND de la ESP32 → fila GND', que: 'Masa común de la ESP32.'},
  {id: 'a_esp_3v3', haz: 'alim', color: '#f2d22a', de: 'esp:3V3', a: 'riel:3V3', tipo: 'alim', nombre: '3V3 de la ESP32 → fila 3,3 V', que: 'La ESP32 saca 3,3 V para los encoders y la lógica del driver (fila roja de abajo).'},
  {id: 'a_tb_vcc', haz: 'alim', color: '#f2d22a', de: 'riel:3V3', a: 'tb:VCC', tipo: 'alim', nombre: 'Fila 3,3 V → VCC del driver', que: 'Alimenta la lógica del driver a 3,3 V, la misma tensión que las señales de la ESP32.'},
  {id: 'a_tb_gnd', haz: 'alim', color: '#202020', de: 'tb:GND', a: 'riel:GND', tipo: 'gnd', nombre: 'GND del driver → fila GND', que: 'Masa del driver.'},
];
export const TIPOS_CABLE = {
  potencia: 'Potencia al motor', encoder: 'Encoder', senal: 'Señal de mando', alim: 'Alimentación', gnd: 'Masa (GND)', bat: '12 V de batería',
};
