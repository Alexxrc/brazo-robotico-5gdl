// mando_brazo.ino — control del brazo con un mando de PS4 (Bluepad32) Y desde el dashboard (USB).
// PID en la BASE y en el HOMBRO (cada uno se puede pasar a "contando", sin PID, para comparar).
// Servos (codo, muneca, pinza) con su propio control interno.
// Placa: Tools > Board > esp32_bluepad32 > "ESP32 Dev Module" (NO la del paquete esp32 normal).
// Monitor serie a 115200 con "Newline". Para el dashboard: cierra el monitor serie y abre dashboard_mando.
//
// MANDO:
//   Joystick izquierdo  <->  BASE      (motor DC: con PID el joystick mueve el OBJETIVO y el PID lo sigue)
//   Joystick izquierdo  ^v   HOMBRO    (motor DC: igual)
//   Joystick derecho    ^v   CODO      (servo)
//   Joystick derecho    <->  MUNECA    (servo)
//   L2 (mantener)            abrir la PINZA     R2 (mantener)   cerrar la PINZA
//   OPTIONS                  PID on/off en base y hombro a la vez (sin PID: lazo abierto con el joystick y
//                            "contando" con el dashboard, como ir_contando)
//   Al soltar el joystick, base y hombro SE QUEDAN donde estan (el hombro, sujeto contra la gravedad).
//   Si el mando se desconecta, los motores DC se frenan y se sueltan.
//   El mando y el dashboard se pueden usar a la vez: el que mueva el ultimo, manda.
// Emparejar el mando: mantener SHARE + PS hasta que la luz parpadee rapido.
// Conexiones: las mismas que brazo_2dc_3servos (encoder base D34/D35, hombro D36 = VP / D39 = VN).
//
// MUY IMPORTANTE: al encender, la posicion de la base y del hombro es el CERO (brazo recto hacia arriba).
// Enciende con el brazo en su marca (o pulsa "fijar cero" en el dashboard / escribe "z").
//
// ORDENES POR SERIE (las usa el dashboard; tambien se pueden escribir a mano).
// Donde pone [b|h], sin letra se aplica al HOMBRO (kp 10 = hombro, kp b 10 = base).
//   b 30  h -20  c 45  m 0  pz 15   llevar cada articulacion a esos grados
//                 (con PID: objetivo con rampa de VEL grados/s; sin PID: "contando", rapido y luego lento)
//   casa          todo a 0 (menos la pinza)
//   p             PARAR: frena los DC y los suelta (los servos se quedan donde estan)
//   z             base y hombro: la posicion actual es 0      z b / z h  solo uno
//   st            S,b,h,c,m,pz, ob,oh,oc,om,opz, activaB,activoH, pidH,mando, cuentasB,cuentasH, pwmB,pwmH, pidB
//   pid 1 / pid 0       PID en base y hombro / "contando" en los dos      pid b 0, pid h 1   uno solo
//   kp ki kd [b|h] X    ganancias          f [b|h] 24   PWM minimo (rozamiento)
//   zm [b|h] 2          zona muerta del PID en grados
//   vel [b|h] 40        velocidad del objetivo con PID (grados/s)
//   v vl zf tol [b|h]   modo contando: PWM rapido, PWM lento, zona de frenado y tolerancia (grados)
//   cpr [b|h] N         cuentas por vuelta      cal [b|h] 90  has girado 90 grados REALES desde el cero: recalcula el CPR
//   inv [b|h] [0|1]     invierte el motor       encinv [b|h] [0|1]  invierte el signo del encoder (sin numero: cambia)
//   log 1 / log 2 / log 0   L,ms,angB,objB,pwmB,angH,objH,pwmH cada 20 ms / cada 10 ms / nada (ensayos y gemelo)
//   u [b|h] 80          PWM en lazo abierto (respeta el rango); si no llega otra "u" en 250 ms, frena. Para el gemelo
//   par                 PAR,eje,cpr,inv,encinv,kp,ki,kd,f,zm,vel,v,vl,zf,tol de base y hombro
//   par b kp ki kd f zm vel v vl zf tol    pone todo eso de golpe (lo usa el dashboard); luego "guardar"
//   guardar             guarda en el ESP32 CPR, sentidos, ganancias y modo contando (se cargan al encender)
//   n                   cuentas crudas y saltos invalidos      ?   ver todo
//   --- RANGOS (se guardan en el ESP32 y se recuerdan al apagar; valen para el mando y el dashboard)
//   lim h -30 95  rango de una articulacion en grados (b, h, c, m, pz)
//   lim           ver todos los rangos (linea LIM,bmin,bmax,hmin,hmax,cmin,cmax,mmin,mmax,pzmin,pzmax)
//   limaqui b min la posicion ACTUAL de la base es su minimo    limaqui c max  la del codo es su maximo...
//   limreset      vuelve a los rangos por defecto
//   Los rangos de base y hombro cuentan desde el CERO: enciende siempre con el brazo en su marca.
//   Cerca del final del rango (ZONA_LENTA grados) el motor va despacio con el mando, y no deja pasar del limite.

#include <Bluepad32.h>
#include <Preferences.h>   // calibracion del hombro (de ensayo_hombro) y rangos de las articulaciones
#include <esp_arduino_version.h>

// ---------------- un motor DC con encoder (base u hombro). Va arriba del todo por los prototipos del IDE.
struct Eje {
  const char* nombre;
  int pinPWM, canal, in1, in2;
  volatile long* cuentas;
  long CPR;
  bool inv;
  float* LIM;
  // PID
  float Kp, Ki, Kd, FMIN, ZM, vel;     // vel = grados/s del objetivo (rampa)
  int pwmMov, pwmSujetar;              // PWM maximo moviendose / sujetando
  // contando (sin PID)
  int vRap, vLen; float zf, tol;
  bool pid;                            // true = PID, false = contando
  // estado
  bool activo, enZona, rampa, joy;
  float obj, objFin, integral, angAnt, velF;
  unsigned long tSinContar, tLejos, tReves, tAsentar;
  long cuentaAnt;
  int pwm, cambios, dirAnt;
  int uAbierto; unsigned long tU;      // orden "u": PWM en lazo abierto (identificacion del gemelo)
};

// ---------------- pines
const int STBY = 19;
const int B_PWM = 25, B_IN1 = 26, B_IN2 = 27;   // base
const int B_ENC_A = 34, B_ENC_B = 35;           // encoder de la base
const int H_PWM = 14, H_IN1 = 13, H_IN2 = 4;    // hombro
const int H_ENC_A = 36, H_ENC_B = 39;           // encoder del hombro (VP / VN)
const int P_CODO = 23, P_MUNECA = 18, P_PINZA = 17;

// ---------------- ajustes (cambialos a tu gusto)
const int   PWM_MAX_BASE = 130;     // fuerza maxima de la base con el joystick en lazo abierto (0..255)
const int   PWM_MAX_HOMBRO = 160;   // fuerza maxima del hombro con el joystick en lazo abierto
const int   PWM_MIN = 45;           // por debajo de esto el motor no se mueve: se empieza aqui (lazo abierto)
const float ADELANTO_MAX = 10;      // con PID, el objetivo no se adelanta al motor real mas de esto (grados)
const float VEL_SERVO = 120;        // grados/s de los servos (joystick a tope o dashboard)
const int   ZONA_MUERTA = 60;       // de 512: evita que se mueva solo con el joystick suelto
const float VEL_PINZA = 60;         // grados/s de la pinza
// Si una articulacion va al reves con el MANDO, cambia su 1 por -1 (no afecta al dashboard):
const int SG_BASE = 1, SG_HOMBRO = 1, SG_CODO = 1, SG_MUNECA = 1;

// ---------------- rangos (grados). Por defecto: los medidos en el brazo real el 14-dic.
// Los buenos se ponen con "lim"/"limaqui" (o desde el dashboard) y se guardan en el ESP32.
float LIM_B[2] = {-178.5, 135.7}, LIM_H[2] = {-85, 86.9}, LIM_C[2] = {-90, 65}, LIM_M[2] = {-90, 90};
float LIM_PZ[2] = {0, 30};          // pinza: 0 = cerrada, nunca mas de 35
const float LIM_DEF[10] = {-178.5, 135.7, -85, 86.9, -90, 65, -90, 90, 0, 30};
const float ZONA_LENTA = 15;        // grados antes del final del rango en los que los DC van despacio (con el mando)

// ---------------- encoders (cuadratura x4 con tabla)
const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
volatile long cuentasH = 0, cuentasB = 0;
volatile uint8_t estH = 0, estB = 0;
volatile uint32_t invalidosH = 0, invalidosB = 0;
volatile bool hEncInv = false, bEncInv = false;
void IRAM_ATTR isrHombro() {
  uint8_t ab = (digitalRead(H_ENC_A) << 1) | digitalRead(H_ENC_B);
  uint8_t i = (estH << 2) | ab;
  if (ab != estH && TABLA[i] == 0) invalidosH++;
  cuentasH += hEncInv ? -TABLA[i] : TABLA[i];
  estH = ab;
}
void IRAM_ATTR isrBase() {
  uint8_t ab = (digitalRead(B_ENC_A) << 1) | digitalRead(B_ENC_B);
  uint8_t i = (estB << 2) | ab;
  if (ab != estB && TABLA[i] == 0) invalidosB++;
  cuentasB += bEncInv ? -TABLA[i] : TABLA[i];
  estB = ab;
}

// ---------------- los dos ejes (CPR provisionales: el del hombro se toma de ensayo_hombro si se ha guardado)
//   nombre    PWM    canal IN1     IN2     cuentas    CPR    inv    LIM    Kp     Ki    Kd     F   ZM   vel  pwmMov pwmSuj  vRap vLen zf  tol  pid
Eje base   = {"base",   B_PWM, 0, B_IN1, B_IN2, &cuentasB, 11880, false, LIM_B, 13.31, 0.53, 0.341, 24, 1.0, 40, 130, 90,   90,  45,  15, 1.5, true};
Eje hombro = {"hombro", H_PWM, 1, H_IN1, H_IN2, &cuentasH, 22000, false, LIM_H, 13.31, 0.53, 0.341, 24, 2.0, 40, 160, 90,   70,  35,  15, 2.0, true};
bool logOn = false;
int  logMs = 20;                    // log 1 = cada 20 ms, log 2 = cada 10 ms (identificacion)
const float DT = 0.005;             // control de los DC a 200 Hz

// ---------------- PWM (vale para el nucleo 2.x y 3.x)
#if ESP_ARDUINO_VERSION_MAJOR >= 3
void pwmAttach(int pin, int canal, int freq, int bits) { ledcAttach(pin, freq, bits); }
void pwmWrite(int pin, int canal, uint32_t v) { ledcWrite(pin, v); }
#else
void pwmAttach(int pin, int canal, int freq, int bits) { ledcSetup(canal, freq, bits); ledcAttachPin(pin, canal); }
void pwmWrite(int pin, int canal, uint32_t v) { ledcWrite(canal, v); }
#endif
// canales (solo se usan con el nucleo 2.x): 0/1 los DC a 20 kHz; 2..4 los servos a 50 Hz (otro timer)
const int CH_CODO = 2, CH_MUNECA = 3, CH_PINZA = 4;

void motor(int pwm, int ch, int in1, int in2, int v) {   // v con signo; 0 = freno
  v = constrain(v, -255, 255);
  if (v == 0) { digitalWrite(in1, HIGH); digitalWrite(in2, HIGH); pwmWrite(pwm, ch, 255); }
  else { digitalWrite(in1, v > 0); digitalWrite(in2, v < 0); pwmWrite(pwm, ch, abs(v)); }
}
void salida(Eje& e, int v) { e.pwm = v; motor(e.pinPWM, e.canal, e.in1, e.in2, e.inv ? -v : v); }

// joystick (-511..512) -> PWM con zona muerta y arranque en PWM_MIN
int aPWM(int eje, int pwmMax) {
  if (abs(eje) < ZONA_MUERTA) return 0;
  float f = (abs(eje) - ZONA_MUERTA) / float(512 - ZONA_MUERTA);   // 0..1
  int v = PWM_MIN + f * (pwmMax - PWM_MIN);
  return eje > 0 ? v : -v;
}
// joystick -> -1..1 con zona muerta
float aVel(int eje) {
  if (abs(eje) < ZONA_MUERTA) return 0;
  float f = (abs(eje) - ZONA_MUERTA) / float(512 - ZONA_MUERTA);
  return eje > 0 ? min(f, 1.0f) : -min(f, 1.0f);
}
// lazo abierto: no deja pasar del rango y frena poco a poco en los ultimos ZONA_LENTA grados
int limitarPWM(int v, float ang, const float* L) {
  if (v == 0) return 0;
  float queda = v > 0 ? L[1] - ang : ang - L[0];     // grados que quedan hasta el limite en ese sentido
  if (queda <= 0) return 0;
  if (queda < ZONA_LENTA) {
    int vmax = PWM_MIN + (int)((abs(v) - PWM_MIN) * queda / ZONA_LENTA);
    if (abs(v) > vmax) v = v > 0 ? vmax : -vmax;
  }
  return v;
}
// acerca "x" a "obj" como mucho "paso"
float acercar(float x, float obj, float paso) { return x < obj ? min(x + paso, obj) : max(x - paso, obj); }

long leer(Eje& e) { noInterrupts(); long c = *e.cuentas; interrupts(); return c; }
float angulo(Eje& e) { return leer(e) * 360.0f / e.CPR; }

// ---------------- control de un eje
void enganchar(Eje& e) {             // el objetivo pasa a ser donde esta ahora (sin saltos) y lo sujeta
  e.obj = e.objFin = angulo(e); e.angAnt = e.obj; e.integral = 0; e.velF = 0;
  e.enZona = true; e.rampa = false; e.cambios = 0; e.dirAnt = 0;
  e.tSinContar = e.tLejos = e.tReves = millis(); e.cuentaAnt = leer(e);
  e.activo = true;
}
void soltar(Eje& e, const char* motivo) {
  if (e.activo && motivo) Serial.printf("%s: %s. Suelto.\n", e.nombre, motivo);
  e.activo = false; e.rampa = false; e.integral = 0; e.tU = 0; salida(e, 0);   // freno en corto
}
void ir(Eje& e, float a) {
  e.tU = 0;
  if (!e.activo) enganchar(e);
  e.objFin = constrain(a, e.LIM[0], e.LIM[1]);
  if (e.pid) e.rampa = true;                        // con PID: el objetivo avanza con rampa
  else {                                            // contando: va directo (rapido y luego lento)
    e.obj = e.objFin; e.rampa = false;
    e.enZona = fabs(e.obj - angulo(e)) <= e.tol; e.cambios = 0; e.dirAnt = 0;
    e.tSinContar = e.tReves = millis(); e.cuentaAnt = leer(e);
  }
}
void ponerModo(Eje& e, bool pid) {
  e.pid = pid;
  bool estaba = e.activo; soltar(e, nullptr);
  if (estaba) enganchar(e);
  Serial.printf("%s: %s\n", e.nombre, pid ? "PID" : "SIN PID (contando)");
}

void paso(Eje& e) {                  // cada DT
  unsigned long ahora = millis();
  long c = leer(e);
  float ang = c * 360.0f / e.CPR;
  float vel = (ang - e.angAnt) / DT;
  e.angAnt = ang;
  e.velF = 0.8f * e.velF + 0.2f * vel;   // filtrada para que la D no meta ruido
  if (e.tU) {                          // lazo abierto con "u": si no llega otra orden en 250 ms, frena
    if (ahora - e.tU < 250) salida(e, limitarPWM(e.uAbierto, ang, e.LIM));
    else { e.tU = 0; salida(e, 0); }
    return;
  }
  if (!e.activo || (e.joy && !e.pid)) return;
  float err = e.obj - ang;
  int s;

  if (e.pid) {
    bool mov = e.joy || e.rampa;
    // zona muerta con histeresis: entra con |err| <= zm y casi quieto; sale si |err| > 2*zm o si se mueve el objetivo
    if (e.enZona) {
      if (fabs(err) > 2 * e.ZM || (mov && fabs(err) > e.ZM)) { e.enZona = false; e.integral = 0; e.tSinContar = e.tReves = ahora; e.cuentaAnt = c; }
      else { salida(e, 0); e.tLejos = ahora; return; }
    } else if (!mov && fabs(err) <= e.ZM && fabs(e.velF) < 5) {
      // dentro de la zona muerta: el PID sigue afinando un poco (hasta zm/4 o 400 ms) y luego frena
      if (e.tAsentar == 0) e.tAsentar = ahora;
      if (fabs(err) <= e.ZM * 0.25f || ahora - e.tAsentar > 400) {
        e.enZona = true; e.tAsentar = 0; e.integral = 0; salida(e, 0); e.tLejos = ahora; return;
      }
    } else e.tAsentar = 0;
    int vmax = max(mov ? e.pwmMov : e.pwmSujetar, (int)e.FMIN);
    // PID (derivada sobre la medida: sin "patada" al mover el objetivo)
    float uSinI = e.Kp * err - e.Kd * e.velF;
    float uConI = uSinI + e.Ki * e.integral;
    if (fabs(uConI) < vmax || (uConI > 0) != (err > 0)) {   // anti-windup
      e.integral += err * DT;
      float limI = vmax / max(e.Ki, 0.001f);
      e.integral = constrain(e.integral, -limI, limI);
    }
    s = (int)(uSinI + e.Ki * e.integral);
    if (abs(s) < e.FMIN) s = (err > 0) ? (int)e.FMIN : -(int)e.FMIN;   // vencer el rozamiento
    s = constrain(s, -vmax, vmax);
    if (mov || fabs(err) < 3) e.tLejos = ahora;
  } else {
    // CONTANDO (sin PID, como ir_contando): rapido lejos, lento en la zona de frenado, freno dentro de la tolerancia
    if (e.enZona) {
      if (fabs(err) > 2 * e.tol) { e.enZona = false; e.cambios = 0; e.dirAnt = 0; e.tSinContar = e.tReves = ahora; e.cuentaAnt = c; }
      else { salida(e, 0); return; }
    } else if (fabs(err) <= e.tol) { e.enZona = true; salida(e, 0); return; }
    int dir = err > 0 ? 1 : -1;
    if (e.dirAnt != 0 && dir != e.dirAnt && ++e.cambios > 4) {   // se pasa una y otra vez: se queda ahi
      e.enZona = true; salida(e, 0); Serial.printf("%s: se queda en %.1f (objetivo %.1f)\n", e.nombre, ang, e.obj); return;
    }
    e.dirAnt = dir;
    s = dir * ((fabs(err) > e.zf && e.cambios == 0) ? e.vRap : e.vLen);
    e.tLejos = ahora;
  }
  salida(e, s);

  // protecciones (los dos modos): si algo va mal, se suelta
  if (c != e.cuentaAnt) { e.cuentaAnt = c; e.tSinContar = ahora; }
  if (!(e.velF * err < 0 && fabs(e.velF) > 15)) e.tReves = ahora;   // se mueve en contra de donde lo empuja
  if (ahora - e.tSinContar > 1000)  soltar(e, "ATASCADO o el encoder NO CUENTA");
  else if (ahora - e.tReves > 600)  soltar(e, "va AL REVES (prueba 'inv' del eje)");
  else if (ahora - e.tLejos > 3000) soltar(e, "no consigue llegar al objetivo (sube f o ki)");
}

// mando sobre un eje: vj = -1..1 (PID: mueve el objetivo), vAbierto = PWM en lazo abierto (sin PID)
void mandoEje(Eje& e, float vj, int vAbierto, float dt) {
  if (e.pid) {
    e.joy = vj != 0;
    if (e.joy) {
      if (!e.activo) enganchar(e);
      e.rampa = false;                                   // el mando manda sobre el dashboard
      float ang = angulo(e);
      e.obj += vj * e.vel * dt;
      e.obj = constrain(e.obj, ang - ADELANTO_MAX, ang + ADELANTO_MAX);   // no se escapa del real
      e.obj = e.objFin = constrain(e.obj, e.LIM[0], e.LIM[1]);
    }
  } else {
    if (vAbierto != 0) { e.joy = true; e.activo = false; salida(e, limitarPWM(vAbierto, angulo(e), e.LIM)); }
    else if (e.joy)    { e.joy = false; salida(e, 0); enganchar(e); }   // al soltar: se queda ahi
  }
}

// ---------------- servos: valor actual (lo que se manda) y objetivo; el actual va hacia el objetivo
float codo = 0, muneca = 0, pinza = 0, codoObj = 0, munecaObj = 0, pinzaObj = 0;
void escribirServo(int pin, int ch, float us) { us = constrain(us, 500, 2500); pwmWrite(pin, ch, (uint32_t)(us / 20000.0f * 16383)); }
void ponerServos() {
  escribirServo(P_CODO,   CH_CODO,   1500 + codo * 11.11f);
  escribirServo(P_MUNECA, CH_MUNECA, 1500 + muneca * 11.11f);
  escribirServo(P_PINZA,  CH_PINZA,  500 + constrain(pinza, 0.0f, 35.0f) * 11.11f);   // 0 = cerrada
}

// ---------------- mando
ControllerPtr mando = nullptr;
unsigned long ultimoDato = 0;
bool mandoVivo = false;

void alConectar(ControllerPtr c) {
  if (mando == nullptr) { mando = c; Serial.println("Mando conectado."); }
  else Serial.println("Ya hay un mando conectado: ignoro el otro.");
}
void pararDC() { base.joy = hombro.joy = false; soltar(base, nullptr); soltar(hombro, nullptr); }
void alDesconectar(ControllerPtr c) {
  if (c == mando) { mando = nullptr; mandoVivo = false; pararDC(); Serial.println("Mando DESCONECTADO: motores frenados."); }
}

// ---------------- rangos: guardar / cargar (Preferences, espacio "rangos"; el del hombro tambien en "hombro" para ensayo_hombro)
float* rango(int i) { float* L[5] = {LIM_B, LIM_H, LIM_C, LIM_M, LIM_PZ}; return &L[i / 2][i % 2]; }
const char* CLAVES[10] = {"b0", "b1", "h0", "h1", "c0", "c1", "m0", "m1", "pz0", "pz1"};
void guardarRangos() {
  Preferences pr; pr.begin("rangos", false);
  for (int i = 0; i < 10; i++) pr.putFloat(CLAVES[i], *rango(i));
  pr.end();
  pr.begin("hombro", false); pr.putFloat("limlo", LIM_H[0]); pr.putFloat("limhi", LIM_H[1]); pr.end();
}
void cargarRangos() {
  Preferences pr;
  pr.begin("hombro", true);                                   // rango del hombro guardado por ensayo_hombro
  if (pr.isKey("limlo")) { LIM_H[0] = pr.getFloat("limlo", LIM_H[0]); LIM_H[1] = pr.getFloat("limhi", LIM_H[1]); }
  pr.end();
  pr.begin("rangos", true);
  bool hay = pr.isKey("b0");
  if (hay) for (int i = 0; i < 10; i++) *rango(i) = pr.getFloat(CLAVES[i], *rango(i));
  pr.end();
  Serial.println(hay ? "Rangos guardados cargados." : "Sin rangos guardados: uso los de por defecto.");
}
void imprimirRangos() {
  Serial.printf("LIM,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f\n",
    LIM_B[0], LIM_B[1], LIM_H[0], LIM_H[1], LIM_C[0], LIM_C[1], LIM_M[0], LIM_M[1], LIM_PZ[0], LIM_PZ[1]);
}
// tras cambiar un rango: los objetivos que se hayan quedado fuera vuelven dentro (los servos van despacio, con su rampa)
void aplicarRangos() {
  codoObj = constrain(codoObj, LIM_C[0], LIM_C[1]); munecaObj = constrain(munecaObj, LIM_M[0], LIM_M[1]);
  pinzaObj = constrain(pinzaObj, LIM_PZ[0], LIM_PZ[1]);
  Eje* E[2] = {&base, &hombro};
  for (Eje* e : E) if (e->activo) ir(*e, e->objFin);
}
float* limitesDe(const char* k) {
  if (!strcmp(k, "b"))  return LIM_B;
  if (!strcmp(k, "h"))  return LIM_H;
  if (!strcmp(k, "c"))  return LIM_C;
  if (!strcmp(k, "m"))  return LIM_M;
  if (!strcmp(k, "pz")) return LIM_PZ;
  return nullptr;
}
float posicionActual(const char* k) {
  if (!strcmp(k, "b")) return angulo(base);
  if (!strcmp(k, "h")) return angulo(hombro);
  if (!strcmp(k, "c")) return codo;
  if (!strcmp(k, "m")) return muneca;
  return pinza;
}

// ---------------- parametros de base y hombro: se guardan en el ESP32 con "guardar" (espacio "brazo")
void imprimirParEje(const char* k, Eje& e, bool encInv) {
  Serial.printf("PAR,%s,%ld,%d,%d,%.4f,%.4f,%.4f,%.1f,%.2f,%.1f,%d,%d,%.1f,%.2f\n", k, e.CPR, (int)e.inv, (int)encInv,
                e.Kp, e.Ki, e.Kd, e.FMIN, e.ZM, e.vel, e.vRap, e.vLen, e.zf, e.tol);
}
void imprimirPar() { imprimirParEje("b", base, bEncInv); imprimirParEje("h", hombro, hEncInv); }
void guardarParEje(Preferences& pr, const char* k, Eje& e, bool encInv) {
  char c[16];
  #define PONF(n, v) snprintf(c, sizeof c, "%s_%s", k, n); pr.putFloat(c, v)
  PONF("cpr", e.CPR); PONF("inv", e.inv); PONF("enc", encInv); PONF("kp", e.Kp); PONF("ki", e.Ki); PONF("kd", e.Kd);
  PONF("f", e.FMIN); PONF("zm", e.ZM); PONF("vel", e.vel); PONF("v", e.vRap); PONF("vl", e.vLen); PONF("zf", e.zf); PONF("tol", e.tol);
  #undef PONF
}
void guardarPar() {
  Preferences pr; pr.begin("brazo", false);
  guardarParEje(pr, "b", base, bEncInv); guardarParEje(pr, "h", hombro, hEncInv);
  pr.putFloat("ok", 1); pr.end();
  pr.begin("hombro", false); pr.putLong("cpr", hombro.CPR); pr.putBool("inv", hombro.inv); pr.putBool("encinv", hEncInv); pr.end();
}
void cargarParEje(Preferences& pr, const char* k, Eje& e, volatile bool& encInv) {
  char c[16];
  #define TOMF(n) (snprintf(c, sizeof c, "%s_%s", k, n), pr.getFloat(c, 0))
  e.CPR = lround(TOMF("cpr")); e.inv = TOMF("inv") != 0; encInv = TOMF("enc") != 0;
  e.Kp = TOMF("kp"); e.Ki = TOMF("ki"); e.Kd = TOMF("kd"); e.FMIN = TOMF("f"); e.ZM = TOMF("zm"); e.vel = TOMF("vel");
  e.vRap = (int)TOMF("v"); e.vLen = (int)TOMF("vl"); e.zf = TOMF("zf"); e.tol = TOMF("tol");
  #undef TOMF
}
void cargarPar() {
  Preferences pr; pr.begin("brazo", true);
  if (pr.isKey("ok")) { cargarParEje(pr, "b", base, bEncInv); cargarParEje(pr, "h", hombro, hEncInv); Serial.println("Parametros guardados cargados."); }
  pr.end();
}

// ---------------- ordenes por serie
void mostrarEje(Eje& e) {
  Serial.printf("[%s] %s %s  angulo %.2f  objetivo %.2f  cuentas %ld  CPR %ld  inv %d  lim %.1f..%.1f\n"
                "  PID kp %.3f ki %.3f kd %.3f f %.0f zm %.2f vel %.0f | contando v %d vl %d zf %.0f tol %.2f\n",
    e.nombre, e.pid ? "PID" : "CONTANDO", e.activo ? (e.enZona ? "(quieto)" : "(moviendo)") : "(suelto)",
    angulo(e), e.obj, leer(e), e.CPR, e.inv, e.LIM[0], e.LIM[1], e.Kp, e.Ki, e.Kd, e.FMIN, e.ZM, e.vel, e.vRap, e.vLen, e.zf, e.tol);
}
void mostrar() {
  mostrarEje(base); mostrarEje(hombro);
  Serial.printf("[servos] codo %.1f  muneca %.1f  pinza %.1f   mando %s   encinv b %d h %d\n",
                codo, muneca, pinza, mandoVivo ? "conectado" : "no", (int)bEncInv, (int)hEncInv);
}

String linea;
void orden(String s) {
  s.trim(); if (!s.length()) return;
  char a[16] = "", t1[16] = "", t2[16] = "", t3[16] = "";
  int n = sscanf(s.c_str(), "%15s %15s %15s %15s", a, t1, t2, t3);
  String k = a;
  bool deB = !strcmp(t1, "b"), deH = !strcmp(t1, "h");          // "kp b 10", "inv b"...
  Eje& e = deB ? base : hombro;                                  // sin letra: el hombro
  const char* sn = (deB || deH) ? t2 : t1;                       // el numero
  bool hayNum = (deB || deH) ? n >= 3 : n >= 2;
  float x = atof(sn);

  if (k == "st") {
    Serial.printf("S,%.2f,%.2f,%.1f,%.1f,%.1f,%.2f,%.2f,%.1f,%.1f,%.1f,%d,%d,%d,%d,%ld,%ld,%d,%d,%d\n",
      angulo(base), angulo(hombro), codo, muneca, pinza, base.objFin, hombro.objFin, codoObj, munecaObj, pinzaObj,
      (int)base.activo, (int)hombro.activo, (int)hombro.pid, (int)mandoVivo, leer(base), leer(hombro),
      base.pwm, hombro.pwm, (int)base.pid);
    return;
  }
  if (k == "b" && n >= 2)       { ir(base, atof(t1)); return; }
  if (k == "h" && n >= 2)       { ir(hombro, atof(t1)); return; }
  if (k == "c" && n >= 2)       { codoObj = constrain(atof(t1), LIM_C[0], LIM_C[1]); return; }
  if (k == "m" && n >= 2)       { munecaObj = constrain(atof(t1), LIM_M[0], LIM_M[1]); return; }
  if (k == "pz" && n >= 2)      { pinzaObj = constrain(atof(t1), LIM_PZ[0], LIM_PZ[1]); return; }
  if (k == "casa")              { ir(base, 0); ir(hombro, 0); codoObj = munecaObj = 0; return; }
  if (k == "p")                 { pararDC(); Serial.println("PARADO: DC frenados y sueltos."); return; }
  if (k == "z") {
    if (!deH) { noInterrupts(); cuentasB = 0; interrupts(); bool a = base.activo; soltar(base, nullptr); if (a) enganchar(base); }
    if (!deB) { noInterrupts(); cuentasH = 0; interrupts(); bool a = hombro.activo; soltar(hombro, nullptr); if (a) enganchar(hombro); }
    Serial.println(deB ? "Base: cero aqui." : deH ? "Hombro: cero aqui." : "Base y hombro: cero aqui.");
    return;
  }
  if (k == "log" && n >= 2)      { logOn = atof(t1) != 0; logMs = atof(t1) >= 2 ? 10 : 20; return; }
  if (k == "u" && hayNum)        { e.activo = false; e.rampa = false; e.joy = false; e.uAbierto = constrain((int)x, -255, 255);
                                   e.tU = millis(); if (!e.tU) e.tU = 1; return; }
  if (k == "par" && (deB || deH)) {                 // par b kp ki kd f zm vel v vl zf tol  (todo de una vez, sin texto)
    float v[10]; int m = sscanf(s.c_str(), "%*s %*s %f %f %f %f %f %f %f %f %f %f", &v[0], &v[1], &v[2], &v[3], &v[4], &v[5], &v[6], &v[7], &v[8], &v[9]);
    if (m != 10) { Serial.println("par b kp ki kd f zm vel v vl zf tol (10 numeros)"); return; }
    e.Kp = v[0]; e.Ki = v[1]; e.integral = 0; e.Kd = v[2]; e.FMIN = constrain(v[3], 0, 255); e.ZM = fabs(v[4]);
    e.vel = constrain(fabs(v[5]), 1, 200); e.vRap = constrain((int)v[6], 0, 255); e.vLen = constrain((int)v[7], 0, 255);
    e.zf = fabs(v[8]); e.tol = max(fabsf(v[9]), 0.1f);
    imprimirParEje(deB ? "b" : "h", e, deB ? bEncInv : hEncInv); return;
  }
  if (k == "par")                { imprimirPar(); return; }
  if (k == "guardar")            { guardarPar(); Serial.println("Parametros guardados en el ESP32."); imprimirPar(); return; }
  if (k == "lim" && n == 1)      { imprimirRangos(); return; }
  if (k == "limreset")           { for (int i = 0; i < 10; i++) *rango(i) = LIM_DEF[i]; aplicarRangos(); guardarRangos();
                                   Serial.println("Rangos por defecto."); imprimirRangos(); return; }
  if ((k == "lim" && n >= 4) || (k == "limaqui" && n >= 3)) {
    float* L = limitesDe(t1);
    if (!L) { Serial.println("lim: articulacion b, h, c, m o pz"); return; }
    float lo, hi;
    if (k == "lim") { lo = min(atof(t2), atof(t3)); hi = max(atof(t2), atof(t3)); }
    else {
      float aqui = posicionActual(t1);
      bool esMin = !strcmp(t2, "min");
      if (!esMin && strcmp(t2, "max")) { Serial.println("limaqui: pon min o max (limaqui b min)"); return; }
      lo = esMin ? aqui : L[0]; hi = esMin ? L[1] : aqui;
      if (lo >= hi) { Serial.printf("limaqui: %.1f no vale como %s (el otro extremo es %.1f)\n", aqui, t2, esMin ? L[1] : L[0]); return; }
    }
    if (hi - lo < 1) { Serial.println("lim: el rango tiene que ser de al menos 1 grado"); return; }
    if (L == LIM_PZ) { lo = max(lo, 0.0f); hi = min(hi, 35.0f); }
    L[0] = lo; L[1] = hi;
    aplicarRangos(); guardarRangos();
    Serial.printf("Rango %s: %.1f .. %.1f (guardado)\n", t1, L[0], L[1]);
    imprimirRangos();
    return;
  }
  if (k == "pid" && hayNum) {
    bool on = x != 0;
    if (!deH) ponerModo(base, on);
    if (!deB) ponerModo(hombro, on);
  }
  else if (k == "kp" && hayNum)  e.Kp = x;
  else if (k == "ki" && hayNum)  { e.Ki = x; e.integral = 0; }
  else if (k == "kd" && hayNum)  e.Kd = x;
  else if (k == "f" && hayNum)   e.FMIN = constrain(x, 0, 255);
  else if (k == "zm" && hayNum)  e.ZM = fabs(x);
  else if (k == "vel" && hayNum) e.vel = constrain(fabs(x), 1, 200);
  else if (k == "v" && hayNum)   e.vRap = constrain((int)x, 0, 255);
  else if (k == "vl" && hayNum)  e.vLen = constrain((int)x, 0, 255);
  else if (k == "zf" && hayNum)  e.zf = fabs(x);
  else if (k == "tol" && hayNum) e.tol = max(fabsf(x), 0.1f);
  else if (k == "cpr" && hayNum && x != 0) { bool a = e.activo; e.CPR = labs((long)x); soltar(e, nullptr); if (a) enganchar(e); }
  else if (k == "cal" && hayNum && x != 0) {
    long c = leer(e);
    if (labs(c) < 50) { Serial.println("cal: casi no hay cuentas desde el cero. Haz z en la marca, gira y luego cal."); return; }
    bool a = e.activo; e.CPR = labs(lround(c * 360.0f / x)); soltar(e, nullptr); if (a) enganchar(e);
    Serial.printf("%s: CPR = %ld (%ld cuentas para %.1f grados). Apuntalo en el sketch.\n", e.nombre, e.CPR, c, x);
  }
  else if (k == "inv")    { e.inv = hayNum ? x != 0 : !e.inv; soltar(e, nullptr); }     // inv b = cambia, inv b 1 = invertido
  else if (k == "encinv") {
    bool& ei = deB ? (bool&)bEncInv : (bool&)hEncInv;
    bool nuevo = hayNum ? x != 0 : !ei;
    if (nuevo != ei) {
      noInterrupts();
      ei = nuevo; if (deB) cuentasB = -cuentasB; else cuentasH = -cuentasH;
      interrupts();
    }
    soltar(e, nullptr); e.angAnt = angulo(e);
  }
  else if (k == "n")  { Serial.printf("base %ld cuentas (%lu invalidos)  hombro %ld cuentas (%lu invalidos)\n",
                                      leer(base), (unsigned long)invalidosB, leer(hombro), (unsigned long)invalidosH); return; }
  else if (k == "?")  { mostrar(); return; }
  else { Serial.println("No entiendo. Escribe ? (ordenes al principio del sketch)"); return; }
  mostrar();
}

void setup() {
  Serial.begin(115200);
  cargarPar();                                           // lo guardado con "guardar" (el dashboard)
  { Preferences pr; pr.begin("hombro", true);           // calibracion del hombro (guardar o ensayo_hombro): la mas reciente
    if (pr.isKey("cpr")) { hombro.CPR = pr.getLong("cpr", hombro.CPR); hombro.inv = pr.getBool("inv", hombro.inv);
                           hEncInv = pr.getBool("encinv", hEncInv);
                           Serial.printf("Hombro: calibracion guardada CPR %ld inv %d encinv %d\n", hombro.CPR, hombro.inv, (int)hEncInv); }
    pr.end(); }
  pinMode(STBY, OUTPUT); digitalWrite(STBY, HIGH);
  pinMode(B_IN1, OUTPUT); pinMode(B_IN2, OUTPUT); pinMode(H_IN1, OUTPUT); pinMode(H_IN2, OUTPUT);
  pwmAttach(B_PWM, base.canal, 20000, 8);
  pwmAttach(H_PWM, hombro.canal, 20000, 8);
  pwmAttach(P_CODO, CH_CODO, 50, 14);
  pwmAttach(P_MUNECA, CH_MUNECA, 50, 14);
  pwmAttach(P_PINZA, CH_PINZA, 50, 14);
  salida(base, 0); salida(hombro, 0);
  cargarRangos();
  // los servos arrancan en 0, pero si el 0 queda fuera de su rango, arrancan en el extremo mas cercano
  codo = codoObj = constrain(0.0f, LIM_C[0], LIM_C[1]); muneca = munecaObj = constrain(0.0f, LIM_M[0], LIM_M[1]);
  pinza = pinzaObj = constrain(0.0f, LIM_PZ[0], LIM_PZ[1]);
  ponerServos();

  // D34..D39 no tienen pull-up interno: el encoder lleva los suyos
  pinMode(H_ENC_A, INPUT); pinMode(H_ENC_B, INPUT); pinMode(B_ENC_A, INPUT); pinMode(B_ENC_B, INPUT);
  estH = (digitalRead(H_ENC_A) << 1) | digitalRead(H_ENC_B);
  estB = (digitalRead(B_ENC_A) << 1) | digitalRead(B_ENC_B);
  attachInterrupt(digitalPinToInterrupt(H_ENC_A), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(H_ENC_B), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(B_ENC_A), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(B_ENC_B), isrBase, CHANGE);
  base.angAnt = angulo(base); hombro.angAnt = angulo(hombro);

  BP32.setup(&alConectar, &alDesconectar);
  BP32.forgetBluetoothKeys();   // borra emparejamientos viejos (si da guerra al conectar). Cada vez hay que emparejar con SHARE + PS
  BP32.enableVirtualDevice(false);
  Serial.println("\nmando_brazo listo (PID en base y hombro). Base y hombro estan en 0 AHORA.");
  Serial.println("Empareja el mando: SHARE + PS. OPTIONS = PID on/off. Escribe ? para ver el estado.");
  imprimirRangos();
}

void loop() {
  static unsigned long tAnt = millis(), proximo = micros(), ultLog = 0;
  static bool optAnt = false;
  unsigned long ahora = millis();
  float dt = (ahora - tAnt) / 1000.0f;
  bool toca = dt >= 0.01f;                  // mando, rampas y servos a ~100 Hz; DC a 200 Hz
  if (toca) { tAnt = ahora; if (dt > 0.1f) dt = 0.1f; }

  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { orden(linea); linea = ""; }
    else if (linea.length() < 60) linea += ch;
  }

  if (toca) {
    BP32.update();
    if (mando && mando->isConnected()) {   // usa los ultimos valores del mando en cada vuelta
      if (!mandoVivo) { if (!base.activo) enganchar(base); if (!hombro.activo) enganchar(hombro); }   // recien conectado: se sujetan
      ultimoDato = ahora; mandoVivo = true;
      int lx = mando->axisX(), ly = mando->axisY();     // izquierdo
      int rx = mando->axisRX(), ry = mando->axisRY();   // derecho  (arriba = negativo)

      // OPTIONS: PID on/off en los dos DC (solo al pulsar)
      bool opt = mando->miscStart();
      if (opt && !optAnt) { bool on = !(base.pid || hombro.pid); ponerModo(base, on); ponerModo(hombro, on); }
      optAnt = opt;

      mandoEje(base,   SG_BASE * aVel(lx),    SG_BASE * aPWM(lx, PWM_MAX_BASE), dt);
      mandoEje(hombro, SG_HOMBRO * aVel(-ly), SG_HOMBRO * aPWM(-ly, PWM_MAX_HOMBRO), dt);

      // servos: el joystick marca la velocidad (y toma el control desde donde estan)
      float vc = SG_CODO * aVel(-ry), vm = SG_MUNECA * aVel(rx);
      if (vc != 0) codoObj = codo = constrain(codo + vc * VEL_SERVO * dt, LIM_C[0], LIM_C[1]);
      if (vm != 0) munecaObj = muneca = constrain(muneca + vm * VEL_SERVO * dt, LIM_M[0], LIM_M[1]);

      // pinza: L2 abre, R2 cierra (gatillos analogicos 0..1023)
      int l2 = mando->brake(), r2 = mando->throttle();
      float g = 0;
      if (l2 > 40) g += l2 / 1023.0f;
      if (r2 > 40) g -= r2 / 1023.0f;
      if (g != 0) pinzaObj = pinza = constrain(pinza + g * VEL_PINZA * dt, LIM_PZ[0], LIM_PZ[1]);
    }
    // seguridad: si el mando estaba y deja de mandar datos, frena todo
    if (mandoVivo && ahora - ultimoDato > 300) { mandoVivo = false; pararDC(); Serial.println("Mando sin datos: motores frenados."); }

    // rampas (con PID): los objetivos avanzan a velocidad fija sin escaparse del motor real
    Eje* E[2] = {&base, &hombro};
    for (Eje* e : E) if (e->rampa && e->activo) {
      float ang = angulo(*e);
      e->obj = acercar(e->obj, e->objFin, e->vel * dt);
      e->obj = constrain(e->obj, ang - ADELANTO_MAX, ang + ADELANTO_MAX);
      if (e->obj == e->objFin) e->rampa = false;
    }
    codo   = acercar(codo,   codoObj,   VEL_SERVO * dt);
    muneca = acercar(muneca, munecaObj, VEL_SERVO * dt);
    pinza  = acercar(pinza,  pinzaObj,  VEL_PINZA * dt);
    ponerServos();
  }

  if ((long)(micros() - proximo) >= 0) {            // base y hombro a ritmo fijo de 200 Hz
    proximo += (unsigned long)(DT * 1e6);
    if ((long)(micros() - proximo) > 50000) proximo = micros();
    paso(base);
    paso(hombro);
  }

  if (logOn && millis() - ultLog >= (unsigned long)logMs) {
    ultLog = millis();
    Serial.printf("L,%lu,%.2f,%.2f,%d,%.2f,%.2f,%d\n", ultLog, angulo(base), base.obj, base.pwm, angulo(hombro), hombro.obj, hombro.pwm);
  }
  delay(1);
}
