// Identificacion del motor M1 (base) para el gemelo digital.
// Mete PWMs conocidos SIN PID y graba lo que hace el motor a 200 Hz.
// Lo normal es NO usar el Monitor Serie: lo maneja el script identificar.py.
//
// Ordenes:
//   z      cero aqui
//   x1     escalones: +PWM / freno / -PWM / freno, de 30 a VMAX
//   x2     senal pseudoaleatoria (PRBS) de 20 s
//   x3     barrido senoidal (chirp) 0,2 -> 6 Hz en 20 s
//   x4     deceleracion libre: a VMAX, luego suelta (coast) y despues freno
//   vmax N PWM maximo de las pruebas (por defecto 120)
//   p      parar
// Formato de salida durante una prueba:  D,t_ms,pwm,cuentas    y al final  # fin
// Seguridad: si se aleja mas de LIMITE grados del cero, empuja hacia el centro;
// si pasa de 1,5*LIMITE, corta la prueba.

const int PWMA = 25, AIN1 = 26, AIN2 = 27, STBY = 19;
const int ENC_A = 34, ENC_B = 35;
long CPR = 11880;   // x4: 44 cuentas por vuelta del motor x 270
int VMAX = 120;
const float LIMITE = 150;     // grados
const unsigned long DT_US = 5000;

volatile long cuentas = 0;
long cero = 0;
int pwmActual = 0;
bool modoLibre = false;       // true = coast (bornes sueltos)

// Decodificacion en cuadratura x4 con tabla de estados: cuenta los flancos de A y de B.
// Un rebote o pico de ruido suma y luego resta (o se ignora), asi que no acumula error.
volatile uint8_t estadoEnc = 0;
const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
volatile uint32_t saltosInvalidos = 0;   // cambios imposibles (A y B a la vez): ruido
void IRAM_ATTR isrEnc() {
  uint8_t s = (digitalRead(ENC_A) << 1) | digitalRead(ENC_B);
  uint8_t i = (estadoEnc << 2) | s;
  if (i == 3 || i == 6 || i == 9 || i == 12) saltosInvalidos++;
  cuentas += TABLA[i];
  estadoEnc = s;
}
long leer() { noInterrupts(); long c = cuentas; interrupts(); return c; }
float angulo() { return (leer() - cero) * 360.0f / CPR; }

void motor(int v) {
  v = constrain(v, -255, 255);
  if (v == 0) { digitalWrite(AIN1, HIGH); digitalWrite(AIN2, HIGH); ledcWrite(PWMA, 255); }
  else { digitalWrite(AIN1, v > 0); digitalWrite(AIN2, v < 0); ledcWrite(PWMA, abs(v)); }
  pwmActual = v; modoLibre = false;
}
void suelto() { ledcWrite(PWMA, 0); digitalWrite(AIN1, LOW); digitalWrite(AIN2, LOW); pwmActual = 0; modoLibre = true; }

uint32_t semilla = 12345;
uint32_t aleatorio() { semilla = semilla * 1664525UL + 1013904223UL; return semilla >> 8; }

unsigned long proximo, t0;
bool abortado;
// Aplica un PWM durante 'ms', registrando cada 5 ms. Devuelve false si se aborta.
bool aplicar(int v, unsigned long ms, bool libre = false) {
  unsigned long n = ms * 1000 / DT_US;
  for (unsigned long i = 0; i < n; i++) {
    while ((long)(micros() - proximo) < 0) {}
    proximo += DT_US;
    float a = angulo();
    if (fabs(a) > 1.5f * LIMITE) { motor(0); Serial.println("# ABORTADO: fuera de limites"); abortado = true; return false; }
    if (Serial.available() && Serial.peek() == 'p') { motor(0); Serial.println("# ABORTADO: p"); abortado = true; return false; }
    int u = v;
    if (a > LIMITE && u > 0) u = -abs(u);          // empuja hacia el centro
    if (a < -LIMITE && u < 0) u = abs(u);
    if (libre) suelto(); else motor(u);
    Serial.printf("D,%lu,%d,%ld\n", (millis() - t0), libre ? 999 : pwmActual, leer() - cero);
  }
  return true;
}

void empezar(const char* nombre) {
  Serial.printf("# prueba %s CPR=%ld VMAX=%d\n", nombre, CPR, VMAX);
  t0 = millis(); proximo = micros(); abortado = false;
}

void pruebaEscalones() {
  empezar("escalones");
  aplicar(0, 300);
  for (int v = 30; v <= VMAX && !abortado; v += 15) {
    if (!aplicar(v, 700)) return;
    if (!aplicar(0, 400)) return;
    if (!aplicar(-v, 700)) return;
    if (!aplicar(0, 400)) return;
  }
}

void pruebaPRBS() {
  empezar("prbs");
  unsigned long total = 0;
  int signo = 1;
  while (total < 20000 && !abortado) {
    unsigned long dur = 30 + aleatorio() % 270;
    int amp = 25 + aleatorio() % (VMAX - 24);
    if (aleatorio() % 3 == 0) amp = 0;               // a veces freno
    signo = (angulo() > 60) ? -1 : (angulo() < -60) ? 1 : ((aleatorio() & 1) ? 1 : -1);
    if (!aplicar(signo * amp, dur)) return;
    total += dur;
  }
  aplicar(0, 300);
}

void pruebaChirp() {
  empezar("chirp");
  const float T = 20.0, f0 = 0.2, f1 = 6.0;
  unsigned long n = (unsigned long)(T * 1e6 / DT_US);
  for (unsigned long i = 0; i < n && !abortado; i++) {
    float t = i * DT_US / 1e6;
    float fase = 2 * PI * (f0 * t + (f1 - f0) * t * t / (2 * T));
    int v = (int)(VMAX * sin(fase));
    if (!aplicar(v, 5)) return;
  }
  aplicar(0, 300);
}

void pruebaLibre() {
  empezar("libre");
  for (int s = 1; s >= -1 && !abortado; s -= 2) {
    if (!aplicar(s * VMAX, 800)) return;
    if (!aplicar(0, 800, true)) return;    // coast: solo rozamiento
    if (!aplicar(s * VMAX, 800)) return;
    if (!aplicar(0, 600)) return;          // freno en corto
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  pinMode(AIN1, OUTPUT); pinMode(AIN2, OUTPUT); pinMode(STBY, OUTPUT);
  ledcAttach(PWMA, 20000, 8);
  digitalWrite(STBY, HIGH);
  suelto();
  pinMode(ENC_A, INPUT); pinMode(ENC_B, INPUT);
  estadoEnc = (digitalRead(ENC_A) << 1) | digitalRead(ENC_B);
  attachInterrupt(digitalPinToInterrupt(ENC_A), isrEnc, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_B), isrEnc, CHANGE);
  Serial.println("# Identificacion lista. Ordenes: z, x1, x2, x3, x4, vmax N, p");
}

void loop() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n'); s.trim();
  int sp = s.indexOf(' ');
  String cmd = (sp < 0) ? s : s.substring(0, sp);
  float n = (sp < 0) ? 0 : s.substring(sp + 1).toFloat();
  if (cmd == "z") { cero = leer(); Serial.println("# cero"); return; }
  if (cmd == "vmax") { VMAX = constrain((int)n, 40, 255); Serial.printf("# VMAX=%d\n", VMAX); return; }
  if (cmd == "p") { suelto(); Serial.println("# parado"); return; }
  if (cmd == "x1") pruebaEscalones();
  else if (cmd == "x2") pruebaPRBS();
  else if (cmd == "x3") pruebaChirp();
  else if (cmd == "x4") pruebaLibre();
  else { Serial.println("# orden desconocida"); return; }
  motor(0); delay(300); suelto();
  Serial.println("# fin");
}
