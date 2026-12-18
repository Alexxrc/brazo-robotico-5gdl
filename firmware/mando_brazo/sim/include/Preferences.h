#pragma once
#include <map>
#include <string>
// Preferences falso: se guarda en memoria mientras dura el programa
struct Preferences {
  static std::map<std::string, double>& m() { static std::map<std::string, double> d; return d; }
  std::string ns;
  bool begin(const char* n, bool = false) { ns = n; return true; }
  void end() {}
  bool isKey(const char* k) { return m().count(ns + "/" + k) > 0; }
  long getLong(const char* k, long d) { return isKey(k) ? (long)m()[ns + "/" + k] : d; }
  bool getBool(const char* k, bool d) { return isKey(k) ? m()[ns + "/" + k] != 0 : d; }
  float getFloat(const char* k, float d) { return isKey(k) ? (float)m()[ns + "/" + k] : d; }
  void putFloat(const char* k, float v) { m()[ns + "/" + k] = v; }
  void putLong(const char* k, long v) { m()[ns + "/" + k] = v; }
  void putBool(const char* k, bool v) { m()[ns + "/" + k] = v; }
};
