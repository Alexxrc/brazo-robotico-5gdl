// Arduino falso para probar mando_brazo en un PC Linux con base y hombro simulados, EN TIEMPO REAL.
// Solo para pruebas (no hace falta en la ESP32).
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
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT 0
#define CHANGE 3
template <class T, class L, class H> T constrain(T x, L lo, H hi) { return x < (T)lo ? (T)lo : (x > (T)hi ? (T)hi : x); }
inline void noInterrupts() {}
inline void interrupts() {}
inline int digitalPinToInterrupt(int p) { return p; }

class String {
 public:
  std::string s;
  String(const char* c = "") : s(c) {}
  bool operator==(const char* o) const { return s == o; }
  void trim() { size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
                s = a == std::string::npos ? "" : s.substr(a, b - a + 1); }
  int length() const { return (int)s.size(); }
  const char* c_str() const { return s.c_str(); }
  String& operator+=(char c) { s += c; return *this; }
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

struct SerialFalso {
  std::string buf;
  void begin(long) { setvbuf(stdout, nullptr, _IOLBF, 0); fcntl(0, F_SETFL, fcntl(0, F_GETFL) | O_NONBLOCK); }
  void rellenar() {
    if (!buf.empty()) return;
    char t[256]; ssize_t n = ::read(0, t, sizeof t);
    if (n > 0) buf.append(t, n);
  }
  int available() { rellenar(); return (int)buf.size(); }
  int read() { rellenar(); if (buf.empty()) return -1; int c = (unsigned char)buf[0]; buf.erase(0, 1); return c; }
  template <class... A> void printf(const char* f, A... a) { ::printf(f, a...); }
  void println(const char* s) { ::printf("%s\n", s); }
  void println() { ::printf("\n"); }
};
extern SerialFalso Serial;
