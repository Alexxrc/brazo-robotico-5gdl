// Arduino falso para probar el firmware en el PC con un hombro simulado (solo para pruebas, no hace falta en la ESP32).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <string>
#include <algorithm>
#include <unistd.h>
#include <fcntl.h>
using std::min; using std::max;
#define IRAM_ATTR
#define PI 3.14159265358979f
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT 0
#define CHANGE 3
template <class T, class L, class H> T constrain(T x, L lo, H hi) { return x < (T)lo ? (T)lo : (x > (T)hi ? (T)hi : x); }
inline long lroundf_(float x) { return lroundf(x); }
inline void noInterrupts() {}
inline void interrupts() {}
inline int digitalPinToInterrupt(int p) { return p; }

class String {
 public:
  std::string s;
  String(const char* c = "") : s(c) {}
  bool operator==(const char* o) const { return s == o; }
};

unsigned long micros();
unsigned long millis();
void delay(unsigned long ms);
void pinMode(int, int);
void digitalWrite(int, int);
int digitalRead(int);
void attachInterrupt(int pin, void (*f)(), int);
bool ledcAttach(int pin, int freq, int bits);
void ledcWrite(int pin, uint32_t v);

void sim_info();
struct SerialFalso {
  std::string buf;
  void begin(long) { setvbuf(stdout, nullptr, _IOLBF, 0); fcntl(0, F_SETFL, fcntl(0, F_GETFL) | O_NONBLOCK); }
  void rellenar() {
    static int cuenta = 0;
    if (!buf.empty() || (++cuenta % 50)) return;   // no leer stdin en cada llamada (lento)
    char t[256]; ssize_t n = ::read(0, t, sizeof t);
    if (n > 0) buf.append(t, n);
    else if (n == 0) exit(0);                    // se cerro la entrada: fin
  }
  int available() { rellenar(); return (int)buf.size(); }
  int peek() { rellenar(); return buf.empty() ? -1 : (unsigned char)buf[0]; }
  int read() { rellenar(); if (buf.empty()) return -1; int c = (unsigned char)buf[0]; buf.erase(0, 1); return c; }
  template <class... A> void printf(const char* f, A... a) { ::printf(f, a...); if (!strncmp(f, "# pos", 5)) sim_info(); }
  void println(const char* s) { ::printf("%s\n", s); }
};
extern SerialFalso Serial;
