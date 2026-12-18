// test_2motores.ino — prueba de base (M1) y hombro (M2) con un TB6612.
// Monitor serie a 115200, "Nueva línea". Comandos:
//   t      prueba automática de los dos motores (adelante y atrás)
//   t b    / t h    prueba solo base / solo hombro
//   b 80   / h -80  mover a ese PWM (-255..255) hasta "s"
//   s      parar todo
//   l      ver cuentas en vivo de los dos encoders (girar a mano), "s" para salir
//   0      poner contadores a cero
// Pines (configuración 2 DC + 3 servos):
//   Base   PWMA D25, AIN1 D26, AIN2 D27, encoder amarillo D34, verde D35
//   Hombro PWMB D14, BIN1 D13, BIN2 D4,  encoder amarillo D36 (VP), verde D39 (VN)
//   STBY D19

struct Motor {
  const char* nombre; uint8_t pwm, in1, in2, encA, encB;
  volatile long cuentas; volatile long invalidos; volatile uint8_t estado;
};
Motor base   = {"base",   25, 26, 27, 34, 35, 0, 0, 0};
Motor hombro = {"hombro", 14, 13,  4, 36, 39, 0, 0, 0};
const uint8_t STBY = 19;
const int8_t TABLA[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};

void IRAM_ATTR leer(Motor& m) {
  uint8_t ab = (digitalRead(m.encA) << 1) | digitalRead(m.encB);
  uint8_t i = (m.estado << 2) | ab;
  if (i == 3 || i == 6 || i == 9 || i == 12) m.invalidos++;
  m.cuentas += TABLA[i];
  m.estado = ab;
}
void IRAM_ATTR isrBase()   { leer(base); }
void IRAM_ATTR isrHombro() { leer(hombro); }

void mover(Motor& m, int v) {
  v = constrain(v, -255, 255);
  digitalWrite(m.in1, v > 0); digitalWrite(m.in2, v < 0);
  ledcWrite(m.pwm, abs(v));
}
void parar() { mover(base, 0); mover(hombro, 0); }

long leerCuentas(Motor& m) { noInterrupts(); long c = m.cuentas; interrupts(); return c; }

// Mueve 0,6 s a +pwm y 0,6 s a -pwm; comprueba que el encoder cuenta y el sentido.
void probar(Motor& m, int pwmTest) {
  Serial.printf("\n== %s ==\n", m.nombre);
  int ok = 0;
  for (int signo = 1; signo >= -1; signo -= 2) {
    long c0 = leerCuentas(m), inv0 = m.invalidos;
    mover(m, signo * pwmTest);
    delay(600);
    mover(m, 0);
    delay(300);
    long d = leerCuentas(m) - c0, inv = m.invalidos - inv0;
    Serial.printf("  PWM %+4d -> %+6ld cuentas, %ld saltos inválidos\n", signo * pwmTest, d, inv);
    if (abs(d) < 20) Serial.println("  !! El encoder casi no cuenta: revisa amarillo/verde, azul (3,3 V) y negro (GND), o que el motor gire.");
    else if ((d > 0) != (signo > 0)) Serial.println("  !! Sentido invertido: intercambia amarillo y verde (o rojo y blanco del motor).");
    else ok++;
    if (inv > 5) Serial.println("  !! Muchos saltos inválidos: cable flojo o ruido en el encoder.");
  }
  Serial.printf("  Resultado %s: %s\n", m.nombre, ok == 2 ? "OK" : "REVISAR");
}

bool vivo = false;

void setup() {
  Serial.begin(115200);
  pinMode(STBY, OUTPUT); digitalWrite(STBY, HIGH);
  for (Motor* m : {&base, &hombro}) {
    pinMode(m->in1, OUTPUT); pinMode(m->in2, OUTPUT);
    ledcAttach(m->pwm, 20000, 8);
    pinMode(m->encA, INPUT); pinMode(m->encB, INPUT);  // D34-D39 no tienen pull-up interno; lo da el encoder
    m->estado = (digitalRead(m->encA) << 1) | digitalRead(m->encB);
  }
  attachInterrupt(digitalPinToInterrupt(base.encA), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(base.encB), isrBase, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encA), isrHombro, CHANGE);
  attachInterrupt(digitalPinToInterrupt(hombro.encB), isrHombro, CHANGE);
  parar();
  Serial.println("\ntest_2motores listo. Comandos: t, t b, t h, b X, h X, s, l, 0");
  Serial.println("Con los motores libres (sin el brazo cargado) la primera vez.");
}

void loop() {
  if (Serial.available()) {
    String l = Serial.readStringUntil('\n'); l.trim();
    if (l == "t")        { vivo = false; probar(base, 80); probar(hombro, 80); }
    else if (l == "t b") { vivo = false; probar(base, 80); }
    else if (l == "t h") { vivo = false; probar(hombro, 80); }
    else if (l.startsWith("b ")) { mover(base, l.substring(2).toInt()); Serial.println("base en marcha, 's' para parar"); }
    else if (l.startsWith("h ")) { mover(hombro, l.substring(2).toInt()); Serial.println("hombro en marcha, 's' para parar"); }
    else if (l == "s")   { parar(); vivo = false; Serial.println("parado"); }
    else if (l == "l")   { vivo = true; }
    else if (l == "0")   { noInterrupts(); base.cuentas = hombro.cuentas = 0; base.invalidos = hombro.invalidos = 0; interrupts(); Serial.println("contadores a 0"); }
    else if (l.length()) Serial.println("Comandos: t, t b, t h, b X, h X, s, l, 0");
  }
  static uint32_t tPrint = 0;
  if (vivo && millis() - tPrint > 200) {
    tPrint = millis();
    Serial.printf("base %7ld (inv %ld) A%d B%d | hombro %7ld (inv %ld) A%d B%d\n",
      leerCuentas(base), (long)base.invalidos, digitalRead(base.encA), digitalRead(base.encB),
      leerCuentas(hombro), (long)hombro.invalidos, digitalRead(hombro.encA), digitalRead(hombro.encB));
  }
}
