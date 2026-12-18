#pragma once
#include <map>
#include <string>
struct Preferences {   // memoria NVS falsa (se pierde al cerrar)
  static std::map<std::string, double>& m() { static std::map<std::string, double> x; return x; }
  void begin(const char*, bool) {}
  void end() {}
  long getLong(const char* k, long d) { return m().count(k) ? (long)m()[k] : d; }
  bool getBool(const char* k, bool d) { return m().count(k) ? m()[k] != 0 : d; }
  float getFloat(const char* k, float d) { return m().count(k) ? (float)m()[k] : d; }
  void putLong(const char* k, long v) { m()[k] = v; }
  void putBool(const char* k, bool v) { m()[k] = v; }
  void putFloat(const char* k, float v) { m()[k] = v; }
};
