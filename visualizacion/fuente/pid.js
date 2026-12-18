// "Juega con el PID": simulación del motor de la base con el modelo identificado (gemelo_digital/modelo_m1.json)
// y el mismo PID que el firmware, comparado con el modo sin PID ("contando").
const MOTOR = {K: 12.2065, b: 17.7114, c: 31.5622, u0: 3.2235, bf: 4.2881};
const CPR = 11880, DT = 0.005, T = 4;
const DEF = {kp: 13.31, ki: 0.53, kd: 0.341, obj: 90};

function acel(w, u) {
  const roz = MOTOR.c * Math.tanh(w / 5);
  if (u === 0) return -(MOTOR.b + MOTOR.bf) * w - roz;
  const uef = Math.sign(u) * Math.max(Math.abs(u) - MOTOR.u0, 0), emp = MOTOR.K * uef;
  if (Math.abs(w) < 2 && Math.abs(emp) <= MOTOR.c) return -w / 0.005;
  return emp - MOTOR.b * w - roz;
}
function paso(th, w, u) {
  const h = DT / 5;
  for (let i = 0; i < 5; i++) {
    const a = acel(w, u); let wn = w + a * h;
    if (u === 0 && w * wn < 0) wn = 0;
    th += 0.5 * (w + wn) * h; w = wn;
  }
  return [th, w];
}
const cuant = th => Math.round(th / (360 / CPR)) * (360 / CPR);
function empujon(t, activo) { return activo && t >= 2 && t < 2.15 ? -2200 : 0; }

function simPID(kp, ki, kd, obj, conEmpujon) {
  const F = 24.2, VMAX = 120, zona = 0.5;
  let th = 0, w = 0, integral = 0, ant = 0, vf = 0;
  const out = [];
  for (let i = 0; i * DT < T; i++) {
    const t = i * DT, med = cuant(th);
    const vel = (med - ant) / DT; ant = med; vf = 0.8 * vf + 0.2 * vel;
    const e = obj - med;
    let u = kp * e - kd * vf;
    const uI = u + ki * integral;
    if (Math.abs(uI) < VMAX || (uI > 0) !== (e > 0)) {
      integral += e * DT; const lim = VMAX / Math.max(ki, 0.001); integral = Math.max(-lim, Math.min(lim, integral));
    }
    u = kp * e + ki * integral - kd * vf;
    let s;
    if (Math.abs(e) < zona && Math.abs(vf) < 5) s = 0;
    else { s = Math.trunc(u); if (s !== 0 && Math.abs(s) < F) s = s > 0 ? F : -F; s = Math.max(-VMAX, Math.min(VMAX, s)); }
    out.push([t, med]);
    [th, w] = paso(th, w, s);
    w += empujon(t, conEmpujon) * DT;
  }
  return out;
}
function simContando(obj, conEmpujon) {   // como ir_contando.ino: rápido, frenado lento, freno en corto al llegar
  const vRap = 70, vLen = 35, zf = 15, tol = 1, repMax = 3;
  let th = 0, w = 0, dirAnt = 0, cambios = 0, fin = false;
  const out = [];
  for (let i = 0; i * DT < T; i++) {
    const t = i * DT, med = cuant(th);
    let s = 0;
    if (!fin) {
      const e = obj - med, dir = e > 0 ? 1 : -1;
      if (Math.abs(e) <= tol) fin = true;
      else {
        if (dirAnt && dir !== dirAnt) { cambios++; if (cambios > repMax) fin = true; }
        dirAnt = dir;
        if (!fin) s = dir * ((Math.abs(e) > zf && cambios === 0) ? vRap : vLen);
      }
    }
    out.push([t, med]);
    [th, w] = paso(th, w, s);
    w += empujon(t, conEmpujon) * DT;
  }
  return out;
}
function metricas(serie, obj) {
  const fin = serie[serie.length - 1][1];
  let llega = null;
  for (let i = 0; i < serie.length; i++) {
    if (Math.abs(serie[i][1] - obj) <= 1) { if (llega === null) llega = serie[i][0]; }
    else if (serie[i][0] < 2) llega = null;
  }
  const max = Math.max(...serie.map(p => p[1]));
  return {err: Math.abs(obj - fin), llega, sobre: Math.max(0, max - obj)};
}

export function iniciarPID() {
  const lienzo = document.getElementById('pid-lienzo');
  if (!lienzo) return;
  const ctx = lienzo.getContext('2d');
  const ids = ['kp', 'ki', 'kd', 'obj'];
  const el = Object.fromEntries(ids.map(k => [k, document.getElementById('pid-' + k)]));
  const emp = document.getElementById('pid-empujon');
  let datos = null, hoverT = null;
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

  function calcular() {
    const kp = +el.kp.value, ki = +el.ki.value, kd = +el.kd.value, obj = +el.obj.value;
    for (const k of ids) document.getElementById('pid-' + k + '-v').textContent = (+el[k].value).toLocaleString('es', {maximumFractionDigits: k === 'obj' ? 0 : 3}) + (k === 'obj' ? '°' : '');
    const pid = simPID(kp, ki, kd, obj, emp.checked), cnt = simContando(obj, emp.checked);
    datos = {pid, cnt, obj};
    const mp = metricas(pid, obj), mc = metricas(cnt, obj);
    const f = (v, u, d = 1) => v === null ? 'no llega' : v.toLocaleString('es', {maximumFractionDigits: d, minimumFractionDigits: d}) + ' ' + u;
    document.getElementById('pid-met').innerHTML = `
      <div class="met"><span class="lbl"><i class="sw s-pid"></i>Con PID</span><b>${f(mp.err, '°', 2)}</b><small>error final</small><b>${f(mp.llega, 's', 2)}</b><small>en llegar (±1°)</small><b>${f(mp.sobre, '°', 1)}</b><small>se pasa</small></div>
      <div class="met"><span class="lbl"><i class="sw s-cnt"></i>Sin PID («contando»)</span><b>${f(mc.err, '°', 2)}</b><small>error final</small><b>${f(mc.llega, 's', 2)}</b><small>en llegar (±1°)</small><b>${f(mc.sobre, '°', 1)}</b><small>se pasa</small></div>`;
    dibujar();
  }
  function dibujar() {
    const dpr = Math.min(devicePixelRatio, 2), W = lienzo.clientWidth, H = lienzo.clientHeight;
    lienzo.width = W * dpr; lienzo.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const m = {l: 46, r: 92, t: 14, b: 30}, obj = datos.obj;
    const all = [...datos.pid, ...datos.cnt].map(p => p[1]);
    const ymin = Math.min(0, ...all) - 5, ymax = Math.max(obj, ...all) + 8;
    const X = t => m.l + t / T * (W - m.l - m.r), Y = v => m.t + (1 - (v - ymin) / (ymax - ymin)) * (H - m.t - m.b);
    ctx.font = '12px system-ui, sans-serif'; ctx.fillStyle = css('--texto-2'); ctx.strokeStyle = css('--rejilla'); ctx.lineWidth = 1;
    const paso = (ymax - ymin) > 120 ? 30 : (ymax - ymin) > 50 ? 15 : 5;
    for (let v = Math.ceil(ymin / paso) * paso; v <= ymax; v += paso) {
      ctx.beginPath(); ctx.moveTo(m.l, Y(v)); ctx.lineTo(W - m.r, Y(v)); ctx.stroke();
      ctx.textAlign = 'right'; ctx.fillText(v + '°', m.l - 6, Y(v) + 4);
    }
    ctx.textAlign = 'center';
    for (let t = 0; t <= T; t++) ctx.fillText(t + ' s', X(t), H - 8);
    // objetivo
    ctx.setLineDash([5, 4]); ctx.strokeStyle = css('--texto-2'); ctx.beginPath(); ctx.moveTo(m.l, Y(obj)); ctx.lineTo(W - m.r, Y(obj)); ctx.stroke(); ctx.setLineDash([]);
    ctx.textAlign = 'left'; ctx.fillText('objetivo', W - m.r + 8, Y(obj) + 4);
    if (emp.checked) { ctx.fillStyle = css('--rejilla'); ctx.fillRect(X(2), m.t, X(2.15) - X(2), H - m.t - m.b); ctx.fillStyle = css('--texto-2'); ctx.textAlign = 'center'; ctx.fillText('empujón', X(2.07), m.t + 10); }
    const linea = (s, col, nom) => {
      ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.beginPath();
      s.forEach(([t, v], i) => i ? ctx.lineTo(X(t), Y(v)) : ctx.moveTo(X(t), Y(v))); ctx.stroke();
      const u = s[s.length - 1]; ctx.fillStyle = css('--texto'); ctx.textAlign = 'left';
      return [Y(u[1]), nom];
    };
    const a = linea(datos.cnt, css('--serie-2'), 'Sin PID'), b = linea(datos.pid, css('--serie-1'), 'Con PID');
    // etiquetas directas al final, separadas si se pisan
    let [ya, yb] = [a[0], b[0]];
    if (Math.abs(ya - yb) < 16) { const c = (ya + yb) / 2; if (ya < yb) { ya = c - 8; yb = c + 8; } else { ya = c + 8; yb = c - 8; } }
    ctx.fillStyle = css('--texto'); ctx.fillText('Sin PID', W - m.r + 8, ya - 4 + (Math.abs(ya - Y(obj)) < 12 ? 14 : 0));
    ctx.fillText('Con PID', W - m.r + 8, yb + 4 + (Math.abs(yb - Y(obj)) < 12 ? -12 : 0));
    if (hoverT !== null) {
      const i = Math.round(hoverT / DT), x = X(i * DT);
      ctx.strokeStyle = css('--texto-2'); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(x, m.t); ctx.lineTo(x, H - m.b); ctx.stroke();
      for (const [s, col] of [[datos.pid, css('--serie-1')], [datos.cnt, css('--serie-2')]]) {
        const p = s[Math.min(i, s.length - 1)];
        ctx.fillStyle = col; ctx.strokeStyle = css('--superficie'); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, Y(p[1]), 4.5, 0, 7); ctx.fill(); ctx.stroke();
      }
    }
    lienzo._escala = {X, m, W};
  }
  const tipEl = document.getElementById('pid-tip');
  lienzo.addEventListener('pointermove', e => {
    const r = lienzo.getBoundingClientRect(), x = e.clientX - r.left, {m, W} = lienzo._escala;
    if (x < m.l || x > W - m.r) { hoverT = null; tipEl.style.display = 'none'; dibujar(); return; }
    hoverT = (x - m.l) / (W - m.l - m.r) * T;
    const i = Math.min(Math.round(hoverT / DT), datos.pid.length - 1);
    tipEl.innerHTML = `<b>${(i * DT).toFixed(2)} s</b><br><i class="sw s-pid"></i>Con PID ${datos.pid[i][1].toFixed(1)}°<br><i class="sw s-cnt"></i>Sin PID ${datos.cnt[i][1].toFixed(1)}°`;
    tipEl.style.display = 'block'; tipEl.style.left = Math.min(x + 14, r.width - 150) + 'px'; tipEl.style.top = (e.clientY - r.top - 10) + 'px';
    dibujar();
  });
  lienzo.addEventListener('pointerleave', () => { hoverT = null; tipEl.style.display = 'none'; dibujar(); });
  for (const k of ids) el[k].addEventListener('input', calcular);
  emp.addEventListener('change', calcular);
  document.getElementById('pid-reset').addEventListener('click', () => { for (const k of ids) el[k].value = DEF[k]; calcular(); });
  new ResizeObserver(() => datos && dibujar()).observe(lienzo);
  calcular();
}
