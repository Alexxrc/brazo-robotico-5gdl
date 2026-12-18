// IR A POSICIONES CONTANDO VUELTAS (sin PID) - base y hombro + SERVO DEL CODO QUE MANTIENE EL ANTEBRAZO ARRIBA
//
// Codo: el servo compensa el hombro para que el antebrazo apunte siempre hacia arriba (vertical),
// se mueva el hombro como se mueva:   codo = ref - hombro   (todo en grados, 0 = recto/vertical)
// Placa "ESP32 Dev Module". Monitor serie a 115200 con "Newline".
//
// Idea: el encoder cuenta lo que gira el eje. Para ir a X grados:
//   1) calcula cuantas cuentas faltan
//   2) anda a velocidad RAPIDA hacia alli
//   3) en la zona de frenado (ultimos "zf" grados) baja a velocidad LENTA
//   4) cuando esta a menos de "tol" grados, FRENA y para
//   Si se pasa, vuelve despacio (como mucho "rep" veces) y para.
//
// CONEXIONES (igual que el firmware principal):
//   BASE   canal A: PWMA D25, AIN1 D26, AIN2 D27, encoder D34 / D35
//   HOMBRO canal B: PWMB D14, BIN1 D13, BIN2 D4,  encoder D36 (VP) / D39 (VN)
//   STBY D19
//   SERVO CODO: senal (naranja/amarilla) D23, rojo +5 V del UBEC, marron/negro GND (comun con la ESP32)
//
// ORDENES (se aplican al motor SELECCIONADO):
//   b  /  h        seleccionar base u hombro
//   90             ir a 90 grados (absoluto, desde el cero)      -45   ir a -45
//   r 30           mover 30 grados desde donde esta (relativo)  r -30
//   z              la posicion actual es 0
//   p              parar ya
//   j 50 400       empujar a mano: PWM 50 (con signo) durante 400 ms
//   v 70           velocidad rapida (PWM 0-255)
//   vl 35          velocidad lenta (zona de frenado)
//   zf 15          tamano de la zona de frenado (grados)
//   tol 1          tolerancia para darlo por llegado (grados)
//   fr 1           al llegar: 1 = freno en corto (para seco), 0 = soltar (rueda libre)
//   rep 3          veces maximas que corrige si se pasa
//   suj 1          mantener: si se desvia mas de 2*tol, vuelve solo (util en el hombro)
//   cpr 11880      cuentas por vuelta del eje de salida
//   inv            invierte el sentido del motor      encinv   invierte el signo del encoder
//   lim -180 180   limites en grados
//   log 1          imprime la curva (ms, grados, pwm) mientras se mueve; log 0 la quita
//   n              cuentas crudas y saltos invalidos
//   ?              ver todo
//   CODO (servo):
//   arr 1 / arr 0  mantener el antebrazo arriba (compensa el hombro) / dejar el codo quieto
//   c 30           poner el codo a 30 grados a mano (quita arr)
//   cref 0         angulo del antebrazo respecto a la vertical que debe mantener (0 = recto arriba)
//   co 1500        microsegundos del servo para codo = 0 (ajustalo hasta que el antebrazo quede alineado con el brazo)
//   cs             invierte el sentido del servo (si al bajar el hombro el antebrazo se cae en vez de enderezarse)
//   cv 120         velocidad maxima del servo (grados/s)
//   st             una linea de estado para el gemelo digital (gemelo_vivo/gemelo.py):
//                  S,angulo base,angulo hombro,objetivo base,objetivo hombro,pwm base,pwm hombro,moviendo b,moviendo h,seleccionado,codo

struct Mot {
  const char* nombre;
  int pinPWM, pin1, pin2, encA, encB;
  long CPR;
  volatile long cuentas;
  volatile uint8_t estado;
  volatile uint32_t invalidos;
  bool inv, encInv;
  int vRap, vLen;
  float zonaFreno, tol, limMin, limMax;
  bool freno, sujetar;
  int repMax;
  // movimiento
  bool moviendo; float objetivo; int dirAnt; int cambios;
  unsigned long tIni, ultCambioCuenta; long cuentaAnt;
  float maxPasado; int pwmAct;
  unsigned long jogHasta;
  bool asentando; unsigned long tLlegada;
};

//            nombre   PWM IN1 IN2 A   B   CPR
Mot base   = {"base",  25, 26, 27, 34, 35, 11880};
Mot hombro = {"hombro",14, 13,  4, 36, 39, 22000};
Mot* sel = &base;
const int STBY = 19;
bool logOn = false;

// ---------- servo del codo
const int PIN_CODO = 23;
float codoCentroUs = 1500, codoUsGrado = 11.11;   // 2000 us para 180 grados
int codoSigno = 1;
bool codoArriba = true;      // compensar el hombro
float codoRef = 0;           // angulo del antebrazo respecto a la vertical
float codoObj = 0, codoAct = 0, codoVel = 120;
bool codoAvisado = false;
unsigned long codoT = 0;

const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
void IRAM_ATTR leerEnc(Mot& m) {
  uint8_t ab = (digitalRead(m.encA) << 1) | digitalRead(m.encB);
  uint8_t i = (m.estado << 2) | ab;
  if (ab != m.estado && TABLA[i] == 0) m.invalidos++;
  m.cuentas += m.encInv ? -TABLA[i] : TABLA[i];
  m.estado = ab;
}
void IRAM_ATTR isrBase() { leerEnc(base); }
void IRAM_ATTR isrHombro() { leerEnc(hombro); }

long leerCuentas(Mot& m) { noInterrupts(); long c = m.cuentas; interrupts(); return c; }
float angulo(Mot& m) { return leerCuentas(m) * 360.0 / m.CPR; }

void salida(Mot& m, int pwm) {          // pwm con signo
  if (m.inv) pwm = -pwm;
  pwm = constrain(pwm, -255, 255);
  m.pwmAct = pwm;
  if (pwm > 0)      { digitalWrite(m.pin1, HIGH); digitalWrite(m.pin2, LOW); }
  else if (pwm < 0) { digitalWrite(m.pin1, LOW);  digitalWrite(m.pin2, HIGH); }
  else              { digitalWrite(m.pin1, LOW);  digitalWrite(m.pin2, LOW); }
  ledcWrite(m.pinPWM, abs(pwm));
}
void frenar(Mot& m) {                    // freno en corto (TB6612: IN1=IN2=HIGH)
  m.pwmAct = 0;
  digitalWrite(m.pin1, HIGH); digitalWrite(m.pin2, HIGH); ledcWrite(m.pinPWM, 255);
}
void parar(Mot& m) { if (m.freno) frenar(m); else salida(m, 0); }

void empezar(Mot& m, float obj) {
  if (obj < m.limMin || obj > m.limMax) {
    Serial.printf("%s: %.1f fuera de limites [%.0f, %.0f]\n", m.nombre, obj, m.limMin, m.limMax);
    return;
  }
  m.objetivo = obj; m.moviendo = true; m.dirAnt = 0; m.cambios = 0;
  m.tIni = m.ultCambioCuenta = millis(); m.cuentaAnt = leerCuentas(m);
  m.maxPasado = 0; m.asentando = false; m.jogHasta = 0;
  Serial.printf("%s: de %.1f a %.1f grados (%ld cuentas)\n", m.nombre, angulo(m), obj,
                (long)((obj - angulo(m)) * m.CPR / 360.0));
}

void terminar(Mot& m, const char* motivo) {
  parar(m); m.moviendo = false;
  m.asentando = true; m.tLlegada = millis();
  Serial.printf("%s: %s en %.1f (objetivo %.1f, error %.2f) en %lu ms, se paso %.2f, correcciones %d\n",
                m.nombre, motivo, angulo(m), m.objetivo, m.objetivo - angulo(m), millis() - m.tIni,
                m.maxPasado, m.cambios);
}

void paso(Mot& m) {
  unsigned long ahora = millis();
  long c = leerCuentas(m);
  if (c != m.cuentaAnt) { m.cuentaAnt = c; m.ultCambioCuenta = ahora; }

  if (m.jogHasta) {
    if (ahora > m.jogHasta) { parar(m); m.jogHasta = 0; Serial.printf("%s: jog fin en %.1f grados (%ld cuentas)\n", m.nombre, angulo(m), c); }
    return;
  }

  // tras llegar: decir cuanto se ha movido por inercia (300 ms) y, si "suj", mantener
  if (m.asentando && ahora - m.tLlegada > 300) {
    m.asentando = false;
    Serial.printf("%s: quieto en %.2f (error final %.2f)\n", m.nombre, angulo(m), m.objetivo - angulo(m));
  }
  if (!m.moviendo) {
    if (m.sujetar && !m.asentando && m.tIni && fabs(m.objetivo - angulo(m)) > 2 * m.tol) {
      Serial.printf("%s: se ha desviado, vuelvo\n", m.nombre);
      empezar(m, m.objetivo);
    }
    return;
  }

  float e = m.objetivo - angulo(m);
  int dir = e > 0 ? 1 : -1;
  if (fabs(e) <= m.tol) { terminar(m, "LLEGA"); return; }

  if (m.dirAnt != 0 && dir != m.dirAnt) {            // se ha pasado
    m.cambios++;
    if (fabs(e) > m.maxPasado) m.maxPasado = fabs(e);
    if (m.cambios > m.repMax) { terminar(m, "DEMASIADAS CORRECCIONES, para"); return; }
  }
  m.dirAnt = dir;

  int v = (fabs(e) > m.zonaFreno && m.cambios == 0) ? m.vRap : m.vLen;
  salida(m, dir * v);

  if (ahora - m.ultCambioCuenta > 700) { terminar(m, "ATASCADO o el encoder NO CUENTA"); salida(m, 0); return; }
  if (ahora - m.tIni > 15000) { terminar(m, "TIEMPO AGOTADO"); salida(m, 0); return; }
}

void escribirCodo() {
  float us = constrain(codoCentroUs + codoSigno * codoAct * codoUsGrado, 500, 2500);
  ledcWrite(PIN_CODO, (uint32_t)(us / 20000.0f * 16383));   // 50 Hz, 14 bits
}
void pasoCodo() {
  unsigned long ahora = millis();
  float dt = (ahora - codoT) / 1000.0; codoT = ahora;
  if (codoArriba) {
    float o = codoRef - angulo(hombro);
    if (o > 90 || o < -90) { if (!codoAvisado) Serial.println("CODO: no llega a mantenerse arriba (pasa de +-90), se queda en el tope"); codoAvisado = true; }
    else codoAvisado = false;
    codoObj = constrain(o, -90, 90);
  }
  float paso = codoVel * dt, d = codoObj - codoAct;
  codoAct = fabs(d) <= paso ? codoObj : codoAct + (d > 0 ? paso : -paso);
  escribirCodo();
}

void configurar(Mot& m) {
  m.vRap = 70; m.vLen = 35; m.zonaFreno = 15; m.tol = 1.0;
  m.limMin = -200; m.limMax = 200; m.freno = true; m.sujetar = false; m.repMax = 3;
  pinMode(m.pin1, OUTPUT); pinMode(m.pin2, OUTPUT);
  ledcAttach(m.pinPWM, 20000, 8);
  pinMode(m.encA, INPUT); pinMode(m.encB, INPUT);
  m.estado = (digitalRead(m.encA) << 1) | digitalRead(m.encB);
  salida(m, 0);
}

void mostrar(Mot& m) {
  Serial.printf("[%s]%s angulo %.2f  cuentas %ld  CPR %ld  v %d  vl %d  zf %.1f  tol %.2f  fr %d  rep %d  suj %d  inv %d  encinv %d  lim %.0f..%.0f\n",
    m.nombre, (&m == sel) ? " (SELECCIONADO)" : "", angulo(m), leerCuentas(m), m.CPR, m.vRap, m.vLen,
    m.zonaFreno, m.tol, m.freno, m.repMax, m.sujetar, m.inv, m.encInv, m.limMin, m.limMax);
}

void setup() {
  Serial.begin(115200);
  pinMode(STBY, OUTPUT); digitalWrite(STBY, HIGH);
  configurar(base); configurar(hombro);
  attachInterrupt(digitalPinToInterrupt(base.encA), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(base.encB), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encA), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encB), isrHombro, CHANGE);
  ledcAttach(PIN_CODO, 50, 14);
  codoAct = codoObj = codoRef - angulo(hombro); escribirCodo(); codoT = millis();
  delay(300);
  Serial.println("\nIR CONTANDO VUELTAS (sin PID) + CODO ARRIBA. Seleccionado: base. Escribe ? para ver todo.");
}

String linea;
unsigned long ultLog = 0;

void orden(String s) {
  s.trim(); if (!s.length()) return;
  char a[16] = ""; float x = 0, y = 0;
  int n = sscanf(s.c_str(), "%15s %f %f", a, &x, &y);
  String k = a;
  Mot& m = *sel;
  bool num = isdigit(a[0]) || ((a[0] == '-' || a[0] == '+' || a[0] == '.') && a[1]);
  if (num)               empezar(m, atof(a));
  else if (k == "b")     { sel = &base;   Serial.println("Seleccionado: BASE"); mostrar(base); }
  else if (k == "h")     { sel = &hombro; Serial.println("Seleccionado: HOMBRO"); mostrar(hombro); }
  else if (k == "r" && n >= 2) empezar(m, angulo(m) + x);
  else if (k == "z")     { noInterrupts(); m.cuentas = 0; interrupts(); m.objetivo = 0; m.tIni = 0; Serial.printf("%s: cero aqui\n", m.nombre); }
  else if (k == "p")     { base.moviendo = hombro.moviendo = false; base.jogHasta = hombro.jogHasta = 0;
                           base.sujetar = hombro.sujetar = false; salida(base, 0); salida(hombro, 0); Serial.println("PARADO (suj desactivado)"); }
  else if (k == "j" && n >= 2) { m.moviendo = false; salida(m, (int)x); m.jogHasta = millis() + (n >= 3 ? (unsigned long)y : 300UL); }
  else if (k == "v" && n >= 2)   m.vRap = constrain((int)x, 0, 255);
  else if (k == "vl" && n >= 2)  m.vLen = constrain((int)x, 0, 255);
  else if (k == "zf" && n >= 2)  m.zonaFreno = x;
  else if (k == "tol" && n >= 2) m.tol = x;
  else if (k == "fr" && n >= 2)  m.freno = x != 0;
  else if (k == "rep" && n >= 2) m.repMax = (int)x;
  else if (k == "suj" && n >= 2) { m.sujetar = x != 0; m.objetivo = angulo(m); m.tIni = millis(); }
  else if (k == "cpr" && n >= 2) { float ang = angulo(m); m.CPR = (long)x; Serial.printf("CPR %ld (antes %.1f grados, ahora %.1f)\n", m.CPR, ang, angulo(m)); }
  else if (k == "inv")    m.inv = !m.inv;
  else if (k == "encinv") m.encInv = !m.encInv;
  else if (k == "lim" && n >= 3) { m.limMin = min(x, y); m.limMax = max(x, y); }
  else if (k == "log" && n >= 2) logOn = x != 0;
  else if (k == "n")  Serial.printf("base %ld cuentas (%lu invalidos)   hombro %ld cuentas (%lu invalidos)\n",
                                    leerCuentas(base), (unsigned long)base.invalidos, leerCuentas(hombro), (unsigned long)hombro.invalidos);
  else if (k == "?")  { mostrar(base); mostrar(hombro); Serial.printf("[codo] %.1f grados (objetivo %.1f)  arr %d  cref %.1f  co %.0f us  cs %d  cv %.0f\n", codoAct, codoObj, codoArriba, codoRef, codoCentroUs, codoSigno, codoVel); }
  else if (k == "st") { Serial.printf("S,%.2f,%.2f,%.2f,%.2f,%d,%d,%d,%d,%s,%.1f\n", angulo(base), angulo(hombro),
                          base.objetivo, hombro.objetivo, base.pwmAct, hombro.pwmAct,
                          base.moviendo || base.jogHasta, hombro.moviendo || hombro.jogHasta, sel == &base ? "b" : "h", codoAct); }
  else if (k == "arr" && n >= 2) { codoArriba = x != 0; Serial.printf("codo: %s\n", codoArriba ? "mantiene el antebrazo arriba" : "quieto"); }
  else if (k == "c" && n >= 2)   { codoArriba = false; codoObj = constrain(x, -90, 90); Serial.printf("codo a %.1f (arr desactivado)\n", codoObj); }
  else if (k == "cref" && n >= 2) { codoRef = x; codoArriba = true; Serial.printf("codo: mantiene el antebrazo a %.1f de la vertical\n", codoRef); }
  else if (k == "co" && n >= 2)  { codoCentroUs = constrain(x, 500, 2500); Serial.printf("codo: 0 grados = %.0f us\n", codoCentroUs); }
  else if (k == "cs")            { codoSigno = -codoSigno; Serial.printf("codo: sentido %s\n", codoSigno > 0 ? "normal" : "invertido"); }
  else if (k == "cv" && n >= 2)  codoVel = constrain(x, 5, 600);
  else { Serial.println("No entiendo. Escribe ? (ordenes al principio del sketch)"); return; }
  if (k == "v" || k == "vl" || k == "zf" || k == "tol" || k == "fr" || k == "rep" || k == "suj" ||
      k == "inv" || k == "encinv" || k == "lim") mostrar(m);
}

void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { orden(linea); linea = ""; }
    else linea += ch;
  }
  paso(base); paso(hombro); pasoCodo();
  if (logOn && millis() - ultLog >= 50) {
    ultLog = millis();
    for (Mot* m : {&base, &hombro})
      if (m->moviendo || m->jogHasta)
        Serial.printf("L,%s,%lu,%.2f,%d\n", m->nombre, millis() - m->tIni, angulo(*m), m->pwmAct);
  }
  delay(2);
}
