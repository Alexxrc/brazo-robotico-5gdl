"""Modelo (gemelo) de un motor JGB37-520 con reductora, y copia del PID del firmware.

Estado: angulo th [grados], velocidad w [grados/s].
Entrada: PWM u en [-255, 255]. u == 0 -> freno en corto. u == 999 -> suelto (coast).

  aceleracion = K * u_ef  -  b * w  -  c * tanh(w / 5)          (motor empujando)
  aceleracion =           -  b * w  -  c * tanh(w / 5)          (suelto)
  aceleracion =           - (b + bf) * w  -  c * tanh(w / 5)    (freno en corto)
  u_ef = signo(u) * max(|u| - u0, 0)                            (zona muerta del motor)

Si el motor esta casi parado y el empuje no vence el rozamiento seco, se queda parado.
"""
import json
import numpy as np

PARAM_NOMBRES = ["K", "b", "c", "u0", "bf"]
PARAM_INICIALES = {"K": 6.0, "b": 8.0, "c": 150.0, "u0": 20.0, "bf": 20.0}


class Motor:
    def __init__(self, K, b, c, u0, bf, **_):
        self.K, self.b, self.c, self.u0, self.bf = K, b, c, u0, bf

    @classmethod
    def desde_json(cls, ruta):
        with open(ruta) as f:
            return cls(**json.load(f)["parametros"])

    def acel(self, w, u):
        roz = self.c * np.tanh(w / 5.0)
        if u == 999:
            return -self.b * w - roz
        if u == 0:
            return -(self.b + self.bf) * w - roz
        u_ef = np.sign(u) * max(abs(u) - self.u0, 0.0)
        empuje = self.K * u_ef
        if abs(w) < 2.0 and abs(empuje) <= self.c:   # adherencia: no arranca
            return -w / 0.005
        return empuje - self.b * w - roz

    def paso(self, th, w, u, dt=0.005, sub=5):
        h = dt / sub
        for _ in range(sub):
            a = self.acel(w, u)
            w_n = w + a * h
            if u in (0, 999) and w * w_n < 0:   # el rozamiento no invierte el giro
                w_n = 0.0
            th += 0.5 * (w + w_n) * h
            w = w_n
        return th, w

    def simular(self, u_seq, th0=0.0, w0=0.0, dt=0.005):
        th, w = th0, w0
        out = np.empty((len(u_seq), 2))
        for i, u in enumerate(u_seq):
            out[i] = th, w
            th, w = self.paso(th, w, u, dt)
        return out


class PIDFirmware:
    """Mismo PID que pid_m1.ino (derivada sobre medida, anti-windup, F, zona muerta)."""

    def __init__(self, Kp=6.4, Ki=0.0, Kd=0.1, F=40, VMAX=120, cpr=11880, zona=0.5, dt=0.005):
        self.Kp, self.Ki, self.Kd, self.F, self.VMAX = Kp, Ki, Kd, F, VMAX
        self.cpr, self.zona, self.dt = cpr, zona, dt
        self.reset()

    def reset(self, ang=0.0):
        self.integral, self.ant, self.vf = 0.0, ang, 0.0

    def __call__(self, objetivo, ang):
        dt = self.dt
        vel = (ang - self.ant) / dt
        self.ant = ang
        self.vf = 0.8 * self.vf + 0.2 * vel
        e = objetivo - ang
        u = self.Kp * e - self.Kd * self.vf
        uI = u + self.Ki * self.integral
        if abs(uI) < self.VMAX or (uI > 0) != (e > 0):
            self.integral += e * dt
            lim = self.VMAX / max(self.Ki, 0.001)
            self.integral = float(np.clip(self.integral, -lim, lim))
        u = self.Kp * e + self.Ki * self.integral - self.Kd * self.vf
        if abs(e) < self.zona and abs(self.vf) < 5:
            return 0
        s = int(u)
        if s != 0 and abs(s) < self.F:
            s = self.F if s > 0 else -self.F
        return int(np.clip(s, -self.VMAX, self.VMAX))


def cuantizar(th, cpr):
    paso = 360.0 / cpr
    return np.round(th / paso) * paso


def simular_escalon(motor, pid, objetivo=90.0, t=3.0, th0=0.0, perturbacion=None):
    """Lazo cerrado como la orden 'e' del firmware. Devuelve t, angulo, pwm."""
    n = int(t / pid.dt)
    th, w = th0, 0.0
    pid.reset(cuantizar(th0, pid.cpr))
    T, A, U = np.arange(n) * pid.dt, np.empty(n), np.empty(n)
    for i in range(n):
        med = cuantizar(th, pid.cpr)
        u = pid(objetivo, med)
        A[i], U[i] = med, u
        th, w = motor.paso(th, w, u, pid.dt)
        if perturbacion is not None:
            w += perturbacion(T[i]) * pid.dt
    return T, A, U
