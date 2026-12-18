// Posicion del motor M1 (base): cero, +180, 0, -180, 0, +360
// Placa: "ESP32 Dev Module". Monitor serie a 115200 baudios con "Newline".
//
// Ordenes (escribe y pulsa Enter):
//   c        calibrar: el motor gira despacio; escribe s y Enter justo cuando la marca
//            complete UNA vuelta. Asi sabe cuantas cuentas son 360 grados.
//   k 5940   o bien, dile tu directamente cuantas cuentas son una vuelta
//   z        la posicion actual pasa a ser 0 grados
//   r        rutina: +180, vuelve a 0, -180, vuelve a 0, +360
//   g 90     ir a un angulo concreto (en grados, desde el cero)
//   p        parar
//
// Control: proporcional sencillo con velocidad limitada (no es el PID final).

const int PWMA = 25, AIN1 = 26, AIN2 = 27, STBY = 19;  // TB6612 #1, canal A
const int ENC_A = 34, ENC_B = 35;                       // encoder M1

const int VMAX = 120;          // PWM maximo (con 120 ya sabemos que va bien)
const int VMIN = 45;           // PWM minimo para vencer el rozamiento (ajustable)
const float TOL_GRADOS = 1.5;  // se da por llegado a menos de 1,5 grados
const unsigned long TIEMPO_MAX_MS = 15000;  // seguridad: si no llega en 15 s, para

volatile long cuentas = 0;
long cuentasPorVuelta = 0;     // 0 = sin calibrar
long cero = 0;

void IRAM_ATTR isrA() {
  if (digitalRead(ENC_A) == digitalRead(ENC_B)) cuentas++;
  else cuentas--;
}
long leer() { noInterrupts(); long c = cuentas; interrupts(); return c; }

void motor(int v) {
  v = constrain(v, -255, 255);
  digitalWrite(AIN1, v > 0);
  digitalWrite(AIN2, v < 0);
  ledcWrite(PWMA, abs(v));
}

float grados() { return (leer() - cero) * 360.0f / cuentasPorVuelta; }

bool parada() {  // true si llega una "p" por el monitor
  if (Serial.available() && Serial.peek() == 'p') { Serial.read(); return true; }
  return false;
}

// Mueve hasta el angulo objetivo. Devuelve true si llega.
bool irA(float objetivo) {
  long meta = cero + lround(objetivo * cuentasPorVuelta / 360.0f);
  long tol = max(1L, lround(TOL_GRADOS * cuentasPorVuelta / 360.0f));
  float kp = VMAX / (cuentasPorVuelta * 30.0f / 360.0f);  // a tope hasta 30 grados antes
  unsigned long t0 = millis(), tDentro = 0, tLog = 0;
  Serial.printf("-> Voy a %.1f grados\n", objetivo);
  while (true) {
    long e = meta - leer();
    if (labs(e) <= tol) {
      motor(0);
      if (!tDentro) tDentro = millis();
      if (millis() - tDentro > 300) break;      // 0,3 s quieto dentro de la tolerancia
    } else {
      tDentro = 0;
      int v = constrain((int)(kp * e), -VMAX, VMAX);
      if (abs(v) < VMIN) v = (e > 0) ? VMIN : -VMIN;
      motor(v);
    }
    if (millis() - tLog > 200) { tLog = millis(); Serial.printf("   %.1f grados\n", grados()); }
    if (parada()) { motor(0); Serial.println("Parado por el usuario."); return false; }
    if (millis() - t0 > TIEMPO_MAX_MS) { motor(0); Serial.println("No llega en 15 s: parado por seguridad."); return false; }
    delay(2);
  }
  Serial.printf("   Llegado: %.1f grados (objetivo %.1f)\n", grados(), objetivo);
  return true;
}

void calibrar() {
  Serial.println("Calibrando: el motor gira despacio. Escribe s y Enter cuando la marca de UNA vuelta completa.");
  while (Serial.available()) Serial.read();
  long c0 = leer();
  motor(VMIN + 15);
  while (true) {
    if (Serial.available()) { char ch = Serial.read(); if (ch == 's' || ch == 'p') break; }
    delay(1);
  }
  motor(0);
  delay(300);
  cuentasPorVuelta = labs(leer() - c0);
  Serial.printf("Una vuelta = %ld cuentas. (Puedes afinarlo luego con k)\n", cuentasPorVuelta);
}

void setup() {
  Serial.begin(115200);
  pinMode(AIN1, OUTPUT); pinMode(AIN2, OUTPUT); pinMode(STBY, OUTPUT);
  ledcAttach(PWMA, 20000, 8);
  motor(0);
  digitalWrite(STBY, HIGH);
  pinMode(ENC_A, INPUT); pinMode(ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(ENC_A), isrA, CHANGE);
  Serial.println("Listo. Primero calibra (c o k <cuentas>), luego z para el cero y r para la rutina.");
}

void loop() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  if (s.length() == 0) return;
  char c = s.charAt(0);
  float n = s.substring(1).toFloat();

  if (c == 'c') calibrar();
  else if (c == 'k') { cuentasPorVuelta = labs((long)n); Serial.printf("Una vuelta = %ld cuentas.\n", cuentasPorVuelta); }
  else if (c == 'z') { cero = leer(); Serial.println("Cero fijado aqui."); }
  else if (c == 'p') { motor(0); Serial.println("Parado."); }
  else if (cuentasPorVuelta == 0) Serial.println("Primero calibra con c o k.");
  else if (c == 'g') irA(n);
  else if (c == 'r') {
    const float pasos[] = {180, 0, -180, 0, 360};
    for (float p : pasos) { if (!irA(p)) break; delay(800); }
    Serial.println("Rutina terminada.");
  }
}
