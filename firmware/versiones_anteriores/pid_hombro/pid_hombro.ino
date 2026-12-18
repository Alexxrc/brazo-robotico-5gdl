// PID DEL HOMBRO "CONTANDO" (mezcla de ir_contando + pid_m1) - SOLO EL HOMBRO
// Placa "ESP32 Dev Module". Monitor serie a 115200 con "Newline".
//
// Idea:
//   - El encoder cuenta cuentas y se pasan a grados (angulo = cuentas * 360 / CPR).
//   - Lejos del objetivo el PID va como mucho a velocidad RAPIDA (v).
//   - En la zona de frenado (ultimos "zf" grados) el PID va como mucho a velocidad LENTA (vl).
//   - Al final es el PID el que afina (P + I + D, con PWM minimo F para vencer el rozamiento).
//   - Dentro de la ZONA MUERTA (zm, 2 grados por defecto) y casi quieto: FRENA y da por llegado.
//   - Si "suj 1" (por defecto): si la gravedad lo desvia mas de 2*zm, el PID vuelve a corregir solo.
//   Protecciones: si se pasa mas de "rep" veces, si el encoder deja de contar (atasco) o 15 s sin llegar -> suelta.
//
// OJO: la holgura de la brida del hombro esta DESPUES del motor y el encoder no la ve.
//   Por eso la zona muerta es de 2 grados: con menos, el PID se pone a "buscar" dentro del juego.
//   Hasta que cambies el tornillo de plastico por un prisionero, el brazo real puede quedar
//   unos grados distinto de lo que dice el encoder.
//
// CONEXIONES (las mismas que ir_contando y brazo_2dc_3servos):
//   HOMBRO canal B del TB6612: PWMB D14, BIN1 D13, BIN2 D4, encoder D36 (VP) / D39 (VN)
//   STBY D19.  La base (canal A: D25, D26, D27) se deja APAGADA.
//
// ORDENES:
//   90             ir a 90 grados (absoluto, desde el cero)      -45   ir a -45
//   r 30           mover 30 grados desde donde esta (relativo)  r -30
//   z              la posicion actual es 0
//   pos 90         la posicion actual son 90 grados
//   cal 90         has girado el hombro 90 grados REALES desde el cero: recalcula el CPR
//   p              parar ya y soltar (tambien quita "suj")
//   j 50 400       empujar a mano: PWM 50 (con signo) durante 400 ms
//   --- velocidades (como en ir_contando)
//   v 70           velocidad rapida maxima (PWM 0-255)
//   vl 35          velocidad lenta maxima en la zona de frenado
//   zf 15          tamano de la zona de frenado (grados)
//   --- PID
//   kp 13.31       ki 0.53       kd 0.341
//   f 24           PWM minimo cuando hay que moverse (rozamiento)
//   zm 2           zona muerta en grados (por defecto 2)
//   --- resto
//   fr 1           al llegar: 1 = freno en corto, 0 = soltar (rueda libre)
//   rep 3          veces maximas que corrige si se pasa
//   suj 1          mantener la posicion contra la gravedad (1 si, 0 no)
//   cpr 22000      cuentas por vuelta del eje de salida
//   inv            invierte el sentido del motor      encinv   invierte el signo del encoder
//   lim -90 100    limites en grados
//   log 1          imprime la curva L,ms,grados,objetivo,pwm cada 50 ms mientras se mueve; log 0 la quita
//   n              cuentas crudas y saltos invalidos
//   ?              ver todo
//   st             estado para el gemelo: S,angulo,objetivo,pwm,moviendo

struct Mot {
  const char* nombre;
  int pinPWM, pin1, pin2, encA, encB;
  long CPR;
  float Kp, Ki, Kd, F;
  volatile long cuentas;
  volatile uint8_t estado;
  volatile uint32_t invalidos;
  bool inv, encInv;
  int vRap, vLen;
  float zonaFreno, zm, limMin, limMax;
  bool freno, sujetar;
  int repMax;
  // estado del control
  bool activo;        // el PID manda (moviendo o sujetando)
  bool moviendo;      // yendo hacia el objetivo
  float objetivo, integral, angAnt, velF;
  int dirAnt, cambios;
  unsigned long tIni, ultCambioCuenta;
  long cuentaAnt;
  float maxPasado;
  int pwmAct;
  unsigned long jogHasta;
  bool asentando; unsigned long tLlegada;
};

//            nombre   PWM IN1 IN2 A   B   CPR    Kp     Ki    Kd     F
Mot hombro = {"hombro",14, 13,  4, 36, 39, 22000, 13.31, 0.53, 0.341, 24};
const int STBY = 19;
const int BASE_PWM = 25, BASE_IN1 = 26, BASE_IN2 = 27;   // base: apagada
const float DT = 0.005;                                  // PID a 200 Hz
bool logOn = false;

const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
void IRAM_ATTR leerEnc(Mot& m) {
  uint8_t ab = (digitalRead(m.encA) << 1) | digitalRead(m.encB);
  uint8_t i = (m.estado << 2) | ab;
  if (ab != m.estado && TABLA[i] == 0) m.invalidos++;
  m.cuentas += m.encInv ? -TABLA[i] : TABLA[i];
  m.estado = ab;
}
void IRAM_ATTR isrHombro() { leerEnc(hombro); }

long leerCuentas(Mot& m) { noInterrupts(); long c = m.cuentas; interrupts(); return c; }
float angulo(Mot& m) { return leerCuentas(m) * 360.0f / m.CPR; }
void ponerCuentas(Mot& m, long c) { noInterrupts(); m.cuentas = c; interrupts(); m.angAnt = angulo(m); m.velF = 0; }

void salida(Mot& m, int pwm) {          // pwm con signo
  pwm = constrain(pwm, -255, 255);
  m.pwmAct = pwm;
  if (m.inv) pwm = -pwm;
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
  m.objetivo = obj; m.activo = true; m.moviendo = true;
  m.integral = 0; m.dirAnt = 0; m.cambios = 0; m.maxPasado = 0;
  m.tIni = m.ultCambioCuenta = millis(); m.cuentaAnt = leerCuentas(m);
  m.asentando = false; m.jogHasta = 0;
  Serial.printf("%s: de %.1f a %.1f grados (%ld cuentas)\n", m.nombre, angulo(m), obj,
                (long)((obj - angulo(m)) * m.CPR / 360.0f));
}

// llegado (o fallo): para y lo cuenta. "seguir" = el PID sigue vigilando (suj)
void terminar(Mot& m, const char* motivo, bool seguir) {
  parar(m); m.moviendo = false; m.integral = 0;
  if (!seguir) { m.activo = false; salida(m, 0); }
  m.asentando = true; m.tLlegada = millis();
  Serial.printf("%s: %s en %.2f (objetivo %.1f, error %.2f) en %lu ms, se paso %.2f, correcciones %d\n",
                m.nombre, motivo, angulo(m), m.objetivo, m.objetivo - angulo(m), millis() - m.tIni,
                m.maxPasado, m.cambios);
}

void paso(Mot& m) {                      // se llama cada DT
  unsigned long ahora = millis();
  long c = leerCuentas(m);
  if (c != m.cuentaAnt) { m.cuentaAnt = c; m.ultCambioCuenta = ahora; }
  float ang = c * 360.0f / m.CPR;
  float vel = (ang - m.angAnt) / DT;     // grados/s
  m.angAnt = ang;
  m.velF = 0.8f * m.velF + 0.2f * vel;   // filtrada para que la D no meta ruido

  if (m.jogHasta) {
    if (ahora > m.jogHasta) { parar(m); m.jogHasta = 0; Serial.printf("%s: jog fin en %.2f grados (%ld cuentas)\n", m.nombre, ang, c); }
    return;
  }

  if (m.asentando && ahora - m.tLlegada > 300) {   // cuanto se ha movido por inercia
    m.asentando = false;
    Serial.printf("%s: quieto en %.2f (error final %.2f)\n", m.nombre, angulo(m), m.objetivo - angulo(m));
  }
  if (!m.activo) return;

  float e = m.objetivo - ang;
  if (!m.moviendo) {                     // llegado: freno; si se desvia (gravedad), vuelve
    if (m.sujetar && !m.asentando && fabs(e) > 2 * m.zm) {
      Serial.printf("%s: se ha desviado %.2f grados, corrijo\n", m.nombre, e);
      empezar(m, m.objetivo);
    }
    return;
  }

  // dentro de la zona muerta y casi quieto: llegado
  if (fabs(e) <= m.zm && fabs(m.velF) < 5) { terminar(m, "LLEGA", m.sujetar); return; }

  int dir = e > 0 ? 1 : -1;
  if (m.dirAnt != 0 && dir != m.dirAnt && fabs(e) > m.zm) {   // se ha pasado
    m.cambios++;
    if (fabs(e) > m.maxPasado) m.maxPasado = fabs(e);
    if (m.cambios > m.repMax) { terminar(m, "DEMASIADAS CORRECCIONES, suelto", false); return; }
  }
  m.dirAnt = dir;

  // velocidad maxima segun la zona (como ir_contando): rapida lejos, lenta al final o si ya se paso
  int vmax = (fabs(e) > m.zonaFreno && m.cambios == 0) ? m.vRap : m.vLen;
  vmax = max(vmax, (int)m.F);

  // PID (derivada sobre la medida: sin "patada" al cambiar el objetivo)
  float uSinI = m.Kp * e - m.Kd * m.velF;
  float uConI = uSinI + m.Ki * m.integral;
  if (fabs(uConI) < vmax || (uConI > 0) != (e > 0)) {        // anti-windup
    m.integral += e * DT;
    float limI = vmax / max(m.Ki, 0.001f);
    m.integral = constrain(m.integral, -limI, limI);
  }
  float u = uSinI + m.Ki * m.integral;

  int s = (int)u;
  if (s == 0) s = dir * (int)m.F;
  else if (abs(s) < m.F) s = (s > 0) ? (int)m.F : -(int)m.F;  // vencer el rozamiento
  s = constrain(s, -vmax, vmax);
  salida(m, s);

  if (ahora - m.ultCambioCuenta > 1000) { terminar(m, "ATASCADO o el encoder NO CUENTA, suelto", false); return; }
  if (ahora - m.tIni > 15000)           { terminar(m, "TIEMPO AGOTADO, suelto", false); return; }
}

void configurar(Mot& m) {
  m.vRap = 70; m.vLen = 35; m.zonaFreno = 15; m.zm = 2.0;
  m.limMin = -100; m.limMax = 100; m.freno = true; m.sujetar = true; m.repMax = 3;
  pinMode(m.pin1, OUTPUT); pinMode(m.pin2, OUTPUT);
  ledcAttach(m.pinPWM, 20000, 8);
  pinMode(m.encA, INPUT); pinMode(m.encB, INPUT);
  m.estado = (digitalRead(m.encA) << 1) | digitalRead(m.encB);
  salida(m, 0);
}

void mostrar(Mot& m) {
  Serial.printf("[%s] angulo %.2f  cuentas %ld  CPR %ld  objetivo %.1f  %s\n"
                "  PID kp %.3f ki %.3f kd %.3f f %.0f  zm %.2f | v %d vl %d zf %.1f | fr %d rep %d suj %d inv %d encinv %d lim %.0f..%.0f\n",
    m.nombre, angulo(m), leerCuentas(m), m.CPR, m.objetivo,
    m.moviendo ? "(moviendo)" : (m.activo ? "(sujetando)" : "(suelto)"),
    m.Kp, m.Ki, m.Kd, m.F, m.zm, m.vRap, m.vLen, m.zonaFreno,
    m.freno, m.repMax, m.sujetar, m.inv, m.encInv, m.limMin, m.limMax);
}

void setup() {
  Serial.begin(115200);
  pinMode(BASE_IN1, OUTPUT); pinMode(BASE_IN2, OUTPUT); pinMode(BASE_PWM, OUTPUT);
  digitalWrite(BASE_IN1, LOW); digitalWrite(BASE_IN2, LOW); digitalWrite(BASE_PWM, LOW);   // base apagada
  pinMode(STBY, OUTPUT); digitalWrite(STBY, HIGH);
  configurar(hombro);
  attachInterrupt(digitalPinToInterrupt(hombro.encA), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encB), isrHombro, CHANGE);
  delay(300);
  hombro.angAnt = angulo(hombro);
  Serial.println("\nPID DEL HOMBRO (contando + PID, zona muerta 2 grados). Pon el hombro en su marca, escribe z y luego 45. ? para ver todo.");
  mostrar(hombro);
}

String linea;
unsigned long ultLog = 0, proximo = 0;

void orden(String s) {
  s.trim(); if (!s.length()) return;
  char a[16] = ""; float x = 0, y = 0;
  int n = sscanf(s.c_str(), "%15s %f %f", a, &x, &y);
  String k = a;
  Mot& m = hombro;
  bool num = isdigit(a[0]) || ((a[0] == '-' || a[0] == '+' || a[0] == '.') && a[1]);
  if (num)               empezar(m, atof(a));
  else if (k == "r" && n >= 2) empezar(m, angulo(m) + x);
  else if (k == "z")     { ponerCuentas(m, 0); m.objetivo = 0; m.moviendo = false; Serial.printf("%s: cero aqui\n", m.nombre); }
  else if (k == "pos" && n >= 2) { ponerCuentas(m, lround(x * m.CPR / 360.0f)); m.objetivo = x; m.moviendo = false;
                                   Serial.printf("%s: ahora estoy en %.1f grados\n", m.nombre, x); }
  else if (k == "cal" && n >= 2 && x != 0) {
    long c = leerCuentas(m);
    if (labs(c) < 50) Serial.println("cal: casi no hay cuentas desde el cero. Haz z en la marca, gira el hombro y luego cal.");
    else { m.CPR = labs(lround(c * 360.0f / x)); m.angAnt = angulo(m);
           Serial.printf("CPR = %ld (%ld cuentas para %.1f grados). Apuntalo en el sketch.\n", m.CPR, c, x); }
  }
  else if (k == "p")     { m.activo = m.moviendo = false; m.jogHasta = 0; m.sujetar = false; salida(m, 0);
                           Serial.println("PARADO y suelto (suj desactivado; suj 1 para volver a sujetar)"); }
  else if (k == "j" && n >= 2) { m.activo = m.moviendo = false; salida(m, (int)x); m.jogHasta = millis() + (n >= 3 ? (unsigned long)y : 300UL); }
  else if (k == "v" && n >= 2)   m.vRap = constrain((int)x, 0, 255);
  else if (k == "vl" && n >= 2)  m.vLen = constrain((int)x, 0, 255);
  else if (k == "zf" && n >= 2)  m.zonaFreno = x;
  else if (k == "kp" && n >= 2)  m.Kp = x;
  else if (k == "ki" && n >= 2)  { m.Ki = x; m.integral = 0; }
  else if (k == "kd" && n >= 2)  m.Kd = x;
  else if (k == "f" && n >= 2)   m.F = constrain(x, 0, 255);
  else if ((k == "zm" || k == "tol") && n >= 2) m.zm = fabs(x);
  else if (k == "fr" && n >= 2)  m.freno = x != 0;
  else if (k == "rep" && n >= 2) m.repMax = (int)x;
  else if (k == "suj" && n >= 2) { m.sujetar = x != 0;
                                   if (m.sujetar && !m.activo) { m.objetivo = angulo(m); m.activo = true; m.moviendo = false; } }
  else if (k == "cpr" && n >= 2) { float ang = angulo(m); m.CPR = labs((long)x); m.angAnt = angulo(m);
                                   Serial.printf("CPR %ld (antes %.1f grados, ahora %.1f)\n", m.CPR, ang, angulo(m)); }
  else if (k == "inv")    { m.inv = !m.inv; salida(m, 0); m.activo = m.moviendo = false; }
  else if (k == "encinv") { m.encInv = !m.encInv; noInterrupts(); m.cuentas = -m.cuentas; interrupts(); m.angAnt = angulo(m); m.activo = m.moviendo = false; salida(m, 0); }
  else if (k == "lim" && n >= 3) { m.limMin = min(x, y); m.limMax = max(x, y); }
  else if (k == "log" && n >= 2) logOn = x != 0;
  else if (k == "n")  Serial.printf("hombro %ld cuentas (%lu invalidos)\n", leerCuentas(m), (unsigned long)m.invalidos);
  else if (k == "?")  mostrar(m);
  else if (k == "st") Serial.printf("S,%.2f,%.2f,%d,%d\n", angulo(m), m.objetivo, m.pwmAct, (int)(m.moviendo || m.jogHasta));
  else { Serial.println("No entiendo. Escribe ? (ordenes al principio del sketch)"); return; }
  if (k == "v" || k == "vl" || k == "zf" || k == "kp" || k == "ki" || k == "kd" || k == "f" || k == "zm" || k == "tol" ||
      k == "fr" || k == "rep" || k == "suj" || k == "inv" || k == "encinv" || k == "lim") mostrar(m);
}

void loop() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { orden(linea); linea = ""; }
    else linea += ch;
  }
  if ((long)(micros() - proximo) >= 0) {             // PID a ritmo fijo de 200 Hz
    proximo += (unsigned long)(DT * 1e6);
    if ((long)(micros() - proximo) > 50000) proximo = micros();   // si se ha retrasado mucho, resincroniza
    paso(hombro);
  }
  if (logOn && millis() - ultLog >= 50) {
    ultLog = millis();
    if (hombro.moviendo || hombro.jogHasta)
      Serial.printf("L,%lu,%.2f,%.1f,%d\n", millis() - hombro.tIni, angulo(hombro), hombro.objetivo, hombro.pwmAct);
  }
}
