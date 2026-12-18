// Brazo 5 GDL: 2 motores DC con encoder (BASE y HOMBRO) + 3 servos (CODO, MUNECA, PINZA)
// Placa: "ESP32 Dev Module". Monitor serie a 115200 con "Newline".
//
// CONEXIONES (un solo TB6612):
//   BASE   (motor DC, canal A): PWMA D25, AIN1 D26, AIN2 D27, encoder A D34, B D35
//   HOMBRO (motor DC, canal B): PWMB D14, BIN1 D13, BIN2 D4,  encoder A D36 (VP), B D39 (VN)
//   STBY del TB6612: D19
//   CODO   servo (MG996R o similar): senal D23
//   MUNECA servo MG90S:             senal D18
//   PINZA  servo MG90S:             senal D17
//
// ORDENES (escribe y pulsa Enter). Articulaciones: b=base, h=hombro (DC); c=codo, m=muneca, pz=pinza (servos)
//   z            los motores DC toman su posicion actual como 0 grados y empiezan a sujetar
//   b 90         base a 90 grados            h 45     hombro a 45 grados
//   c 30         codo a 30 grados            m -20    muneca a -20 grados      pz 40   pinza a 40 grados
//   casa         todo a 0 (DC a 0, servos a su posicion de reposo)
//   e b 90       prueba de escalon de la base: curva CSV 3 s (tambien e h 30)
//   kp b 13.3    ganancias por motor: kp, ki, kd, f (rozamiento), ff (gravedad), vmax, k (cuentas/vuelta)
//   cal h 90     calibrar cuentas/vuelta: suelta el motor, mueve A MANO exactamente 90 grados y escribe ok
//   vs 60        velocidad maxima de los servos (grados/s)
//   n            cuentas de los encoders y saltos invalidos (ruido)
//   ?            ver estado
//   jog b 60     mover a mano (PWM con signo, se para solo a los 0,4 s)   cero b   esta posicion es 0
//   pos b 180    la posicion actual son 180 grados      encinv b 1   invertir el signo del encoder
//   MODO POR TIEMPO (sin encoder): modo b t | modo b e, vt b 50 (velocidad), tcero b, tcal b 180,
//                tajusta b 0 (corrige: en realidad esta en 0), tms b neg pos (ms/grado)
//   inv b        invierte el sentido de giro de un motor DC (si se embala); se pierde al reiniciar
//   lim b -90 120  limites de una articulacion (b, h, c, m, pz); "lim" solo los muestra
//   st           una linea de estado para el dashboard (S,angulos reales,objetivos,sujetando)
//   p            PARAR: motores DC sueltos (OJO: el hombro puede caer por su peso)

// ------------------------------------------------------------------ motores DC
// (los struct van arriba del todo: el IDE de Arduino crea prototipos de las funciones antes de la primera funcion)
struct ServoArt {
  const char* nombre;
  int pin;
  float minimo, maximo;   // grados permitidos de la articulacion
  float reposo;           // posicion de "casa"
  float centroUs;         // microsegundos para 0 grados de la articulacion (ajustable con "o")
  float usPorGrado;       // ~11,1 us/grado (2000 us para 180 grados)
  float actual, objetivo;
};

struct MotorDC {
  const char* nombre;
  int pinPWM, pin1, pin2, encA, encB;
  float Kp, Ki, Kd, F, FF;    // FF: PWM extra contra la gravedad (x sin del angulo)
  int VMAX;
  long CPR;
  float limite;               // grados, el objetivo nunca pasa de +-limite
  volatile long cuentas;
  volatile uint8_t estado;
  volatile uint32_t invalidos;
  long cero;
  float objetivo, integral, angAnt, velF;
  bool activo;
  int pwm;
  unsigned long atascadoDesde;
  float limMin, limMax;       // limites activos (por defecto -limite..+limite; se cambian con "lim")
  unsigned long alRevesDesde;
  bool invertido;             // "inv b": invierte el sentido del motor sin recablear
  bool encInv;                // "encinv b 1": invierte el signo del encoder
  unsigned long jogHasta;     // movimiento manual ("jog"): se para solo si no llegan mas ordenes
  unsigned long movDesde; float movPlazo;   // tiempo maximo para llegar al objetivo
  // ---- MODO POR TIEMPO (sin encoder ni PID): la posicion se estima con el tiempo que el motor
  //      lleva girando a una velocidad fija (pwmT). Se aprende con tcero / tcal y se corrige con tajusta.
  bool modoT;
  int pwmT;                   // PWM fijo del modo tiempo (el mismo al aprender y al mover)
  float msGrado[2];           // milisegundos por grado: [0] sentido negativo, [1] sentido positivo
  float posEst;               // posicion estimada (grados)
  float tAcumMs;              // tiempo de giro acumulado con signo desde tcero (para aprender)
  int8_t jogDir;              // sentido del jog en curso (-1, 0, 1)
  bool tMov; int8_t tDir; float tObj, tInicio;   // movimiento automatico en curso
  int8_t ultDir; float ultInicio, ultFin;        // ultimo movimiento automatico (para tajusta)
};

//                 nombre    PWM  IN1 IN2 A   B    Kp     Ki    Kd     F   FF  VMAX  CPR    limite
MotorDC base   = {"base",    25,  26, 27, 34, 35,  13.31, 0.53, 0.341, 24, 0,  120,  11880, 185};
MotorDC hombro = {"hombro",  14,  13,  4, 36, 39,   6.0,  0.0,  0.10,  30, 0,  120,  22000, 100};
// El hombro es el motor de 20 rpm: CPR y ganancias son PROVISIONALES. Calibra con "cal h 90"
// y luego identificalo como hicimos con la base.

const int STBY = 19;
const float DT = 0.005;          // bucle a 200 Hz
const float ZONA_MUERTA = 0.5;   // grados

const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
void IRAM_ATTR leerEnc(MotorDC& m) {
  uint8_t s = (digitalRead(m.encA) << 1) | digitalRead(m.encB);
  uint8_t i = (m.estado << 2) | s;
  if (i == 3 || i == 6 || i == 9 || i == 12) m.invalidos++;
  m.cuentas += m.encInv ? -TABLA[i] : TABLA[i];
  m.estado = s;
}
void IRAM_ATTR isrBase() { leerEnc(base); }
void IRAM_ATTR isrHombro() { leerEnc(hombro); }

long leer(MotorDC& m) { noInterrupts(); long c = m.cuentas; interrupts(); return c; }
float angulo(MotorDC& m) { return m.modoT ? m.posEst : (leer(m) - m.cero) * 360.0f / m.CPR; }

void salida(MotorDC& m, int v) {
  if (m.invertido) v = -v;
  v = constrain(v, -255, 255);
  if (v == 0) { digitalWrite(m.pin1, HIGH); digitalWrite(m.pin2, HIGH); ledcWrite(m.pinPWM, 255); }  // freno
  else { digitalWrite(m.pin1, v > 0); digitalWrite(m.pin2, v < 0); ledcWrite(m.pinPWM, abs(v)); }
  m.pwm = v;
}
void soltar(MotorDC& m) {
  m.tMov = false; m.jogDir = 0;
  m.activo = false; ledcWrite(m.pinPWM, 0); digitalWrite(m.pin1, LOW); digitalWrite(m.pin2, LOW); m.pwm = 0;
}

float gravedad(MotorDC& m);   // definida mas abajo (necesita el angulo del codo)

void pasoPID(MotorDC& m) {
  float ang = angulo(m);
  float vel = (ang - m.angAnt) / DT;
  m.angAnt = ang;
  m.velF = 0.8f * m.velF + 0.2f * vel;
  float e = m.objetivo - ang;
  float ff = gravedad(m);
  float u = m.Kp * e - m.Kd * m.velF + ff;
  float uI = u + m.Ki * m.integral;
  if (fabs(uI) < m.VMAX || (uI > 0) != (e > 0)) {
    m.integral += e * DT;
    float lim = m.VMAX / max(m.Ki, 0.001f);
    m.integral = constrain(m.integral, -lim, lim);
  }
  u = m.Kp * e + m.Ki * m.integral - m.Kd * m.velF + ff;

  int s;
  if (fabs(e) < ZONA_MUERTA && fabs(m.velF) < 5 && fabs(ff) < 1) s = 0;   // llegado: freno
  else {
    s = (int)u;
    if (s != 0 && abs(s) < m.F) s = (s > 0) ? m.F : -m.F;
    s = constrain(s, -m.VMAX, m.VMAX);
  }
  salida(m, s);

  // Proteccion: si empuja al maximo, lejos del objetivo y no se mueve durante 1,5 s -> se suelta
  if (abs(s) >= m.VMAX && fabs(e) > 10 && fabs(m.velF) < 2) {
    if (!m.atascadoDesde) m.atascadoDesde = millis();
    else if (millis() - m.atascadoDesde > 1500) {
      soltar(m);
      Serial.printf("!! %s ATASCADO: motor soltado. Revisa y vuelve a mandarlo (z o una posicion).\n", m.nombre);
    }
  } else m.atascadoDesde = 0;

  // Proteccion: empuja hacia un lado y el encoder dice que va hacia el otro durante 0,4 s
  // -> encoder o motor cableado al reves: se embala y da vueltas sin parar.
  if (abs(s) >= m.F && fabs(m.velF) > 30 && (m.velF > 0) != (s > 0)) {
    if (!m.alRevesDesde) m.alRevesDesde = millis();
    else if (millis() - m.alRevesDesde > 400) {
      soltar(m);
      Serial.printf("!! %s SENTIDO INVERTIDO: el motor gira al reves de lo que mide el encoder. Motor soltado.\n"
                    "   Solucion: intercambia amarillo y verde de ese motor, o escribe inv %c y luego z.\n", m.nombre, m.nombre[0]);
    }
  } else m.alRevesDesde = 0;

  // Proteccion: no llega al objetivo en el plazo -> encoder perdiendo cuentas o CPR mal: se suelta
  if (fabs(e) > 5 && m.movDesde && millis() - m.movDesde > m.movPlazo) {
    m.movDesde = 0; soltar(m);
    Serial.printf("!! %s NO LLEGA a %.0f grados en %.1f s (va por %.0f): motor soltado.\n"
                  "   Casi seguro que el encoder pierde cuentas o el CPR esta mal. Revisa el encoder y vuelve a sincronizar.\n",
                  m.nombre, m.objetivo, m.movPlazo / 1000, ang);
    return;
  }
  if (fabs(e) <= 5) m.movDesde = 0;

  // Proteccion: muy fuera de sus limites -> se suelta
  if (ang < m.limMin - 25 || ang > m.limMax + 25) {
    soltar(m);
    Serial.printf("!! %s FUERA DE RANGO (%.0f grados): motor soltado. Ponlo en su marca y haz z.\n", m.nombre, ang);
  }
}

void irTiempo(MotorDC& m, float a) {
  if (m.msGrado[0] <= 0 || m.msGrado[1] <= 0) { Serial.printf("%s: modo tiempo sin aprender (tcero y tcal)\n", m.nombre); return; }
  m.objetivo = constrain(a, m.limMin, m.limMax);
  float d = m.objetivo - m.posEst;
  m.jogHasta = 0; m.jogDir = 0;
  if (fabs(d) < 0.3f) { m.tMov = false; salida(m, 0); return; }
  m.tDir = d > 0 ? 1 : -1; m.tObj = m.objetivo; m.tInicio = m.posEst; m.tMov = true;
  m.ultDir = m.tDir; m.ultInicio = m.posEst; m.ultFin = m.tObj;
  salida(m, m.tDir * m.pwmT);
}

// Avance del modo tiempo, cada paso de control
void pasoTiempo(MotorDC& m) {
  float dtms = DT * 1000.0f;
  if (m.jogDir) {
    m.tAcumMs += m.jogDir * dtms;
    float r = m.msGrado[m.jogDir > 0 ? 1 : 0];
    if (r > 0) m.posEst += m.jogDir * dtms / r;
  }
  if (m.tMov) {
    m.posEst += m.tDir * dtms / m.msGrado[m.tDir > 0 ? 1 : 0];
    if ((m.tDir > 0 && m.posEst >= m.tObj) || (m.tDir < 0 && m.posEst <= m.tObj)) {
      salida(m, 0); m.tMov = false; m.posEst = m.tObj;
    }
  }
}

void ir(MotorDC& m, float a) {
  if (m.modoT) { irTiempo(m, a); return; }
  float antes = m.activo ? m.objetivo : angulo(m);
  m.objetivo = constrain(a, m.limMin, m.limMax);
  // plazo: a 30 grados/s como minimo, +2 s. Si no llega, el encoder esta perdiendo cuentas.
  m.movDesde = millis(); m.movPlazo = fabs(m.objetivo - antes) / 30.0f * 1000 + 2000;
  m.integral = 0;
  if (!m.activo) { m.angAnt = angulo(m); m.velF = 0; }
  m.activo = true;
}

// ------------------------------------------------------------------ servos
ServoArt codo   = {"codo",   23, -90, 90, 0, 1500, 11.11, 0, 0};
ServoArt muneca = {"muneca", 18, -90, 90, 0, 1500, 11.11, 0, 0};
ServoArt pinza  = {"pinza",  17,   0, 90, 0, 1500, 11.11, 0, 0};
float velServos = 60;   // grados/s (movimiento suave)

void escribirServo(ServoArt& s) {
  float us = s.centroUs + s.actual * s.usPorGrado;
  us = constrain(us, 500, 2500);
  ledcWrite(s.pin, (uint32_t)(us / 20000.0f * 16383));   // 50 Hz, 14 bits
}
void pasoServo(ServoArt& s) {
  float paso = velServos * DT;
  float d = s.objetivo - s.actual;
  if (fabs(d) <= paso) s.actual = s.objetivo; else s.actual += (d > 0 ? paso : -paso);
  escribirServo(s);
}
void irServo(ServoArt& s, float a) { s.objetivo = constrain(a, s.minimo, s.maximo); }

// Gravedad: con 0 = brazo vertical, el par en el hombro va con sin(hombro) y sin(hombro+codo).
float gravedad(MotorDC& m) {
  if (&m != &hombro || m.FF == 0) return 0;
  float h = radians(angulo(hombro));
  float c = radians(codo.actual);
  return m.FF * (0.8f * sin(h) + 0.2f * sin(h + c));   // reparto aproximado del gemelo
}

// ------------------------------------------------------------------ utilidades
unsigned long proximo = 0;
void esperarPaso() { while ((long)(micros() - proximo) < 0) {} proximo += (unsigned long)(DT * 1e6); }

void pasoTodo() {
  if (base.activo && !base.modoT) pasoPID(base);         // en modo tiempo no hay PID
  if (hombro.activo && !hombro.modoT) pasoPID(hombro);
  MotorDC* ms[] = {&base, &hombro};
  for (MotorDC* m : ms) {  // fin del movimiento manual si dejan de llegar ordenes "jog"
    if (m->jogHasta && (long)(millis() - m->jogHasta) > 0) { m->jogHasta = 0; m->jogDir = 0; salida(*m, 0); }
    if (m->modoT) pasoTiempo(*m);
  }
  pasoServo(codo); pasoServo(muneca); pasoServo(pinza);
}

void escalon(MotorDC& m, float a) {
  Serial.println("objetivo,angulo,pwm");
  ir(m, a);
  for (int i = 0; i < 600; i++) {
    esperarPaso(); pasoTodo();
    if (i % 2 == 0) Serial.printf("%.1f,%.2f,%d\n", m.objetivo, angulo(m), m.pwm);
  }
  Serial.printf("# final: %.2f grados (error %.2f)\n", angulo(m), m.objetivo - angulo(m));
}

void mostrar() {
  MotorDC* ms[] = {&base, &hombro};
  for (MotorDC* m : ms)
    Serial.printf("%-6s Kp=%.2f Ki=%.2f Kd=%.3f F=%.0f FF=%.0f VMAX=%d CPR=%ld | obj=%.1f ang=%.2f pwm=%d %s\n",
                  m->nombre, m->Kp, m->Ki, m->Kd, m->F, m->FF, m->VMAX, m->CPR, m->objetivo, angulo(*m), m->pwm,
                  m->activo ? "(sujetando)" : "(suelto)");
  ServoArt* ss[] = {&codo, &muneca, &pinza};
  for (ServoArt* s : ss)
    Serial.printf("%-6s servo obj=%.1f actual=%.1f (limites %.0f..%.0f, centro %.0f us)\n",
                  s->nombre, s->objetivo, s->actual, s->minimo, s->maximo, s->centroUs);
  Serial.printf("velocidad servos %.0f grados/s\n", velServos);
}

MotorDC* motorDe(const String& x) { if (x == "b") return &base; if (x == "h") return &hombro; return nullptr; }
ServoArt* servoDe(const String& x) { if (x == "c") return &codo; if (x == "m") return &muneca; if (x == "pz") return &pinza; return nullptr; }

MotorDC* calMotor = nullptr; long calInicio = 0; float calGrados = 0;

// ------------------------------------------------------------------ setup / loop
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  pinMode(STBY, OUTPUT); digitalWrite(STBY, HIGH);
  MotorDC* ms[] = {&base, &hombro};
  for (MotorDC* m : ms) {
    pinMode(m->pin1, OUTPUT); pinMode(m->pin2, OUTPUT);
    ledcAttach(m->pinPWM, 20000, 8);
    pinMode(m->encA, INPUT); pinMode(m->encB, INPUT);
    m->estado = (digitalRead(m->encA) << 1) | digitalRead(m->encB);
    soltar(*m);
    m->limMin = -m->limite; m->limMax = m->limite;
  }
  attachInterrupt(digitalPinToInterrupt(base.encA), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(base.encB), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encA), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encB), isrHombro, CHANGE);
  ServoArt* ss[] = {&codo, &muneca, &pinza};
  for (ServoArt* s : ss) { ledcAttach(s->pin, 50, 14); s->actual = s->objetivo = s->reposo; escribirServo(*s); }
  proximo = micros();
  Serial.println("Brazo listo (2 DC + 3 servos). Motores DC sueltos. Pon base y hombro en su marca y escribe z.");
  mostrar();
}

void orden(String s) {
  s.trim();
  if (s.length() == 0) return;
  String t[4]; int n = 0;
  while (s.length() && n < 4) { int sp = s.indexOf(' '); if (sp < 0) { t[n++] = s; s = ""; } else { t[n++] = s.substring(0, sp); s = s.substring(sp + 1); s.trim(); } }
  String cmd = t[0];

  // ---- ordenes para la sincronizacion (asistente del dashboard)
  if (cmd == "jog" && n >= 3 && motorDe(t[1])) {   // jog b 60: mover a mano en lazo abierto (PWM con signo) ~0,4 s
    MotorDC* m = motorDe(t[1]); int v = t[2].toInt();
    m->activo = false; m->integral = 0; m->tMov = false;
    v = constrain(v, -m->VMAX, m->VMAX);
    if (m->modoT && v) v = (v > 0 ? 1 : -1) * m->pwmT;   // en modo tiempo, siempre a la velocidad aprendida
    salida(*m, v); m->jogHasta = v ? millis() + 400 : 0; m->jogDir = v > 0 ? 1 : (v < 0 ? -1 : 0);
    return;
  }
  // ---- modo por tiempo
  if (cmd == "modo" && n >= 3 && motorDe(t[1])) {    // modo b t  (tiempo)  /  modo b e  (encoder + PID)
    MotorDC* m = motorDe(t[1]); soltar(*m); salida(*m, 0);
    m->modoT = (t[2] == "t");
    if (m->modoT) { m->posEst = 0; if (m->pwmT <= 0) m->pwmT = 50; }
    else m->cero = leer(*m);
    Serial.printf("%s: modo %s\n", m->nombre, m->modoT ? "TIEMPO (sin encoder)" : "ENCODER + PID");
    return;
  }
  if (cmd == "vt" && n >= 3 && motorDe(t[1])) {      // vt b 50: velocidad (PWM) del modo tiempo
    MotorDC* m = motorDe(t[1]); m->pwmT = constrain(t[2].toInt(), 20, m->VMAX);
    Serial.printf("%s: velocidad modo tiempo = %d\n", m->nombre, m->pwmT);
    return;
  }
  if (cmd == "tcero" && n >= 2 && motorDe(t[1])) {   // tcero b: aqui es 0 (empieza a medir el tiempo de giro)
    MotorDC* m = motorDe(t[1]); m->jogHasta = 0; m->jogDir = 0; m->tMov = false; salida(*m, 0);
    m->posEst = 0; m->tAcumMs = 0; m->objetivo = 0;
    Serial.printf("%s: cero (modo tiempo)\n", m->nombre);
    return;
  }
  if (cmd == "tcal" && n >= 3 && motorDe(t[1])) {    // tcal b 180: aqui son 180 -> aprende ms por grado
    MotorDC* m = motorDe(t[1]); float a = t[2].toFloat();
    if (fabs(m->tAcumMs) < 200 || fabs(a) < 5) { Serial.println("tcal: casi no se ha movido desde tcero"); return; }
    float r = fabs(m->tAcumMs) / fabs(a);
    m->msGrado[0] = m->msGrado[1] = r; m->posEst = a; m->objetivo = a;
    Serial.printf("%s: aprendido %.0f ms en %.0f grados -> %.2f ms/grado\n", m->nombre, fabs(m->tAcumMs), a, r);
    return;
  }
  if (cmd == "tms" && n >= 4 && motorDe(t[1])) {     // tms b 12.3 11.8: ms/grado (negativo, positivo), para restaurar
    MotorDC* m = motorDe(t[1]); m->msGrado[0] = t[2].toFloat(); m->msGrado[1] = t[3].toFloat();
    return;
  }
  if (cmd == "tajusta" && n >= 3 && motorDe(t[1])) { // tajusta b 0: en realidad esta en 0 -> corrige el ultimo sentido
    MotorDC* m = motorDe(t[1]); float real = t[2].toFloat();
    // donde acabo de verdad el movimiento = posicion real - lo que se ha movido despues a mano (jog)
    float finReal = real - (m->posEst - m->ultFin);
    float est = m->ultFin - m->ultInicio, act = finReal - m->ultInicio;   // lo que creia haber girado / lo que giro
    if (m->ultDir && fabs(est) > 5 && fabs(act) > 5 && (est > 0) == (act > 0)) {
      int i = m->ultDir > 0 ? 1 : 0;
      m->msGrado[i] *= est / act;
      Serial.printf("%s: corregido sentido %s -> %.2f ms/grado\n", m->nombre, i ? "positivo" : "negativo", m->msGrado[i]);
    } else Serial.printf("%s: posicion puesta a %.1f (sin corregir la velocidad)\n", m->nombre, real);
    m->posEst = real; m->objetivo = real; m->ultDir = 0;
    return;
  }
  if (cmd == "cero" && n >= 2 && motorDe(t[1])) {  // cero b: esta posicion es 0 (el motor queda frenado, sin PID)
    MotorDC* m = motorDe(t[1]); m->activo = false; m->jogHasta = 0; m->jogDir = 0; m->tMov = false; salida(*m, 0);
    m->cero = leer(*m); m->objetivo = 0; m->posEst = 0; m->tAcumMs = 0;
    Serial.printf("%s: cero fijado (motor frenado)\n", m->nombre);
    return;
  }
  if (cmd == "pos" && n >= 3 && motorDe(t[1])) {   // pos b 180: la posicion actual son 180 grados
    MotorDC* m = motorDe(t[1]); float a = t[2].toFloat();
    if (m->modoT) m->posEst = a;
    m->cero = leer(*m) - lround(a * m->CPR / 360.0f); m->objetivo = a; m->angAnt = a;
    Serial.printf("%s: posicion actual = %.1f grados\n", m->nombre, a);
    return;
  }
  if (cmd == "encinv" && n >= 3 && motorDe(t[1])) {
    MotorDC* m = motorDe(t[1]); m->encInv = t[2].toInt() != 0;
    Serial.printf("%s: encoder %s\n", m->nombre, m->encInv ? "invertido" : "normal");
    return;
  }
  if (cmd == "inv" && n >= 2 && motorDe(t[1])) {
    MotorDC* m = motorDe(t[1]); soltar(*m); m->invertido = (n >= 3) ? (t[2].toInt() != 0) : !m->invertido;
    Serial.printf("%s: sentido %s. Motor suelto: ponlo en su marca y haz z. (Para dejarlo fijo, cambia los cables rojo/blanco.)\n",
                  m->nombre, m->invertido ? "INVERTIDO" : "normal");
    return;
  }
  if (cmd == "lim") {   // lim b -90 120  -> limites de una articulacion; "lim" solo los muestra
    if (n >= 4) {
      float lo = t[2].toFloat(), hi = t[3].toFloat();
      if (lo >= hi) { Serial.println("lim: el minimo tiene que ser menor que el maximo"); return; }
      if (MotorDC* m = motorDe(t[1])) {
        m->limMin = max(lo, -m->limite); m->limMax = min(hi, m->limite);
        if (m->objetivo < m->limMin || m->objetivo > m->limMax) ir(*m, m->objetivo);
      } else if (ServoArt* sv = servoDe(t[1])) {
        sv->minimo = max(lo, -90.0f); sv->maximo = min(hi, 90.0f);
        irServo(*sv, sv->objetivo);
      } else { Serial.println("lim: articulacion desconocida (b, h, c, m, pz)"); return; }
    }
    Serial.printf("L,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f\n", base.limMin, base.limMax, hombro.limMin, hombro.limMax,
                  codo.minimo, codo.maximo, muneca.minimo, muneca.maximo, pinza.minimo, pinza.maximo);
    return;
  }
  if (cmd == "st") {   // estado compacto para el dashboard: S,real x5,objetivo x5,sujetando base,hombro
    Serial.printf("S,%.2f,%.2f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%d,%d,%ld,%ld,%ld,%ld,%d,%d,%d,%d,%d,%d,%.2f,%.2f,%.2f,%.2f,%d,%d\n",
      angulo(base), angulo(hombro), codo.actual, muneca.actual, pinza.actual,
      base.objetivo, hombro.objetivo, codo.objetivo, muneca.objetivo, pinza.objetivo, base.activo, hombro.activo,
      leer(base) - base.cero, leer(hombro) - hombro.cero, base.CPR, hombro.CPR,
      base.invertido, base.encInv, hombro.invertido, hombro.encInv,
      base.modoT, hombro.modoT, base.msGrado[0], base.msGrado[1], hombro.msGrado[0], hombro.msGrado[1],
      (base.modoT && (base.tMov || base.jogDir)) || base.activo, (hombro.modoT && (hombro.tMov || hombro.jogDir)) || hombro.activo);
    return;
  }
  if (cmd == "p") { soltar(base); soltar(hombro); Serial.println("Motores DC sueltos."); return; }
  if (cmd == "z") {
    MotorDC* ms[] = {&base, &hombro};
    for (MotorDC* m : ms) { m->cero = leer(*m); m->objetivo = 0; m->angAnt = 0; m->velF = 0; m->integral = 0; m->activo = true; m->posEst = 0; m->tAcumMs = 0; m->tMov = false; }
    Serial.println("Cero fijado en base y hombro. Sujetando.");
  }
  else if (cmd == "casa") { ir(base, 0); ir(hombro, 0); irServo(codo, codo.reposo); irServo(muneca, muneca.reposo); irServo(pinza, pinza.reposo); Serial.println("A casa."); }
  else if (motorDe(cmd) && n >= 2) { MotorDC* m = motorDe(cmd); ir(*m, t[1].toFloat()); Serial.printf("%s -> %.1f\n", m->nombre, m->objetivo); return; }
  else if (servoDe(cmd) && n >= 2) { ServoArt* sv = servoDe(cmd); irServo(*sv, t[1].toFloat()); Serial.printf("%s -> %.1f\n", sv->nombre, sv->objetivo); return; }
  else if (cmd == "e" && n >= 3 && motorDe(t[1])) { escalon(*motorDe(t[1]), t[2].toFloat()); return; }
  else if (cmd == "cal" && n >= 3 && motorDe(t[1])) {
    calMotor = motorDe(t[1]); soltar(*calMotor); calInicio = leer(*calMotor); calGrados = t[2].toFloat();
    Serial.printf("Calibrando %s: mueve la articulacion A MANO exactamente %.0f grados y escribe ok\n", calMotor->nombre, calGrados);
    return;
  }
  else if (cmd == "ok" && calMotor) {
    long d = labs(leer(*calMotor) - calInicio);
    if (d < 50) { Serial.println("Casi no se ha movido. Repite la calibracion."); calMotor = nullptr; return; }
    calMotor->CPR = lround(d * 360.0 / calGrados);
    Serial.printf("%s: %ld cuentas en %.0f grados -> CPR = %ld. Haz z de nuevo.\n", calMotor->nombre, d, calGrados, calMotor->CPR);
    calMotor = nullptr;
  }
  else if (cmd == "vs" && n >= 2) velServos = constrain(t[1].toFloat(), 5, 400);
  else if (cmd == "o" && n >= 3 && servoDe(t[1])) servoDe(t[1])->centroUs = t[2].toFloat();   // ajustar el 0 de un servo
  else if (cmd == "n") {
    Serial.printf("base: cuentas=%ld invalidos=%lu | hombro: cuentas=%ld invalidos=%lu\n",
                  leer(base) - base.cero, (unsigned long)base.invalidos, leer(hombro) - hombro.cero, (unsigned long)hombro.invalidos);
    return;
  }
  else if (n >= 3 && motorDe(t[1])) {
    MotorDC* m = motorDe(t[1]); float v = t[2].toFloat();
    if (cmd == "kp") m->Kp = v;
    else if (cmd == "ki") { m->Ki = v; m->integral = 0; }
    else if (cmd == "kd") m->Kd = v;
    else if (cmd == "f") m->F = v;
    else if (cmd == "ff") m->FF = v;
    else if (cmd == "vmax") m->VMAX = constrain((int)v, 0, 255);
    else if (cmd == "k") m->CPR = labs((long)v);
    else { Serial.println("No entiendo la orden. Escribe ? para ver el estado."); return; }
  }
  else if (cmd != "?") { Serial.println("No entiendo la orden. Escribe ? para ver el estado."); return; }
  mostrar();
}

void loop() {
  esperarPaso();
  pasoTodo();
  if (Serial.available()) orden(Serial.readStringUntil('\n'));
}
