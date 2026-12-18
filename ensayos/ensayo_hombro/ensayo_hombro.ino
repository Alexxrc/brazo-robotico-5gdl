// ensayo_hombro.ino — ENSAYOS DEL HOMBRO para la memoria (PID frente a sin PID, identificacion, datos para la red).
// Lo normal es NO usar el Monitor Serie: lo maneja el script ensayo_hombro.py (cierra el monitor antes).
// Placa: "ESP32 Dev Module" (vale tambien la de esp32_bluepad32). Monitor serie a 115200 con "Newline".
//
// Solo mueve el HOMBRO. La base se queda frenada y el servo del CODO se pone en un angulo fijo (0 = recto)
// para que el peso del brazo sea siempre el mismo en todas las pruebas.
//
// CPR = cuentas del encoder por cada vuelta completa del eje de salida del motor (360 grados del hombro).
// Con el CPR se pasa de cuentas a grados: grados = cuentas * 360 / CPR. Se calcula solo con "cal".
// CPR, sentido, encoder y limites se GUARDAN en la ESP32 (no se pierden al apagar). mando_brazo tambien los lee.
//
// CASA: al encender, la posicion del hombro es el 0. Si no estaba en casa, llevalo con "j" y escribe "z".
//
// ORDENES:
//   z                la posicion actual es CASA (0 grados)
//   j 60 150         empujar: PWM 60 (con signo) durante 150 ms y frenar (para llevarlo a mano a un sitio)
//   cal 90           lo has girado 90 grados REALES desde casa: calcula el CPR (y el signo del encoder)
//   sentido          comprueba solo si el motor va al reves respecto al encoder (y lo corrige)
//   cpr 22264  inv  encinv  lim -30 95  guardar      ajustes a mano ("guardar" los deja en la ESP32)
//   c 0              angulo del servo del codo durante las pruebas
//   kp ki kd f zm vmax vsuj rampa adel   PID (igual que mando_brazo)      cv cvl czf ctol crep   "contando"
//   pid 45 8000      ir a 45 con PID y registrar (hasta 1 s despues de quedarse quieto, como mucho 8000 ms).
//                    Luego se queda sujetando con el PID.
//   cnt 45 8000      lo mismo SIN PID ("contando" como ir_contando, con sujetar)
//   pid 45  /  cnt 45   lo mismo sin registrar
//   x1               escalones de PWM en lazo abierto        x2   PWM pseudoaleatorio (20 s)
//   x3               barrido senoidal (chirp) 0,2 -> 4 Hz      x4 300  movimientos aleatorios 300 s (PID, contando y PWM)
//   p                parar (freno)       pos   posicion      ?   ver todo
// Registro:  D,t_ms,pwm,cuentas,objetivo_x100     pwm 0 = freno      Al final: "# fin angulo"   o   "# ABORTADO: motivo"

#include <Preferences.h>
#include <esp_arduino_version.h>

// ---------------- pines (los mismos que mando_brazo)
const int STBY = 19;
const int B_PWM = 25, B_IN1 = 26, B_IN2 = 27;       // base: se queda frenada
const int H_PWM = 14, H_IN1 = 13, H_IN2 = 4;        // hombro
const int H_ENC_A = 36, H_ENC_B = 39;               // VP / VN
const int P_CODO = 23;

// ---------------- ajustes (se cambian por serie)
long  CPR = 22000;                 // provisional hasta hacer "cal"
bool  hInv = false, hEncInv = false;
float LIM[2] = {-100, 100};
float CODO = 0;
float Kp = 13.31, Ki = 0.53, Kd = 0.341, FMIN = 24, ZM = 2.0;
int   PWM_MAX = 160, PWM_SUJ = 90;
float RAMPA = 40, ADELANTO = 10;   // grados/s del objetivo (0 = escalon) y adelanto maximo (como mando_brazo)
int   C_V = 70, C_VL = 35, C_REP = 3;      // "contando" (como ir_contando)
float C_ZF = 15, C_TOL = 1.0;
const float DT = 0.005;            // 200 Hz
const unsigned long DT_US = 5000;

#if ESP_ARDUINO_VERSION_MAJOR >= 3
void pwmAttach(int pin, int canal, int freq, int bits) { ledcAttach(pin, freq, bits); }
void pwmWrite(int pin, int canal, uint32_t v) { ledcWrite(pin, v); }
#else
void pwmAttach(int pin, int canal, int freq, int bits) { ledcSetup(canal, freq, bits); ledcAttachPin(pin, canal); }
void pwmWrite(int pin, int canal, uint32_t v) { ledcWrite(canal, v); }
#endif
const int CH_B = 0, CH_H = 1, CH_CODO = 2;

Preferences prefs;

// ---------------- motor
int pwmAct = 0;
void motorH(int v) {               // v con signo; 0 = freno en corto
  v = constrain(v, -255, 255);
  pwmAct = v;
  if (hInv) v = -v;
  if (v == 0) { digitalWrite(H_IN1, HIGH); digitalWrite(H_IN2, HIGH); pwmWrite(H_PWM, CH_H, 255); }
  else { digitalWrite(H_IN1, v > 0); digitalWrite(H_IN2, v < 0); pwmWrite(H_PWM, CH_H, abs(v)); }
}
void ponerCodo() { float us = constrain(1500 + CODO * 11.11f, 500.0f, 2500.0f); pwmWrite(P_CODO, CH_CODO, (uint32_t)(us / 20000.0f * 16383)); }

// ---------------- encoder (cuadratura x4 con tabla)
const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
volatile long cuentas = 0;
volatile uint8_t est = 0;
volatile uint32_t invalidos = 0;
void IRAM_ATTR isrH() {
  uint8_t ab = (digitalRead(H_ENC_A) << 1) | digitalRead(H_ENC_B);
  uint8_t i = (est << 2) | ab;
  if (ab != est && TABLA[i] == 0) invalidos++;
  cuentas += hEncInv ? -TABLA[i] : TABLA[i];
  est = ab;
}
long leer() { noInterrupts(); long c = cuentas; interrupts(); return c; }
float angulo() { return leer() * 360.0f / CPR; }

// ---------------- modos
enum Modo { PARADO, JOG, LIBRE, PID, CNT };
Modo modo = PARADO;
int uLibre = 0;                    // PWM en LIBRE y JOG
unsigned long jogFin = 0;
const char* abortado = nullptr;    // motivo si una prueba se ha cortado

// estado comun
float angAnt = 0, velF = 0;
long cuentaAnt = 0;
unsigned long tSinContar = 0, tReves = 0, tLejos = 0;

// PID
float obj = 0, objFin = 0, integral = 0;
bool enZona = true, rampaAct = false;
void empezarPID(float a) {
  a = constrain(a, LIM[0], LIM[1]);
  if (modo != PID) { obj = angulo(); integral = 0; enZona = true; }
  objFin = a; rampaAct = RAMPA > 0;
  if (!rampaAct) obj = a;
  modo = PID; tSinContar = tReves = tLejos = millis(); cuentaAnt = leer();
}
// contando
bool cMov = false; int cDirAnt = 0, cCambios = 0;
void empezarCNT(float a) {
  obj = objFin = constrain(a, LIM[0], LIM[1]);
  modo = CNT; cMov = true; cDirAnt = 0; cCambios = 0;
  tSinContar = tReves = millis(); cuentaAnt = leer();
}
void parar() { modo = PARADO; motorH(0); }
void abortar(const char* m) { abortado = m; parar(); }

void pasoPID(float ang, unsigned long ahora, long c) {
  if (rampaAct) {
    float paso = RAMPA * DT;
    obj = obj < objFin ? min(obj + paso, objFin) : max(obj - paso, objFin);
    obj = constrain(obj, ang - ADELANTO, ang + ADELANTO);
    if (obj == objFin) rampaAct = false;
  }
  float e = obj - ang;
  bool mov = rampaAct || fabs(e) > 5;
  if (enZona) {
    if (fabs(e) > 2 * ZM || (mov && fabs(e) > ZM)) { enZona = false; integral = 0; tSinContar = tReves = ahora; cuentaAnt = c; }
    else { motorH(0); tLejos = ahora; return; }
  } else if (!mov && fabs(e) <= ZM && fabs(velF) < 5) {
    enZona = true; integral = 0; motorH(0); tLejos = ahora; return;
  }
  int vmax = max(mov ? PWM_MAX : PWM_SUJ, (int)FMIN);
  float uSinI = Kp * e - Kd * velF;
  float uConI = uSinI + Ki * integral;
  if (fabs(uConI) < vmax || (uConI > 0) != (e > 0)) {
    integral += e * DT;
    float limI = vmax / max(Ki, 0.001f);
    integral = constrain(integral, -limI, limI);
  }
  int s = (int)(uSinI + Ki * integral);
  if (abs(s) < FMIN) s = (e > 0) ? (int)FMIN : -(int)FMIN;
  motorH(constrain(s, -vmax, vmax));
  if (mov || fabs(e) < 3) tLejos = ahora;
  if (ahora - tLejos > 3000) abortar("el PID no consigue llegar (sube f o ki)");
}

void pasoCNT(float ang) {
  float e = obj - ang;
  if (!cMov) {                                       // llegado: sujetar si se desvia
    if (fabs(e) > 2 * C_TOL) { cMov = true; cDirAnt = 0; cCambios = 0; tSinContar = tReves = millis(); cuentaAnt = leer(); }
    else { motorH(0); return; }
  }
  if (fabs(e) <= C_TOL) { cMov = false; motorH(0); return; }
  int dir = e > 0 ? 1 : -1;
  if (cDirAnt != 0 && dir != cDirAnt && ++cCambios > C_REP) { cMov = false; motorH(0); return; }
  cDirAnt = dir;
  motorH(dir * ((fabs(e) > C_ZF && cCambios == 0) ? C_V : C_VL));
}

// un paso de control a 200 Hz (en todos los modos)
void paso() {
  unsigned long ahora = millis();
  long c = leer();
  float ang = c * 360.0f / CPR;
  velF = 0.8f * velF + 0.2f * (ang - angAnt) / DT;
  angAnt = ang;
  switch (modo) {
    case PARADO: motorH(0); break;
    case JOG:    if (ahora >= jogFin) parar(); else motorH(uLibre); break;
    case LIBRE: {
      int u = uLibre;
      if (ang > LIM[1] && u > 0) u = -abs(u);        // fuera de la banda: empuja hacia dentro
      if (ang < LIM[0] && u < 0) u = abs(u);
      if (ang > LIM[1] + 15 || ang < LIM[0] - 15) { abortar("fuera de limites"); return; }
      motorH(u); break;
    }
    case PID: pasoPID(ang, ahora, c); break;
    case CNT: pasoCNT(ang); break;
  }
  // protecciones (solo cuando el motor empuja de verdad)
  if (modo == PARADO || abs(pwmAct) < 30) { tSinContar = tReves = ahora; cuentaAnt = c; return; }
  if (c != cuentaAnt) { cuentaAnt = c; tSinContar = ahora; }
  if (!(velF * pwmAct < 0 && fabs(velF) > 15)) tReves = ahora;
  if (ahora - tSinContar > 1000) abortar("ATASCADO o el encoder NO CUENTA (revisa D36/D39)");
  else if (ahora - tReves > 600) abortar("va AL REVES (orden 'sentido')");
  else if (modo != LIBRE && modo != JOG && (ang > LIM[1] + 10 || ang < LIM[0] - 10)) abortar("fuera de limites");
}

// ---------------- registro: hace pasos de control durante "ms" e imprime cada uno
unsigned long proximo = 0, t0 = 0;
bool hayParar() {
  if (Serial.available() && Serial.peek() == 'p') { Serial.read(); return true; }
  return false;
}
bool quieto() { return (modo == PID && enZona && !rampaAct) || (modo == CNT && !cMov); }
bool registrar(unsigned long ms, bool imprimir = true, bool hastaQuieto = false) {
  unsigned long n = ms * 1000 / DT_US, nQuieto = 0;
  for (unsigned long i = 0; i < n; i++) {
    if (hastaQuieto && (quieto() ? ++nQuieto : (nQuieto = 0)) >= 200) return true;   // 1 s quieto: ya ha llegado
    while ((long)(micros() - proximo) < 0) {}
    proximo += DT_US;
    if ((long)(micros() - proximo) > 50000) proximo = micros();
    paso();
    if (imprimir) Serial.printf("D,%lu,%d,%ld,%ld\n", millis() - t0, pwmAct, leer(), (modo == PID || modo == CNT) ? lroundf(obj * 100) : 0L);
    if (abortado) return false;
    if (hayParar()) { abortar("p"); return false; }
  }
  return true;
}
void empezarPrueba(const char* nombre) {
  Serial.printf("# prueba %s CPR=%ld\n", nombre, CPR);
  abortado = nullptr; t0 = millis(); proximo = micros();
}
void finPrueba() {
  if (abortado) Serial.printf("# ABORTADO: %s\n", abortado);
  else Serial.printf("# fin %.3f\n", angulo());
  abortado = nullptr;
}
bool libre(int u, unsigned long ms) { if (modo != LIBRE) modo = LIBRE; uLibre = u; return registrar(ms); }

uint32_t semilla = 12345;
uint32_t aleatorio() { semilla = semilla * 1664525UL + 1013904223UL; return semilla >> 8; }
float azar(float a, float b) { return a + (b - a) * (aleatorio() % 10000) / 10000.0f; }

void pruebaEscalones() {
  for (int v = 40; v <= PWM_MAX; v += 20) {
    if (!libre(v, 450) || !libre(0, 400) || !libre(-v, 450) || !libre(0, 400)) return;
  }
}
void pruebaPRBS() {
  unsigned long total = 0;
  while (total < 20000) {
    unsigned long dur = 30 + aleatorio() % 270;
    int amp = 30 + aleatorio() % (PWM_MAX - 29);
    if (aleatorio() % 3 == 0) amp = 0;
    float a = angulo(), centro = (LIM[0] + LIM[1]) / 2, medio = (LIM[1] - LIM[0]) / 2;
    int signo = (a > centro + 0.6f * medio) ? -1 : (a < centro - 0.6f * medio) ? 1 : ((aleatorio() & 1) ? 1 : -1);
    if (!libre(signo * amp, dur)) return;
    total += dur;
  }
  libre(0, 300);
}
void pruebaChirp() {
  const float T = 20.0, f0 = 0.2, f1 = 4.0;
  float c0 = angulo();
  for (unsigned long i = 0; i < (unsigned long)(T / DT); i++) {
    float t = i * DT;
    int v = (int)(PWM_MAX * 0.8f * sin(2 * PI * (f0 * t + (f1 - f0) * t * t / (2 * T))));
    float a = angulo();                      // pequena correccion para que no se vaya poco a poco
    v += (int)constrain((c0 - a) * 2.0f, -30.0f, 30.0f);
    if (!libre(v, 5)) return;
  }
  libre(0, 300);
}
void pruebaAleatoria(unsigned long segundos) {
  unsigned long fin = millis() + segundos * 1000UL;
  float kp0 = Kp, rampa0 = RAMPA;
  while ((long)(millis() - fin) < 0) {
    float tipo = azar(0, 1);
    float destino = azar(LIM[0] + 3, LIM[1] - 3);
    if (tipo < 0.55f) {                      // PID con ganancia y rampa al azar
      Kp = kp0 * azar(0.6f, 1.4f); RAMPA = (aleatorio() % 4 == 0) ? 0 : azar(15, 70);
      empezarPID(destino);
      if (!registrar((unsigned long)azar(800, 3500))) break;
    } else if (tipo < 0.75f) {               // contando
      empezarCNT(destino);
      if (!registrar((unsigned long)azar(800, 3000))) break;
    } else {                                 // rafaga de PWM y freno
      int u = (int)azar(35, PWM_MAX) * ((aleatorio() & 1) ? 1 : -1);
      float a = angulo();
      if (a > LIM[1] - 15) u = -abs(u);
      if (a < LIM[0] + 15) u = abs(u);
      if (!libre(u, (unsigned long)azar(80, 600))) break;
      if (!libre(0, (unsigned long)azar(150, 800))) break;
    }
  }
  Kp = kp0; RAMPA = rampa0;
  if (!abortado) { modo = PARADO; empezarPID(angulo()); registrar(500); }
}

// ---------------- memoria (NVS)
void cargar() {
  prefs.begin("hombro", true);
  CPR = prefs.getLong("cpr", CPR);
  hInv = prefs.getBool("inv", hInv);
  hEncInv = prefs.getBool("encinv", hEncInv);
  LIM[0] = prefs.getFloat("limlo", LIM[0]);
  LIM[1] = prefs.getFloat("limhi", LIM[1]);
  prefs.end();
}
void guardar() {
  prefs.begin("hombro", false);
  prefs.putLong("cpr", CPR); prefs.putBool("inv", hInv); prefs.putBool("encinv", hEncInv);
  prefs.putFloat("limlo", LIM[0]); prefs.putFloat("limhi", LIM[1]);
  prefs.end();
  Serial.println("# guardado");
}
void mostrar() {
  Serial.printf("# estado modo=%d ang=%.3f cuentas=%ld CPR=%ld inv=%d encinv=%d lim=%.1f,%.1f codo=%.1f invalidos=%lu\n",
                (int)modo, angulo(), leer(), CPR, hInv, hEncInv, LIM[0], LIM[1], CODO, (unsigned long)invalidos);
  Serial.printf("# pid kp=%.3f ki=%.3f kd=%.3f f=%.0f zm=%.2f vmax=%d vsuj=%d rampa=%.1f adel=%.1f\n",
                Kp, Ki, Kd, FMIN, ZM, PWM_MAX, PWM_SUJ, RAMPA, ADELANTO);
  Serial.printf("# cnt cv=%d cvl=%d czf=%.1f ctol=%.2f crep=%d\n", C_V, C_VL, C_ZF, C_TOL, C_REP);
}

// ---------------- ordenes
void orden(char* s) {
  char k[12] = ""; float x = 0, y = 0;
  int n = sscanf(s, "%11s %f %f", k, &x, &y);
  if (n < 1) return;
  String c = k;
  if (c == "z") { noInterrupts(); cuentas = 0; interrupts(); angAnt = 0; velF = 0; obj = objFin = 0; integral = 0;
                  if (modo == PID || modo == CNT) { if (modo == PID) empezarPID(0); else empezarCNT(0); }
                  Serial.println("# casa aqui"); return; }
  if (c == "p") { parar(); Serial.println("# parado"); return; }
  if (c == "pos") { Serial.printf("# pos %.3f %ld\n", angulo(), leer()); return; }
  if (c == "?") { mostrar(); return; }
  if (c == "j" && n >= 3) {
    modo = JOG; uLibre = (int)x; jogFin = millis() + (unsigned long)y; abortado = nullptr;
    while (modo == JOG && !abortado) registrar(5, false);
    if (abortado) { Serial.printf("# ABORTADO: %s\n", abortado); abortado = nullptr; }
    Serial.printf("# pos %.3f %ld\n", angulo(), leer()); return;
  }
  if (c == "cal" && n >= 2 && x != 0) {
    long cu = leer();
    if (labs(cu) < 50) { Serial.println("# ERROR cal: casi no hay cuentas desde casa"); return; }
    if ((cu > 0) != (x > 0)) { noInterrupts(); hEncInv = !hEncInv; cuentas = -cuentas; interrupts(); cu = -cu; }
    CPR = labs(lround(cu * 360.0f / x));
    angAnt = angulo();
    Serial.printf("# cal CPR=%ld cuentas=%ld encinv=%d\n", CPR, cu, hEncInv); return;
  }
  if (c == "sentido") {                              // empuja un poco hacia + y mira si las cuentas suben
    parar();
    long c0 = leer();
    modo = JOG; uLibre = 80; jogFin = millis() + 200; abortado = nullptr;
    while (modo == JOG) registrar(5, false);
    abortado = nullptr;
    registrar(200, false);
    long d = leer() - c0;
    bool cambiado = false;
    if (labs(d) < 20) { Serial.println("# ERROR sentido: no se ha movido (encoder o motor)"); return; }
    if (d < 0) { hInv = !hInv; cambiado = true; }
    modo = JOG; uLibre = -80; jogFin = millis() + 200;     // vuelve mas o menos donde estaba
    while (modo == JOG) registrar(5, false);
    abortado = nullptr;
    Serial.printf("# sentido %s inv=%d\n", cambiado ? "corregido" : "ok", hInv); return;
  }
  if (c == "pid" || c == "cnt") {
    if (n < 2) return;
    if (c == "pid") empezarPID(x); else empezarCNT(x);
    if (n >= 3 && y > 0) { empezarPrueba(k); registrar((unsigned long)y, true, true); finPrueba(); }
    else Serial.println("# ok");
    return;
  }
  if (c == "x1" || c == "x2" || c == "x3" || c == "x4") {
    empezarPrueba(k); modo = LIBRE; uLibre = 0;
    if (c == "x1") pruebaEscalones();
    else if (c == "x2") pruebaPRBS();
    else if (c == "x3") pruebaChirp();
    else pruebaAleatoria(n >= 2 ? (unsigned long)x : 300);
    bool ok = !abortado;
    finPrueba();
    if (ok) { if (modo != PID) empezarPID(angulo()); } else parar();
    return;
  }
  if      (c == "cpr" && x > 0) CPR = (long)x;
  else if (c == "inv")    { hInv = !hInv; parar(); }
  else if (c == "encinv") { noInterrupts(); hEncInv = !hEncInv; cuentas = -cuentas; interrupts(); angAnt = angulo(); parar(); }
  else if (c == "lim" && n >= 3) { LIM[0] = min(x, y); LIM[1] = max(x, y); }
  else if (c == "guardar") { guardar(); return; }
  else if (c == "c" && n >= 2) { CODO = constrain(x, -90.0f, 90.0f); ponerCodo(); }
  else if (c == "kp") Kp = x;
  else if (c == "ki") { Ki = x; integral = 0; }
  else if (c == "kd") Kd = x;
  else if (c == "f") FMIN = x;
  else if (c == "zm") ZM = fabs(x);
  else if (c == "vmax") PWM_MAX = constrain((int)x, 40, 255);
  else if (c == "vsuj") PWM_SUJ = constrain((int)x, 30, 255);
  else if (c == "rampa") RAMPA = max(x, 0.0f);
  else if (c == "adel") ADELANTO = max(x, 1.0f);
  else if (c == "cv") C_V = (int)x;
  else if (c == "cvl") C_VL = (int)x;
  else if (c == "czf") C_ZF = x;
  else if (c == "ctol") C_TOL = x;
  else if (c == "crep") C_REP = (int)x;
  else { Serial.println("# ERROR no entiendo (mira las ordenes al principio del sketch)"); return; }
  mostrar();
}

void setup() {
  Serial.begin(115200);
  cargar();
  pinMode(STBY, OUTPUT); digitalWrite(STBY, HIGH);
  pinMode(B_IN1, OUTPUT); pinMode(B_IN2, OUTPUT); pinMode(H_IN1, OUTPUT); pinMode(H_IN2, OUTPUT);
  pwmAttach(B_PWM, CH_B, 20000, 8);
  pwmAttach(H_PWM, CH_H, 20000, 8);
  pwmAttach(P_CODO, CH_CODO, 50, 14);
  digitalWrite(B_IN1, HIGH); digitalWrite(B_IN2, HIGH); pwmWrite(B_PWM, CH_B, 255);   // base frenada
  motorH(0);
  ponerCodo();
  pinMode(H_ENC_A, INPUT); pinMode(H_ENC_B, INPUT);
  est = (digitalRead(H_ENC_A) << 1) | digitalRead(H_ENC_B);
  attachInterrupt(digitalPinToInterrupt(H_ENC_A), isrH, CHANGE);
  attachInterrupt(digitalPinToInterrupt(H_ENC_B), isrH, CHANGE);
  angAnt = angulo();
  proximo = micros();
  Serial.println("# ensayo_hombro listo. El hombro esta en 0 (CASA) ahora.");
  mostrar();
}

char linea[64]; int largo = 0;
void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { linea[largo] = 0; if (largo) orden(linea); largo = 0; }
    else if (largo < 63) linea[largo++] = ch;
  }
  if ((long)(micros() - proximo) >= 0) {           // sigue sujetando (PID o contando) entre ordenes
    proximo += DT_US;
    if ((long)(micros() - proximo) > 50000) proximo = micros();
    paso();
    if (abortado) { Serial.printf("# AVISO: %s\n", abortado); abortado = nullptr; }
  }
}
