// test_servo.ino — prueba de un servo MG90S en D18 (muñeca).
// Cables del servo: naranja -> D18, rojo -> fila +5 V (UBEC), marrón -> fila GND.
// Monitor serie a 115200, "Nueva línea". Comandos:
//   90       ir a 90 grados (0..180)
//   u 1500   mandar un pulso exacto en microsegundos (500..2500)
//   barrer   ir y volver de 0 a 180 despacio (cualquier comando lo para)
//   pin 17   cambiar a otro pin (17 = pinza, 23 = codo)

int PIN = 18;
const int US_MIN = 500, US_MAX = 2500;   // si el servo zumba o choca en los extremos, sube/baja estos valores
bool barriendo = false;
int angBarrido = 90, paso = 1;

void pulso(int us) {
  us = constrain(us, US_MIN, US_MAX);
  ledcWrite(PIN, (uint32_t)(us / 20000.0f * 16383));   // 50 Hz, 14 bits
}
void angulo(int a) {
  a = constrain(a, 0, 180);
  pulso(map(a, 0, 180, US_MIN, US_MAX));
}

void setup() {
  Serial.begin(115200);
  ledcAttach(PIN, 50, 14);
  angulo(90);
  Serial.println("\ntest_servo listo en D18. Comandos: 0..180, u 1500, barrer, pin 17");
}

void loop() {
  if (Serial.available()) {
    String l = Serial.readStringUntil('\n'); l.trim();
    barriendo = false;
    if (l == "barrer") { barriendo = true; Serial.println("barriendo, cualquier comando para"); }
    else if (l.startsWith("u ")) { int us = l.substring(2).toInt(); pulso(us); Serial.printf("pulso %d us\n", constrain(us, US_MIN, US_MAX)); }
    else if (l.startsWith("pin ")) { ledcDetach(PIN); PIN = l.substring(4).toInt(); ledcAttach(PIN, 50, 14); angulo(90); Serial.printf("ahora en D%d, a 90 grados\n", PIN); }
    else if (l.length() && isDigit(l[0])) { int a = l.toInt(); angulo(a); Serial.printf("angulo %d\n", constrain(a, 0, 180)); }
    else if (l.length()) Serial.println("Comandos: 0..180, u 1500, barrer, pin 17");
  }
  static uint32_t t = 0;
  if (barriendo && millis() - t > 15) {   // ~2,7 s de 0 a 180
    t = millis();
    angBarrido += paso;
    if (angBarrido >= 180 || angBarrido <= 0) paso = -paso;
    angulo(angBarrido);
  }
}
