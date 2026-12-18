// diagnostico_encoder.ino — averigua en que pines llega cada encoder y si alguno pierde senal.
// NO mueve ningun motor. Monitor serie a 115200.
// Uso: carga esto, abre el monitor, y gira A MANO solo la BASE despacio (media vuelta). Mira que pines cambian.
// Luego escribe 0 (pone a cero) y gira solo el HOMBRO.
// Sin tocar nada a mano: escribe  b  (la base gira sola 1,5 s adelante y 1,5 s atras a PWM 50)
// o  h  (lo mismo con el hombro). Al terminar imprime los flancos de cada pin.
// Cada 0,5 s imprime, para cada pin: nivel actual y cuantos flancos (cambios) ha visto.
// Un encoder sano da flancos en sus DOS pines y en numero parecido (A ~ B).

const uint8_t PINES[] = {34, 35, 36, 39, 32, 33};
const char* NOMBRES[] = {"D34 (base A)", "D35 (base B)", "VP/D36 (hombro A)", "VN/D39 (hombro B)", "D32", "D33"};
const int N = sizeof(PINES);
volatile uint32_t flancos[N];

void IRAM_ATTR isr0() { flancos[0]++; }
void IRAM_ATTR isr1() { flancos[1]++; }
void IRAM_ATTR isr2() { flancos[2]++; }
void IRAM_ATTR isr3() { flancos[3]++; }
void IRAM_ATTR isr4() { flancos[4]++; }
void IRAM_ATTR isr5() { flancos[5]++; }
void (*ISRS[])() = {isr0, isr1, isr2, isr3, isr4, isr5};

void motor(uint8_t pwm, uint8_t in1, uint8_t in2, int v) {
  digitalWrite(in1, v > 0); digitalWrite(in2, v < 0); ledcWrite(pwm, abs(v));
}
void prueba(const char* nom, uint8_t pwm, uint8_t in1, uint8_t in2) {
  for (int i = 0; i < N; i++) flancos[i] = 0;
  digitalWrite(19, HIGH);
  Serial.printf("--- %s: adelante 1,5 s ---\n", nom); motor(pwm, in1, in2, 50); delay(1500);
  motor(pwm, in1, in2, 0); delay(400);
  Serial.printf("--- %s: atras 1,5 s ---\n", nom); motor(pwm, in1, in2, -50); delay(1500);
  motor(pwm, in1, in2, 0); digitalWrite(19, LOW);
  Serial.printf("--- %s: resultado (flancos durante la prueba) ---\n", nom);
  for (int i = 0; i < N; i++) Serial.printf("  %s: %lu\n", NOMBRES[i], (unsigned long)flancos[i]);
}

void setup() {
  Serial.begin(115200);
  pinMode(19, OUTPUT); digitalWrite(19, LOW);   // STBY del TB6612 a 0: motores desactivados
  for (uint8_t p : {26, 27, 13, 4}) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  ledcAttach(25, 20000, 8); ledcAttach(14, 20000, 8); ledcWrite(25, 0); ledcWrite(14, 0);
  for (int i = 0; i < N; i++) {
    pinMode(PINES[i], INPUT);
    attachInterrupt(digitalPinToInterrupt(PINES[i]), ISRS[i], CHANGE);
  }
  Serial.println("\nDiagnostico de encoders. Escribe b (prueba la base con su motor), h (hombro) o 0 (contadores a cero).");
}

void loop() {
  if (Serial.available()) {
    String l = Serial.readStringUntil('\n'); l.trim();
    if (l == "b") prueba("base", 25, 26, 27);
    else if (l == "h") prueba("hombro", 14, 13, 4);
    else if (l == "0") { for (int i = 0; i < N; i++) flancos[i] = 0; Serial.println("--- contadores a cero ---"); }
  }
  static uint32_t t = 0;
  if (millis() - t > 500) {
    t = millis();
    for (int i = 0; i < N; i++)
      Serial.printf("%s=%d/%lu  ", NOMBRES[i], digitalRead(PINES[i]), (unsigned long)flancos[i]);
    Serial.println();
  }
}
