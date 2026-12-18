// Brazo 5 GDL: 3 motores DC con encoder (BASE, HOMBRO y CODO) + 2 servos (MUNECA y PINZA)
// Placa: "ESP32 Dev Module". Monitor serie a 115200 con "Newline".
//
// CONEXIONES (dos TB6612):
//   BASE   (TB6612 #1 canal A): PWMA D25, AIN1 D26, AIN2 D27, encoder A D34, B D35
//   HOMBRO (TB6612 #1 canal B): PWMB D14, BIN1 D13, BIN2 D4,  encoder A D36 (VP), B D39 (VN)
//   CODO   (TB6612 #2 canal A): PWMA D23, AIN1 D22, AIN2 D21, encoder A D32, B D33
//   STBY de los dos TB6612: D19
//   MUNECA servo MG90S: senal D18
//   PINZA  servo MG90S: senal D17
//
// ORDENES (escribe y pulsa Enter). Articulaciones: b=base, h=hombro, c=codo (DC); m=muneca, pz=pinza (servos)
//   z            los motores DC toman su posicion actual como 0 grados y empiezan a sujetar
//   b 90         base a 90 grados     h 45   hombro a 45 grados     c 30   codo a 30 grados
//   m -20        muneca a -20 grados  pz 40  pinza a 40 grados
//   casa         todo a 0 (DC a 0, servos a su posicion de reposo)
//   e b 90       prueba de escalon de la base: curva CSV 3 s (tambien e h 30, e c 30)
//   kp b 13.3    ganancias por motor: kp, ki, kd, f (rozamiento), ff (gravedad), vmax, k (cuentas/vuelta)
//   cal h 90     calibrar cuentas/vuelta (tambien cal c 90): suelta el motor, mueve A MANO exactamente 90 grados y escribe ok
//   vs 60        velocidad maxima de los servos (grados/s)
//   n            cuentas de los encoders y saltos invalidos (ruido)
//   ?            ver estado
//   p            PARAR: motores DC sueltos (OJO: hombro y codo pueden caer por su peso)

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
};

//                 nombre    PWM  IN1 IN2 A   B    Kp     Ki    Kd     F   FF  VMAX  CPR    limite
MotorDC base   = {"base",    25,  26, 27, 34, 35,  13.31, 0.53, 0.341, 24, 0,  120,  11880, 170};
MotorDC hombro = {"hombro",  14,  13,  4, 36, 39,   6.0,  0.0,  0.10,  30, 0,  120,  22000, 100};
MotorDC codo   = {"codo",    23,  22, 21, 32, 33,   6.0,  0.0,  0.10,  30, 0,  120,  22000, 130};
// Hombro y codo son motores de 20 rpm: CPR y ganancias son PROVISIONALES. Calibra con
// "cal h 90" / "cal c 90" y luego identificalos como hicimos con la base.

const int STBY = 19;
const float DT = 0.005;          // bucle a 200 Hz
const float ZONA_MUERTA = 0.5;   // grados

const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
void IRAM_ATTR leerEnc(MotorDC& m) {
  uint8_t s = (digitalRead(m.encA) << 1) | digitalRead(m.encB);
  uint8_t i = (m.estado << 2) | s;
  if (i == 3 || i == 6 || i == 9 || i == 12) m.invalidos++;
  m.cuentas += TABLA[i];
  m.estado = s;
}
void IRAM_ATTR isrBase() { leerEnc(base); }
void IRAM_ATTR isrHombro() { leerEnc(hombro); }
void IRAM_ATTR isrCodo() { leerEnc(codo); }

long leer(MotorDC& m) { noInterrupts(); long c = m.cuentas; interrupts(); return c; }
float angulo(MotorDC& m) { return (leer(m) - m.cero) * 360.0f / m.CPR; }

void salida(MotorDC& m, int v) {
  v = constrain(v, -255, 255);
  if (v == 0) { digitalWrite(m.pin1, HIGH); digitalWrite(m.pin2, HIGH); ledcWrite(m.pinPWM, 255); }  // freno
  else { digitalWrite(m.pin1, v > 0); digitalWrite(m.pin2, v < 0); ledcWrite(m.pinPWM, abs(v)); }
  m.pwm = v;
}
void soltar(MotorDC& m) {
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
}

void ir(MotorDC& m, float a) {
  m.objetivo = constrain(a, -m.limite, m.limite);
  m.integral = 0;
  if (!m.activo) { m.angAnt = angulo(m); m.velF = 0; }
  m.activo = true;
}

// ------------------------------------------------------------------ servos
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

// Gravedad: con 0 = brazo vertical, el par en el hombro va con sin(hombro) y sin(hombro+codo),
// y el del codo con sin(hombro+codo). FF es el PWM necesario con el tramo horizontal.
float gravedad(MotorDC& m) {
  if (m.FF == 0 || (&m != &hombro && &m != &codo)) return 0;
  float h = radians(angulo(hombro));
  float c = radians(angulo(codo));
  if (&m == &hombro) return m.FF * (0.8f * sin(h) + 0.2f * sin(h + c));   // reparto aproximado del gemelo
  return m.FF * sin(h + c);
}

// ------------------------------------------------------------------ utilidades
unsigned long proximo = 0;
void esperarPaso() { while ((long)(micros() - proximo) < 0) {} proximo += (unsigned long)(DT * 1e6); }

void pasoTodo() {
  if (base.activo) pasoPID(base);
  if (hombro.activo) pasoPID(hombro);
  if (codo.activo) pasoPID(codo);
  pasoServo(muneca); pasoServo(pinza);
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
  MotorDC* ms[] = {&base, &hombro, &codo};
  for (MotorDC* m : ms)
    Serial.printf("%-6s Kp=%.2f Ki=%.2f Kd=%.3f F=%.0f FF=%.0f VMAX=%d CPR=%ld | obj=%.1f ang=%.2f pwm=%d %s\n",
                  m->nombre, m->Kp, m->Ki, m->Kd, m->F, m->FF, m->VMAX, m->CPR, m->objetivo, angulo(*m), m->pwm,
                  m->activo ? "(sujetando)" : "(suelto)");
  ServoArt* ss[] = {&muneca, &pinza};
  for (ServoArt* s : ss)
    Serial.printf("%-6s servo obj=%.1f actual=%.1f (limites %.0f..%.0f, centro %.0f us)\n",
                  s->nombre, s->objetivo, s->actual, s->minimo, s->maximo, s->centroUs);
  Serial.printf("velocidad servos %.0f grados/s\n", velServos);
}

MotorDC* motorDe(const String& x) { if (x == "b") return &base; if (x == "h") return &hombro; if (x == "c") return &codo; return nullptr; }
ServoArt* servoDe(const String& x) { if (x == "m") return &muneca; if (x == "pz") return &pinza; return nullptr; }

MotorDC* calMotor = nullptr; long calInicio = 0; float calGrados = 0;

// ------------------------------------------------------------------ setup / loop
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  pinMode(STBY, OUTPUT); digitalWrite(STBY, HIGH);
  MotorDC* ms[] = {&base, &hombro, &codo};
  for (MotorDC* m : ms) {
    pinMode(m->pin1, OUTPUT); pinMode(m->pin2, OUTPUT);
    ledcAttach(m->pinPWM, 20000, 8);
    pinMode(m->encA, INPUT); pinMode(m->encB, INPUT);
    m->estado = (digitalRead(m->encA) << 1) | digitalRead(m->encB);
    soltar(*m);
  }
  attachInterrupt(digitalPinToInterrupt(base.encA), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(base.encB), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encA), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encB), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(codo.encA), isrCodo, CHANGE);
  attachInterrupt(digitalPinToInterrupt(codo.encB), isrCodo, CHANGE);
  ServoArt* ss[] = {&muneca, &pinza};
  for (ServoArt* s : ss) { ledcAttach(s->pin, 50, 14); s->actual = s->objetivo = s->reposo; escribirServo(*s); }
  proximo = micros();
  Serial.println("Brazo listo (3 DC + 2 servos). Motores DC sueltos. Pon base, hombro y codo en su marca y escribe z.");
  mostrar();
}

void orden(String s) {
  s.trim();
  if (s.length() == 0) return;
  String t[3]; int n = 0;
  while (s.length() && n < 3) { int sp = s.indexOf(' '); if (sp < 0) { t[n++] = s; s = ""; } else { t[n++] = s.substring(0, sp); s = s.substring(sp + 1); s.trim(); } }
  String cmd = t[0];

  if (cmd == "p") { soltar(base); soltar(hombro); soltar(codo); Serial.println("Motores DC sueltos."); return; }
  if (cmd == "z") {
    MotorDC* ms[] = {&base, &hombro, &codo};
    for (MotorDC* m : ms) { m->cero = leer(*m); m->objetivo = 0; m->angAnt = 0; m->velF = 0; m->integral = 0; m->activo = true; }
    Serial.println("Cero fijado en base, hombro y codo. Sujetando.");
  }
  else if (cmd == "casa") { ir(base, 0); ir(hombro, 0); ir(codo, 0); irServo(muneca, muneca.reposo); irServo(pinza, pinza.reposo); Serial.println("A casa."); }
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
    MotorDC* ms[] = {&base, &hombro, &codo};
    for (MotorDC* m : ms) Serial.printf("%s: cuentas=%ld invalidos=%lu  ", m->nombre, leer(*m) - m->cero, (unsigned long)m->invalidos);
    Serial.println();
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
