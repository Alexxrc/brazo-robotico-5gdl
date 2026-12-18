// Medir la velocidad del motor M1 (base) a distintos PWM
// Placa: "ESP32 Dev Module". Monitor serie a 115200 baudios, con "Newline" activado.
//
// Ordenes (escribe y pulsa Enter):
//   b        barrido hacia delante: PWM de 30 a 255 y mide la velocidad en cada paso
//   B        el mismo barrido hacia atras
//   v 180    mide la velocidad con un PWM concreto (de -255 a 255)
//   m        10 s a tope contando cuentas: cuenta tu las vueltas del eje mirando una marca
//   k 5940   dile al programa cuantas cuentas son una vuelta del eje de salida
//   p        parar

const int PWMA = 25, AIN1 = 26, AIN2 = 27, STBY = 19;  // TB6612 #1, canal A
const int ENC_A = 34, ENC_B = 35;                       // encoder M1

volatile long cuentas = 0;
long cuentasPorVuelta = 0;  // 0 = todavia no lo sabemos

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

// Arranca, espera 0,6 s a que se estabilice y mide durante 1 s. Devuelve cuentas/s.
float medir(int pwm) {
  motor(pwm);
  delay(600);
  long c0 = leer(); unsigned long t0 = micros();
  delay(1000);
  long c1 = leer(); unsigned long t1 = micros();
  return (c1 - c0) * 1e6f / (float)(t1 - t0);
}

void imprimir(int pwm, float cps) {
  Serial.printf("PWM %4d  ->  %8.0f cuentas/s", pwm, cps);
  if (cuentasPorVuelta > 0)
    Serial.printf("   =   %6.1f rpm en el eje de salida", cps * 60.0f / cuentasPorVuelta);
  Serial.println();
}

void barrido(int signo) {
  Serial.println(signo > 0 ? "Barrido hacia delante:" : "Barrido hacia atras:");
  for (int pwm = 30; pwm <= 255; pwm += 25) imprimir(signo * pwm, medir(signo * pwm));
  imprimir(signo * 255, medir(signo * 255));
  motor(0);
  Serial.println("Fin del barrido.");
}

void setup() {
  Serial.begin(115200);
  pinMode(AIN1, OUTPUT); pinMode(AIN2, OUTPUT); pinMode(STBY, OUTPUT);
  ledcAttach(PWMA, 20000, 8);
  motor(0);
  digitalWrite(STBY, HIGH);
  pinMode(ENC_A, INPUT); pinMode(ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(ENC_A), isrA, CHANGE);
  Serial.println("Listo. Ordenes: b, B, v <pwm>, m, k <cuentas por vuelta>, p");
}

void loop() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  if (s.length() == 0) return;
  char c = s.charAt(0);
  int n = s.substring(1).toInt();

  if (c == 'b') barrido(1);
  else if (c == 'B') barrido(-1);
  else if (c == 'v') { imprimir(n, medir(n)); motor(0); }
  else if (c == 'm') {
    Serial.println("10 s a tope: cuenta las vueltas de la marca del eje...");
    long c0 = leer();
    motor(255); delay(10000); motor(0);
    Serial.printf("Total: %ld cuentas en 10 s. Divide entre las vueltas que has contado.\n", leer() - c0);
  }
  else if (c == 'k') { cuentasPorVuelta = abs(n); Serial.printf("Vale: %ld cuentas = 1 vuelta.\n", cuentasPorVuelta); }
  else if (c == 'p') { motor(0); Serial.println("Parado."); }
}
