// Prueba del motor M1 (base) con encoder
// Placa: "ESP32 Dev Module" (paquete esp32 de Espressif, version 3.x)
// Monitor serie a 115200 baudios.
//   a = gira adelante 1,5 s   r = gira atras 1,5 s
//   p = parar                  0 = poner el contador a cero

const int PWMA = 25, AIN1 = 26, AIN2 = 27, STBY = 19;  // TB6612 #1, canal A
const int ENC_A = 34, ENC_B = 35;                       // encoder M1 (amarillo, verde)
const int VELOCIDAD = 120;                              // 0..255 (120 = ~47 %)
const unsigned long DURACION_MS = 1500;                 // se para solo tras 1,5 s

volatile long cuentas = 0;
unsigned long finMovimiento = 0;

void IRAM_ATTR isrA() {
  if (digitalRead(ENC_A) == digitalRead(ENC_B)) cuentas++;
  else cuentas--;
}

void motor(int v) {  // v de -255 a 255
  digitalWrite(AIN1, v > 0);
  digitalWrite(AIN2, v < 0);
  ledcWrite(PWMA, abs(v));
}

void setup() {
  Serial.begin(115200);
  pinMode(AIN1, OUTPUT);
  pinMode(AIN2, OUTPUT);
  pinMode(STBY, OUTPUT);
  ledcAttach(PWMA, 20000, 8);  // PWM a 20 kHz, 8 bits
  motor(0);
  digitalWrite(STBY, HIGH);    // despierta el driver

  pinMode(ENC_A, INPUT);       // 34 y 35 no tienen pull-up interno
  pinMode(ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(ENC_A), isrA, CHANGE);

  Serial.println("Listo. a = adelante, r = atras, p = parar, 0 = contador a cero");
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'a') { motor(VELOCIDAD);  finMovimiento = millis() + DURACION_MS; }
    if (c == 'r') { motor(-VELOCIDAD); finMovimiento = millis() + DURACION_MS; }
    if (c == 'p') { motor(0); finMovimiento = 0; }
    if (c == '0') { cuentas = 0; }
  }
  if (finMovimiento && millis() > finMovimiento) { motor(0); finMovimiento = 0; }

  static unsigned long t = 0;
  if (millis() - t > 250) {
    t = millis();
    Serial.print("cuentas: ");
    Serial.println(cuentas);
  }
}
