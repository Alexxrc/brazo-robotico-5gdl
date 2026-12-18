#pragma once
#include "Arduino.h"
// Bluepad32 falso: nunca hay mando conectado
struct Controller { bool isConnected() { return false; } int axisX() { return 0; } int axisY() { return 0; }
  int axisRX() { return 0; } int axisRY() { return 0; } int brake() { return 0; } int throttle() { return 0; } bool miscStart() { return false; } };
typedef Controller* ControllerPtr;
struct BP { void setup(void (*)(ControllerPtr), void (*)(ControllerPtr)) {} void forgetBluetoothKeys() {} void enableVirtualDevice(bool) {} void update() {} };
extern BP BP32;
