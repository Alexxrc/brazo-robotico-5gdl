// PID de posicion del motor M1 (base)
// Placa: "ESP32 Dev Module". Monitor serie a 115200 con "Newline".
// Para ver las curvas: Herramientas -> Serial Plotter (a 115200) durante una prueba "e".
//
// Ordenes (escribe y pulsa Enter):
//   z          la posicion actual pasa a ser 0 grados (y el objetivo tambien)
//   g 90       ir a 90 grados (y quedarse sujetando ahi)
//   r          rutina: +180, 0, -180, 0, +360
//   e 90       prueba de escalon: va a 90 grados e imprime la curva durante 3 s
//   kp 4       cambiar Kp      ki 2   cambiar Ki      kd 0.1   cambiar Kd
//   f 40       compensacion de rozamiento (PWM minimo cuando hay que moverse)
//   vmax 120   PWM maximo
//   k 11880    cuentas por vuelta del eje de salida (x4; tu calibracion a mano daria ~12056)
//   n          ruido: cuentas actuales y saltos invalidos del encoder
//   ?          ver los valores actuales
//   p          apagar el motor (el PID deja de sujetar). Se vuelve a encender con g, r o e.

const int PWMA = 25, AIN1 = 26, AIN2 = 27, STBY = 19;  // TB6612 #1, canal A
const int ENC_A = 34, ENC_B = 35;                       // encoder M1

// ---- Parametros (se pueden cambiar desde el monitor) ----
float Kp = 13.31;    // PWM por grado de error (ajuste robusto con el gemelo, 7-dic)
float Ki = 0.53;     // PWM por grado*segundo
float Kd = 0.341;    // PWM por grado/segundo
float F = 24;        // PWM minimo para vencer el rozamiento
int   VMAX = 120;    // PWM maximo
long  CPR = 11880;   // cuentas por vuelta del eje de salida (44 x 270), x4
const float ZONA_MUERTA = 0.5;  // grados: dentro de esto, freno y no empuja
const float DT = 0.005;         // bucle a 200 Hz

volatile long cuentas = 0;
long cero = 0;
float objetivo = 0, integral = 0, angAnterior = 0, velFiltrada = 0;
bool activo = false;
int pwmActual = 0;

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
  if (v == 0) {                      // freno: AIN1 = AIN2 = alto (corto entre bornes)
    digitalWrite(AIN1, HIGH); digitalWrite(AIN2, HIGH); ledcWrite(PWMA, 255);
  } else {
    digitalWrite(AIN1, v > 0); digitalWrite(AIN2, v < 0); ledcWrite(PWMA, abs(v));
  }
  pwmActual = v;
}

// Un paso del PID. Se llama cada DT segundos.
void pasoPID() {
  float ang = angulo();
  float vel = (ang - angAnterior) / DT;           // grados/s
  angAnterior = ang;
  velFiltrada = 0.8f * velFiltrada + 0.2f * vel;  // filtro para que la D no meta ruido

  float e = objetivo - ang;
  float u = Kp * e - Kd * velFiltrada;            // derivada sobre la medida: sin "patada"
  float uConI = u + Ki * integral;

  // Anti-windup: solo integra si la salida no esta saturada (o si integrar la reduce)
  if (fabs(uConI) < VMAX || (uConI > 0) != (e > 0)) {
    integral += e * DT;
    integral = constrain(integral, -VMAX / max(Ki, 0.001f), VMAX / max(Ki, 0.001f));
  }
  u = Kp * e + Ki * integral - Kd * velFiltrada;

  int salida;
  if (fabs(e) < ZONA_MUERTA && fabs(velFiltrada) < 5) salida = 0;    // llegado: freno
  else {
    salida = (int)u;
    if (salida != 0 && abs(salida) < F) salida = (salida > 0) ? F : -F;  // rozamiento
    salida = constrain(salida, -VMAX, VMAX);
  }
  motor(salida);
}

unsigned long proximo = 0;
void esperarPaso() {  // mantiene el ritmo de 200 Hz
  while ((long)(micros() - proximo) < 0) {}
  proximo += (unsigned long)(DT * 1e6);
}

void ir(float a) { objetivo = a; integral = 0; activo = true; }

// Espera a que llegue (o 10 s), sin dejar de ejecutar el PID
bool esperarLlegada() {
  unsigned long t0 = millis(), dentro = 0;
  while (millis() - t0 < 10000) {
    esperarPaso(); pasoPID();
    if (fabs(objetivo - angulo()) < 1.0f) { if (!dentro) dentro = millis(); if (millis() - dentro > 400) return true; }
    else dentro = 0;
    if (Serial.available() && Serial.peek() == 'p') return false;
  }
  return false;
}

void escalon(float a) {
  Serial.println("objetivo,angulo,pwm");
  ir(a);
  for (int i = 0; i < 600; i++) {                  // 3 s a 200 Hz
    esperarPaso(); pasoPID();
    if (i % 2 == 0) Serial.printf("%.1f,%.2f,%d\n", objetivo, angulo(), pwmActual);
  }
  Serial.printf("# final: %.2f grados (error %.2f)\n", angulo(), objetivo - angulo());
}

void mostrar() {
  Serial.printf("Kp=%.3f Ki=%.3f Kd=%.3f F=%.0f VMAX=%d CPR=%ld | objetivo=%.1f angulo=%.2f %s\n",
                Kp, Ki, Kd, F, VMAX, CPR, objetivo, angulo(), activo ? "(sujetando)" : "(apagado)");
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  pinMode(AIN1, OUTPUT); pinMode(AIN2, OUTPUT); pinMode(STBY, OUTPUT);
  ledcAttach(PWMA, 20000, 8);
  digitalWrite(STBY, HIGH);
  motor(0);
  pinMode(ENC_A, INPUT); pinMode(ENC_B, INPUT);
  estadoEnc = (digitalRead(ENC_A) << 1) | digitalRead(ENC_B);
  attachInterrupt(digitalPinToInterrupt(ENC_A), isrEnc, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_B), isrEnc, CHANGE);
  proximo = micros();
  Serial.println("PID listo. Pon la marca en su sitio y escribe z. Luego g 90, e 90 o r.");
  mostrar();
}

void orden(String s) {
  s.trim();
  if (s.length() == 0) return;
  int sp = s.indexOf(' ');
  String cmd = (sp < 0) ? s : s.substring(0, sp);
  float n = (sp < 0) ? 0 : s.substring(sp + 1).toFloat();

  if (cmd == "z") { cero = leer(); objetivo = 0; angAnterior = 0; integral = 0; activo = true; Serial.println("Cero fijado."); }
  else if (cmd == "g") { ir(n); Serial.printf("Voy a %.1f\n", n); }
  else if (cmd == "e") escalon(n);
  else if (cmd == "r") {
    const float pasos[] = {180, 0, -180, 0, 360};
    for (float a : pasos) {
      ir(a); Serial.printf("-> %.0f\n", a);
      bool ok = esperarLlegada();
      Serial.printf("   %s: %.2f grados\n", ok ? "llegado" : "NO llega", angulo());
      if (!ok) break;
      unsigned long t = millis(); while (millis() - t < 800) { esperarPaso(); pasoPID(); }
    }
    Serial.println("Rutina terminada.");
  }
  else if (cmd == "kp") Kp = n;
  else if (cmd == "ki") { Ki = n; integral = 0; }
  else if (cmd == "kd") Kd = n;
  else if (cmd == "f") F = n;
  else if (cmd == "vmax") VMAX = constrain((int)n, 0, 255);
  else if (cmd == "k") CPR = labs((long)n);
  else if (cmd == "p") { activo = false; motor(0); ledcWrite(PWMA, 0); digitalWrite(AIN1, LOW); digitalWrite(AIN2, LOW); Serial.println("Motor apagado."); return; }
  else if (cmd == "n") { Serial.printf("cuentas=%ld saltos_invalidos=%lu\n", leer() - cero, (unsigned long)saltosInvalidos); return; }
  else if (cmd != "?") { Serial.println("No entiendo la orden."); return; }
  mostrar();
}

void loop() {
  esperarPaso();
  if (activo) pasoPID();
  if (Serial.available()) orden(Serial.readStringUntil('\n'));
}
