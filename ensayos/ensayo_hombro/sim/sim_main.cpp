// Hombro simulado: "fisica real" con efectos que el gemelo NO tiene (para que la red tenga algo que aprender).
// Variables de entorno: SIM_CPR (22264), SIM_INV, SIM_ENCINV (cableado al reves), SIM_TH0 (angulo inicial).
#include "Arduino.h"
SerialFalso Serial;
static double sim_us = 0, th = 0, w = 0, tPlanta = 0;
static int in1 = 0, in2 = 0, duty = 0;
static long cuentasReal = 0;
static void (*isr[64])() = {nullptr};
static int pinA = 0, pinB = 0;
static double CPRr = 22264; static int simInv = 0, simEnc = 0;
static const int FASE[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};

static void planta(double h) {
  double u = 0; bool freno = in1 && in2, suelto = !in1 && !in2;
  if (!freno && !suelto) u = (in1 ? 1 : -1) * duty;
  if (simInv) u = -u;
  double u0 = u > 0 ? 15 : 22;                                  // zona muerta distinta en cada sentido
  double ueff = u > 0 ? std::max(u - u0, 0.0) : std::min(u + u0, 0.0);
  double r = th * M_PI / 180;
  double grav = 35 * sin(r) + 4 * cos(r);
  double cogging = 8 * sin(6 * r);
  double emp = 10.0 * ueff * (1 - 0.0015 * std::fabs(ueff)) + grav + cogging;   // motor algo saturado
  double amort = 20 * (1 + 0.004 * std::fabs(w)) + (freno ? 60 : 0);
  if (std::fabs(w) < 1.0 && std::fabs(emp) <= 70) { w = 0; return; }    // pegado (reductora)
  double a = emp - amort * w - 55 * tanh(w / 3);
  double wn = w + a * h;
  if (w * wn < 0 && std::fabs(emp) <= 70) wn = 0;
  th += 0.5 * (w + wn) * h; w = wn;
}
static void avanzar() {
  while (tPlanta + 250 <= sim_us) {
    tPlanta += 250; planta(250e-6);
    long objetivo = lround(th * CPRr / 360.0) * (simEnc ? -1 : 1);
    while (cuentasReal != objetivo) {
      cuentasReal += objetivo > cuentasReal ? 1 : -1;
      int q = ((cuentasReal % 4) + 4) % 4; pinA = FASE[q][0]; pinB = FASE[q][1];
      if (isr[36]) isr[36]();
    }
  }
}
void sim_info() { fprintf(stderr, "      [simulador: angulo REAL %.2f]\n", th); }
unsigned long micros() { sim_us += 20; avanzar(); return (unsigned long)sim_us; }
unsigned long millis() { micros(); return (unsigned long)(sim_us / 1000); }
void delay(unsigned long ms) { double f = sim_us + ms * 1000.0; while (sim_us < f) micros(); }
void pinMode(int, int) {}
void digitalWrite(int p, int v) { if (p == 13) in1 = v; if (p == 4) in2 = v; }
int digitalRead(int p) { return p == 36 ? pinA : p == 39 ? pinB : 0; }
void attachInterrupt(int p, void (*f)(), int) { isr[p] = f; }
bool ledcAttach(int, int, int) { return true; }
void ledcWrite(int p, uint32_t v) { if (p == 14) duty = (int)v; }

#include "../ensayo_hombro.ino"

int main() {
  if (getenv("SIM_CPR")) CPRr = atof(getenv("SIM_CPR"));
  if (getenv("SIM_INV")) simInv = atoi(getenv("SIM_INV"));
  if (getenv("SIM_ENCINV")) simEnc = atoi(getenv("SIM_ENCINV"));
  if (getenv("SIM_TH0")) th = atof(getenv("SIM_TH0"));
  cuentasReal = lround(th * CPRr / 360.0) * (simEnc ? -1 : 1);
  { int q = ((cuentasReal % 4) + 4) % 4; pinA = FASE[q][0]; pinB = FASE[q][1]; }
  setup();
  for (;;) loop();
}
