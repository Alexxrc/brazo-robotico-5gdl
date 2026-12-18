// Base y hombro simulados para probar mando_brazo.ino en Linux, en tiempo real.
//   g++ -O2 -std=gnu++17 -Isim/include sim/sim_main.cpp -o sim_brazo      (desde la carpeta mando_brazo)
//   El programa habla por stdin/stdout como si fuera el puerto serie (el dashboard lo usa con --sim-firmware).
// La "fisica" tiene cosas que el control no sabe: zona muerta distinta en cada sentido, gravedad en el hombro,
// rozamiento que cambia un poco cada vez que se para (por eso sin PID no llega siempre al mismo sitio).
#include "Bluepad32.h"
#include <ctime>
#include <random>
SerialFalso Serial;
BP BP32;
static std::mt19937 rng(12345);
static double t0 = -1;
static double ahoraUs() { timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); double t = ts.tv_sec * 1e6 + ts.tv_nsec / 1e3; if (t0 < 0) t0 = t; return t - t0; }
static void (*isr[64])() = {nullptr};
static int pinVal[64] = {0};
static const int FASE[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};

struct Planta {
  int pA, pB, pIn1, pIn2, pPWM;
  double CPR, gan, grav, u0p, u0n, th = 0, w = 0, extra = 0;
  int in1 = 0, in2 = 0, duty = 0; long cuentas = 0;
  void paso(double h) {
    double u = 0; bool freno = in1 && in2, suelto = !in1 && !in2;
    if (!freno && !suelto) u = (in1 ? 1 : -1) * duty;
    double u0 = (u > 0 ? u0p : u0n) + extra;
    double ueff = u > 0 ? std::max(u - u0, 0.0) : std::min(u + u0, 0.0);
    double r = th * M_PI / 180;
    double g = grav * sin(r) + 0.1 * grav * cos(r);
    double emp = gan * ueff * (1 - 0.0015 * std::fabs(ueff)) + g + 6 * sin(6 * r);
    double amort = 20 * (1 + 0.004 * std::fabs(w)) + (freno ? 60 : 0);
    if (std::fabs(w) < 1.0 && std::fabs(emp) <= 70) {               // pegado (reductora)
      if (w != 0) extra = std::uniform_real_distribution<double>(-4, 4)(rng);   // cada parada, rozamiento algo distinto
      w = 0; return;
    }
    double a = emp - amort * w - 55 * tanh(w / 3);
    double wn = w + a * h;
    if (w * wn < 0 && std::fabs(emp) <= 70) wn = 0;
    th += 0.5 * (w + wn) * h; w = wn;
  }
  void encoder() {
    long obj = lround(th * CPR / 360.0);
    while (cuentas != obj) {
      cuentas += obj > cuentas ? 1 : -1;
      int q = ((cuentas % 4) + 4) % 4; pinVal[pA] = FASE[q][0]; pinVal[pB] = FASE[q][1];
      if (isr[pA]) isr[pA]();
    }
  }
};
//                 A   B   IN1 IN2 PWM  CPR    ganancia grav u0+ u0-
static Planta pb = {34, 35, 26, 27, 25, 11880, 12.0,    0,   12, 14};
static Planta ph = {36, 39, 13, 4,  14, 22000, 10.0,    35,  15, 22};
static double tPlanta = 0;
static void avanzar() {
  double t = ahoraUs();
  while (tPlanta + 250 <= t) { tPlanta += 250; pb.paso(250e-6); ph.paso(250e-6); pb.encoder(); ph.encoder(); }
}
unsigned long micros() { avanzar(); return (unsigned long)ahoraUs(); }
unsigned long millis() { return micros() / 1000; }
void delay(unsigned long ms) { double f = ahoraUs() + ms * 1000.0; while (ahoraUs() < f) { usleep(200); avanzar(); } }
void pinMode(int, int) {}
void digitalWrite(int p, int v) {
  if (p == pb.pIn1) pb.in1 = v; if (p == pb.pIn2) pb.in2 = v;
  if (p == ph.pIn1) ph.in1 = v; if (p == ph.pIn2) ph.in2 = v;
}
int digitalRead(int p) { return pinVal[p]; }
void attachInterrupt(int p, void (*f)(), int) { isr[p] = f; }
bool ledcAttach(int, int, int) { return true; }
void ledcWrite(int p, uint32_t v) { if (p == pb.pPWM) pb.duty = (int)v; if (p == ph.pPWM) ph.duty = (int)v; }

#include "../mando_brazo.ino"

int main() {
  setup();
  for (;;) loop();
}
