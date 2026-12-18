// Visor 3D del brazo: explorar piezas, montaje paso a paso y electrónica con cables.
// Se empaqueta con esbuild en visor.js (sin módulos), así funciona abriendo index.html con doble click.
import * as THREE from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import {toCreasedNormals} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {PIEZAS, TIPOS, PASOS, COMPONENTES, ESP_IZQ, ESP_DER, TB_CTRL, TB_POT, HACES, CABLES, GRUPOS, TIPOS_CABLE} from './datos.js';
import {iniciarPID} from './pid.js';
import {iniciarResultados} from './resultados.js';

const $ = s => document.querySelector(s);
const rad = d => d * Math.PI / 180;
const suave = x => x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

// ------------------------------------------------------------------ escena
const vista = $('#vista');
const ren = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
ren.setPixelRatio(Math.min(devicePixelRatio, 2));
ren.outputColorSpace = THREE.SRGBColorSpace;
vista.appendChild(ren.domElement);
const escena = new THREE.Scene();
escena.background = new THREE.Color(0x101418);
escena.fog = new THREE.Fog(0x101418, 1400, 2600);
const cam = new THREE.PerspectiveCamera(36, 1, 1, 6000);
const orb = new OrbitControls(cam, ren.domElement);
orb.enableDamping = true; orb.dampingFactor = 0.08;
orb.minDistance = 120; orb.maxDistance = 1800;
escena.add(new THREE.HemisphereLight(0xffffff, 0x30343a, 1.5));
const sol = new THREE.DirectionalLight(0xffffff, 1.9); sol.position.set(400, 700, 300); escena.add(sol);
const contra = new THREE.DirectionalLight(0x9fc3ff, 0.8); contra.position.set(-500, 300, -400); escena.add(contra);
const suelo = new THREE.Mesh(new THREE.CircleGeometry(900, 64), new THREE.MeshStandardMaterial({color: 0x171c22, roughness: 1}));
suelo.rotation.x = -Math.PI / 2; suelo.position.y = -0.5; escena.add(suelo);
const rejilla = new THREE.GridHelper(1600, 32, 0x2a323b, 0x1f262e); rejilla.position.y = 0; escena.add(rejilla);

function redim() {
  const w = vista.clientWidth, h = vista.clientHeight;
  ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix();
}
new ResizeObserver(redim).observe(vista);

// raíz en coordenadas del brazo: mm, z hacia arriba
const raiz = new THREE.Group(); raiz.rotation.x = -Math.PI / 2; escena.add(raiz);
const G = {z_base: 77, z_hombro: 41.74, l_brazo: 121.99, l_antebrazo: 52.02};
const J = {};
J.base = new THREE.Group(); raiz.add(J.base);
J.torreta = new THREE.Group(); J.torreta.position.z = G.z_base; J.base.add(J.torreta);
J.brazo = new THREE.Group(); J.brazo.position.z = G.z_hombro; J.torreta.add(J.brazo);
J.antebrazo = new THREE.Group(); J.antebrazo.position.z = G.l_brazo; J.brazo.add(J.antebrazo);
J.pinza = new THREE.Group(); J.pinza.position.z = G.l_antebrazo; J.antebrazo.add(J.pinza);

// ------------------------------------------------------------------ piezas
const COL_ESLABON = {base: 0x7d8794, torreta: 0xc8323a, brazo: 0xd9b44a, antebrazo: 0x3d86f0, pinza: 0x2fbf68};
const MAT_TIPO = {
  motor: {color: 0x5b6068, metalness: 0.65, roughness: 0.35},
  servo: {color: 0x2747a8, metalness: 0.1, roughness: 0.5},
  tornilleria: {color: 0xc9ccd1, metalness: 0.9, roughness: 0.25},
  rodamiento: {color: 0xb9bec6, metalness: 0.8, roughness: 0.3},
};
const b64 = (s, T) => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); };
function geometria(p) {
  const v = b64(p.v, Int16Array), f = new Float32Array(v.length);
  for (let i = 0; i < v.length; i++) f[i] = v[i] / 50;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(f, 3));
  g.setIndex(new THREE.BufferAttribute(b64(p.f, p.i32 ? Uint32Array : Uint16Array), 1));
  return g;
}
const piezas = {};      // clave -> {clave, info, eslabon, grupo, malla, dir, base, ...}
const mallasClick = [];
const EXPL = {   // direcciones de despiece (coordenadas del eslabón)
  base_placa: [0, 0, -1], base_carcasa: [1, -0.8, 0], motor_base: [-1, 0.8, 0.1], base_corona: [0, 0, 1], tor_plato: [0, 0, 1],
  tor_cuerpo: [-1, 0, 0.2], hom_acople: [0.3, -1, 0], codo_acople: [0.3, -1, 0], brazo: [-1, 0, 0], antebrazo: [-1, 0, 0.3],
  pinza_adaptador: [-1, 0, -0.2], pinza_base: [0, 0, 1], servo_pinza: [-1, 0, 0.3], dedo_a: [0.3, 0, 1], dedo_b: [-0.3, 0, 1],
  servo_muneca: [1, 0, 0.2], hom_tornillos: [0, 1, 0.6], codo_tornillos: [0, -1, 0.6], codo_motor: [0, -1, 0], hom_motor: [0, 1, 0],
};
function crearPieza(clave, geo, eslabon, centro) {
  const info = PIEZAS[clave] || {nombre: clave, tipo: 'impreso'};
  const geoN = toCreasedNormals(geo, rad(32));
  const m = MAT_TIPO[info.tipo] || {color: COL_ESLABON[eslabon], metalness: 0.05, roughness: 0.6};
  const mat = new THREE.MeshStandardMaterial({...m, transparent: false});
  if (clave === 'hom_motor' || clave === 'motor_base') mat.color.set(0x6a6f78);
  if (info.esquematico) { mat.transparent = true; mat.opacity = 0.85; }
  const malla = new THREE.Mesh(geoN, mat);
  const grupo = new THREE.Group(); grupo.add(malla);
  J[eslabon].add(grupo);
  let d = EXPL[clave] ? new THREE.Vector3(...EXPL[clave]) : new THREE.Vector3(centro[0], centro[1], 0);
  if (d.length() < 6 && !EXPL[clave]) d.set(0, 0, centro[2] > 40 ? 1 : -1);
  d.normalize();
  const p = {clave, info, eslabon, grupo, malla, dir: d, base: new THREE.Vector3(), pop: 0, popObj: 0, montaje: 0,
    dist: 40 + Math.hypot(centro[0], centro[1]) * 1.1, opacidad: info.esquematico ? 0.85 : 1};
  malla.userData.pieza = p; mallasClick.push(malla);
  piezas[clave] = p;
  return p;
}
const M = window.MODELO;
for (const [clave, p] of Object.entries(M.piezas)) crearPieza(clave, geometria(p), p.link, p.centro);
// motor de la base (no está en el CAD): copia del motor del hombro puesta en vertical dentro de la base
{
  const g = geometria(M.piezas.hom_motor);
  const mx = new THREE.Matrix4().set(1, 0, 0, 7.1, 0, 0, 1, -41.7, 0, -1, 0, 76 + 14.8, 0, 0, 0, 1);
  g.applyMatrix4(mx);
  crearPieza('motor_base', g, 'base', [0, 0, 45]);
}
// dedos de la pinza: giran sobre su engranaje
const dedos = [];
for (const [clave, s] of [['dedo_a', 1], ['dedo_b', -1]]) {
  const p = piezas[clave], pos = p.malla.geometry.attributes.position;
  let zmin = 1e9; for (let i = 0; i < pos.count; i++) zmin = Math.min(zmin, pos.getZ(i));
  let x0 = 1e9, x1 = -1e9, y = 0, n = 0;
  for (let i = 0; i < pos.count; i++) if (pos.getZ(i) < zmin + 14) { x0 = Math.min(x0, pos.getX(i)); x1 = Math.max(x1, pos.getX(i)); y += pos.getY(i); n++; }
  const piv = new THREE.Vector3((x0 + x1) / 2, y / n, zmin + (x1 - x0) / 2);
  p.malla.position.copy(piv).negate(); p.base.copy(piv); p.grupo.position.copy(piv);
  dedos.push({p, s});
}

// ------------------------------------------------------------------ articulaciones
const RANGOS = {b: [-178.5, 135.7], h: [-85, 86.9], c: [-90, 65], m: [-90, 90], pz: [0, 30]};
const NOMBRE_ART = {b: 'Base', h: 'Hombro', c: 'Codo', m: 'Muñeca', pz: 'Pinza'};
const HAZ_ART = {b: 'M1', h: 'M2', c: 'S3', m: 'S4', pz: 'S5'};
const q = {b: 0, h: 0, c: 0, m: 0, pz: 10};
let cablesSucios = true;
const actividad = {};
function aplicarPose() {
  J.torreta.rotation.z = rad(q.b);
  J.brazo.rotation.y = rad(q.h);
  J.antebrazo.rotation.y = rad(q.c);
  J.pinza.rotation.z = rad(q.m);
  for (const {p, s} of dedos) p.grupo.rotation.y = s * rad(30 - q.pz) * 0.33;   // en el CAD la pinza está abierta (30°)
  cablesSucios = true;
}
function ponerArt(k, v, desdeDemo) {
  v = Math.max(RANGOS[k][0], Math.min(RANGOS[k][1], v));
  if (Math.abs(v - q[k]) > 1e-3) actividad[HAZ_ART[k]] = performance.now();
  q[k] = v;
  const s = $('#art-' + k); if (s) { s.value = v; $('#val-' + k).textContent = v.toFixed(0) + '°'; }
  if (!desdeDemo) pararDemo();
  aplicarPose();
}
const panelArt = $('#articulaciones');
for (const k of Object.keys(RANGOS)) {
  const fila = document.createElement('label'); fila.className = 'art';
  fila.innerHTML = `<span>${NOMBRE_ART[k]}</span><input type="range" id="art-${k}" min="${RANGOS[k][0]}" max="${RANGOS[k][1]}" step="0.5" value="${q[k]}"><b id="val-${k}">${q[k]}°</b>`;
  panelArt.appendChild(fila);
  fila.querySelector('input').addEventListener('input', e => ponerArt(k, +e.target.value));
}
aplicarPose();

// demo: el movimiento "Recoger y dejar" del ensayo real
const E = window.ENSAYO;
let demo = null;
const marcas = new THREE.Group(); raiz.add(marcas);
E.puntos.forEach((p, i) => {
  const m = new THREE.Mesh(new THREE.SphereGeometry(5, 20, 14), new THREE.MeshBasicMaterial({color: 0xffb347, transparent: true, opacity: 0.85}));
  m.position.set(...p.xyz); marcas.add(m);
});
marcas.visible = false;
function lanzarDemo() {
  if (demo) { pararDemo(); return; }
  const poses = E.puntos.map(p => p.q);
  demo = {t0: performance.now(), desde: {...q}, i: 0, poses};
  marcas.visible = true;
  $('#btn-demo').textContent = '■ Parar demo';
  info('demo');
}
function pararDemo() {
  if (!demo) return;
  demo = null; marcas.visible = false;
  $('#btn-demo').textContent = '▶ Demo: recoger y dejar';
}
function pasoDemo(ahora) {
  if (!demo) return;
  const DUR = 1700, PAUSA = 500;
  let t = ahora - demo.t0;
  if (t > DUR + PAUSA) { demo.desde = {...demo.poses[demo.i]}; demo.i = (demo.i + 1) % demo.poses.length; demo.t0 = ahora; t = 0; }
  const a = suave(t / DUR), o = demo.poses[demo.i];
  for (const k of ['b', 'h', 'c', 'm', 'pz']) ponerArt(k, demo.desde[k] + (o[k] - demo.desde[k]) * a, true);
  marcas.children.forEach((m, i) => m.material.color.set(i === demo.i ? 0x4ade80 : 0xffb347));
}
$('#btn-demo').addEventListener('click', lanzarDemo);
$('#btn-casa').addEventListener('click', () => { pararDemo(); animarA({b: 0, h: 0, c: 0, m: 0, pz: 10}); });
let animPose = null;
function animarA(obj) { animPose = {t0: performance.now(), desde: {...q}, obj}; }
function pasoAnimPose(ahora) {
  if (!animPose) return;
  const a = suave((ahora - animPose.t0) / 900);
  for (const k of Object.keys(q)) ponerArt(k, animPose.desde[k] + (animPose.obj[k] - animPose.desde[k]) * a, true);
  if (a >= 1) animPose = null;
}

// ------------------------------------------------------------------ electrónica
const elec = new THREE.Group(); raiz.add(elec);
const comps = {};
function textura(ancho, alto, dibujar) {
  const c = document.createElement('canvas'); c.width = ancho; c.height = alto;
  dibujar(c.getContext('2d'), ancho, alto);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
function caja(k, def, extra = {}) {
  const [sx, sy, sz] = def.s;
  const mats = extra.arriba ? [0, 0, 0, 0, 1, 0].map(i => i ? new THREE.MeshStandardMaterial({map: extra.arriba, roughness: 0.7})
    : new THREE.MeshStandardMaterial({color: def.color, roughness: 0.6, metalness: extra.metal || 0.05}))
    : new THREE.MeshStandardMaterial({color: def.color, roughness: 0.6, metalness: extra.metal || 0.05, transparent: !!extra.opac, opacity: extra.opac || 1});
  const m = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), mats);
  m.position.set(def.c[0], def.c[1], def.z0 + sz / 2);
  if (!def.sinClick) { m.userData.comp = k; mallasClick.push(m); }
  elec.add(m); comps[k] = m; return m;
}
for (const [k, def] of Object.entries(COMPONENTES)) {
  if (k === 'proto') {
    caja(k, def, {arriba: textura(1024, 340, (g, w, h) => {
      g.fillStyle = '#f4f3ee'; g.fillRect(0, 0, w, h);
      const fila = (y, col) => { g.strokeStyle = col; g.lineWidth = 3; g.beginPath(); g.moveTo(20, y); g.lineTo(w - 20, y); g.stroke(); };
      fila(14, '#d22'); fila(44, '#2255dd'); fila(h - 44, '#2255dd'); fila(h - 14, '#d22');
      g.fillStyle = '#9a9a94';
      for (let x = 30; x < w - 20; x += 15.6) {
        for (const y of [27, 32, h - 32, h - 27]) g.fillRect(x, y - 2, 4, 4);
        for (let r = 0; r < 5; r++) { g.fillRect(x, 80 + r * 15.6, 4, 4); g.fillRect(x, h - 80 - r * 15.6, 4, 4); }
      }
      g.fillStyle = '#ddd9cf'; g.fillRect(0, h / 2 - 6, w, 12);
    })});
  } else if (k === 'esp') {
    caja(k, def);
    const esc = new THREE.Mesh(new THREE.BoxGeometry(18, 16, 3), new THREE.MeshStandardMaterial({color: 0xc8ccd2, metalness: 0.9, roughness: 0.25}));
    esc.position.set(def.c[0] - 14, def.c[1], def.z0 + 3); elec.add(esc);
    const usb = new THREE.Mesh(new THREE.BoxGeometry(6, 8, 3), new THREE.MeshStandardMaterial({color: 0xaaaaaa, metalness: 0.9, roughness: 0.3}));
    usb.position.set(def.c[0] + 25, def.c[1], def.z0 + 3); elec.add(usb);
  } else if (k === 'tb') {
    caja(k, def);
    const chip = new THREE.Mesh(new THREE.BoxGeometry(7, 5, 1.2), new THREE.MeshStandardMaterial({color: 0x111111}));
    chip.position.set(def.c[0], def.c[1], def.z0 + 2.2); elec.add(chip);
  } else if (k === 'lipo') {
    caja(k, def, {arriba: textura(512, 256, (g, w, h) => {
      g.fillStyle = '#e0b020'; g.fillRect(0, 0, w, h); g.fillStyle = '#1b1b1b'; g.fillRect(0, h * 0.28, w, h * 0.44);
      g.fillStyle = '#ffd24a'; g.font = 'bold 54px sans-serif'; g.textAlign = 'center'; g.fillText('LiPo 3S', w / 2, h / 2 + 4);
      g.font = '28px sans-serif'; g.fillText('11,1 V · 1500 mAh', w / 2, h / 2 + 44);
    })});
  } else if (k === 'p12' || k === 'pgnd' || k === 'p5') {
    caja(k, def, {opac: 0.85});
  } else caja(k, def);
}
// pines
const C = COMPONENTES;
const pinesESP = {};
ESP_IZQ.forEach((n, i) => { pinesESP[n] ??= new THREE.Vector3(C.esp.c[0] - 17.78 + 2.54 * i, C.esp.c[1] + 11.43, C.esp.z0 + 2.6); });
ESP_DER.forEach((n, i) => { pinesESP[n] ??= new THREE.Vector3(C.esp.c[0] - 17.78 + 2.54 * i, C.esp.c[1] - 11.43, C.esp.z0 + 2.6); });
const pinesTB = {};
TB_CTRL.forEach((n, i) => { pinesTB[n === 'GND' ? 'GNDc' : n] = new THREE.Vector3(C.tb.c[0] - 8.89 + 2.54 * i, C.tb.c[1] + 8.9, C.tb.z0 + 2.6); });
TB_POT.forEach((n, i) => { pinesTB[n] = new THREE.Vector3(C.tb.c[0] - 8.89 + 2.54 * i, C.tb.c[1] - 8.9, C.tb.z0 + 2.6); });
{ // filas de pines dorados
  const mat = new THREE.MeshStandardMaterial({color: 0xd4af37, metalness: 0.9, roughness: 0.3}), g = new THREE.BoxGeometry(0.9, 0.9, 9);
  for (const v of [...Object.values(pinesESP), ...Object.values(pinesTB)]) { const m = new THREE.Mesh(g, mat); m.position.set(v.x, v.y, v.z - 4.5); elec.add(m); }
}
const RIEL_Y = {'5V': C.proto.c[1] + 24.5, GNDa: C.proto.c[1] + 19.5, GNDb: C.proto.c[1] - 19.5, '3V3': C.proto.c[1] - 24.5};
const ocupado = {};
function puntoRiel(r, cerca) {
  if (r === 'GND') r = cerca.y > C.proto.c[1] ? 'GNDa' : 'GNDb';
  ocupado[r] ??= [];
  let x = Math.max(C.proto.c[0] - 78, Math.min(C.proto.c[0] + 78, cerca.x));
  for (let n = 0; n < 60 && ocupado[r].some(o => Math.abs(o - x) < 4.5); n++) x += (n % 2 ? -1 : 1) * 4.6 * (n + 1);
  ocupado[r].push(x);
  return new THREE.Vector3(x, RIEL_Y[r], C.proto.z0 + C.proto.s[2]);
}
const usoPal = {};
function punto(dest, cerca) {
  const [k, n] = dest.split(':');
  if (k === 'esp') return pinesESP[n === 'VP' || n === 'VN' ? n : n].clone();
  if (k === 'tb') return pinesTB[n].clone();
  if (k === 'riel') return puntoRiel(n, cerca);
  if (k === 'pal') {
    const c = C[{12: 'p12', GND: 'pgnd', 5: 'p5'}[n]]; usoPal[n] = (usoPal[n] || 0) + 1;
    return new THREE.Vector3(c.c[0] - c.s[0] / 2 + 1 + 4.2 * usoPal[n], c.c[1] + 4, c.z0 + c.s[2]);
  }
  if (k === 'lipo') return new THREE.Vector3(C.lipo.c[0] + C.lipo.s[0] / 2 + 2, C.lipo.c[1] + (n === '+' ? 7 : -7), C.lipo.z0 + 10);
  if (k === 'sw') return new THREE.Vector3(C.sw.c[0] + (n === 'in' ? -1 : 1) * C.sw.s[0] / 2, C.sw.c[1], C.sw.z0 + 7);
  if (k === 'ubec') {
    if (n.startsWith('in')) return new THREE.Vector3(C.ubec.c[0] + C.ubec.s[0] / 2, C.ubec.c[1] + (n === 'in+' ? 5 : -5), C.ubec.z0 + 5);
    return new THREE.Vector3(C.ubec.c[0] + (n === 'out+' ? -6 : 6), C.ubec.c[1] + C.ubec.s[1] / 2, C.ubec.z0 + 5);
  }
}
function nombrePunto(dest) {
  const [k, n] = dest.split(':');
  if (k === 'esp') return 'ESP32 · ' + ({VP: 'D36 (VP)', VN: 'D39 (VN)', TX2: 'D17 (TX2)'}[n] || n);
  if (k === 'tb') return 'TB6612 · ' + n.replace('GNDc', 'GND');
  if (k === 'riel') return 'Protoboard · fila ' + {GND: 'GND (azul)', '5V': '5 V (roja de arriba)', '3V3': '3,3 V (roja de abajo)'}[n];
  if (k === 'pal') return 'Palanca ' + {12: '+12 V', GND: 'GND', 5: '5 V'}[n];
  if (k === 'lipo') return 'Batería (' + n + ')';
  if (k === 'sw') return n === 'in' ? 'Interruptor (entrada)' : 'Interruptor (salida)';
  if (k === 'ubec') return 'UBEC · ' + {'in+': 'entrada +', 'in-': 'entrada −', 'out+': 'salida 5 V', 'out-': 'salida GND'}[n];
  return dest;
}

// ------------------------------------------------------------------ cables
const capaCables = new THREE.Group(); escena.add(capaCables);
const cables = CABLES.map(c => ({...c, malla: null, puntos: [], curva: null, etapas: []}));
for (const c of cables) c.actHaz = c.haz in HACES ? c.haz : c.haz === 'mando' ? (/PWMA|AIN|STBY/.test(c.a) ? 'M1' : 'M2') : null;
const porId = Object.fromEntries(cables.map(c => [c.id, c]));
const tmp = new THREE.Vector3();
const mundo = (marco, x, y, z) => J[marco].localToWorld(new THREE.Vector3(x, y, z));
// los extremos en la mesa se calculan una vez (la mesa no se mueve)
raiz.updateMatrixWorld(true);
const FIN_HAZ = new THREE.Vector3(336, -40, 6);
for (const c of cables) {
  const cercaDe = c.de ? null : FIN_HAZ;
  if (c.de) {
    c.pDe = punto(c.de, punto0(c.a));
    c.pA = punto(c.a, c.pDe);
  } else c.pA = punto(c.a, cercaDe);
}
function punto0(dest) {   // posición aproximada sin reservar sitio (para elegir fila)
  const [k] = dest.split(':');
  if (k === 'riel') return new THREE.Vector3(C.proto.c[0], C.proto.c[1], 0);
  const r = {esp: C.esp.c, tb: C.tb.c, pal: C.p12.c, lipo: C.lipo.c, sw: C.sw.c, ubec: C.ubec.c}[k];
  return new THREE.Vector3(r[0], r[1], 0);
}
const aMundo = v => raiz.localToWorld(v.clone());
function arco(a, b, alto) {
  const d = a.distanceTo(b), h = alto ?? (6 + d * 0.12);
  const m = a.clone().lerp(b, 0.5); m.z += h;
  return [a, a.clone().setZ(a.z + h * 0.7), m, b.clone().setZ(b.z + h * 0.7), b];
}
const matCable = c => new THREE.MeshStandardMaterial({color: c.color, roughness: 0.45, metalness: 0.05, emissive: new THREE.Color(c.color), emissiveIntensity: 0, transparent: true, opacity: 1});
function construirTubo(c, pts) {
  const curva = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  const r = c.grueso ? 1.5 : c.haz === 'mando' || c.haz === 'alim' ? 0.75 : 0.95;
  const geo = new THREE.TubeGeometry(curva, Math.min(700, pts.length * 4), r, 7, false);
  if (!c.malla) { c.malla = new THREE.Mesh(geo, matCable(c)); c.malla.userData.cable = c; capaCables.add(c.malla); }
  else { c.malla.geometry.dispose(); c.malla.geometry = geo; }
  c.curva = curva;
  c.muestras = curva.getSpacedPoints(120);
}
// cables de la mesa (fijos)
for (const c of cables) if (c.de) {
  const pts = arco(c.pDe, c.pA).map(aMundo);
  construirTubo(c, pts);
  c.etapas = [[0, 'Sale de ' + nombrePunto(c.de)], [0.85, 'Llega a ' + nombrePunto(c.a)]];
}
// cables del brazo: siguen al brazo cuando se mueve
function construirHaces() {
  raiz.updateMatrixWorld(true);
  for (const [h, haz] of Object.entries(HACES)) {
    const wp = haz.ruta.map(([m, x, y, z]) => mundo(m, x, y, z));
    const centro = new THREE.CatmullRomCurve3(wp, false, 'centripetal');
    const N = 90, fr = centro.computeFrenetFrames(N, false), cen = centro.getSpacedPoints(N);
    // fracción de cada punto de paso (para los textos del recorrido)
    const fracs = wp.map(p => { let mi = 0, md = 1e9; cen.forEach((c, i) => { const d = c.distanceToSquared(p); if (d < md) { md = d; mi = i; } }); return mi / N; });
    const mios = cables.filter(c => c.haz === h), n = mios.length;
    mios.forEach((c, j) => {
      const ang = 2 * Math.PI * j / n, r = n > 3 ? 1.9 : 1.3;
      const a = haz.desp[0] + r * Math.cos(ang), b = haz.desp[1] + r * Math.sin(ang);
      const pts = cen.map((p, i) => p.clone().addScaledVector(fr.normals[i], a).addScaledVector(fr.binormals[i], b));
      const fin = raiz.worldToLocal(pts[pts.length - 1].clone());
      const destino = c.pA, cola = arco(fin, destino, 8 + fin.distanceTo(destino) * 0.08).slice(1).map(aMundo);
      const todos = [...pts, ...cola];
      construirTubo(c, todos);
      const L = pts.length / todos.length;   // aproximado
      c.etapas = haz.ruta.map((w, i) => w[4] ? [fracs[i] * L * 0.97, w[4]] : null).filter(Boolean);
      c.etapas.push([L, 'Llega a ' + nombrePunto(c.a)]);
    });
  }
  cablesSucios = false;
}
construirHaces();

// ------------------------------------------------------------------ etiquetas HTML sobre la escena
const capaEtq = $('#etiquetas');
const etiquetas = [];
function etiqueta(texto, fn, clase = '', alClick) {
  const d = document.createElement('div'); d.className = 'etq ' + clase; d.textContent = texto; capaEtq.appendChild(d);
  if (alClick) { d.classList.add('clicable'); d.addEventListener('click', alClick); }
  const e = {d, fn, modos: null}; etiquetas.push(e); return e;
}
for (const [k, def] of Object.entries(COMPONENTES)) {
  if (def.sinClick) continue;
  const corto = {proto: 'Protoboard', tb: 'TB6612', esp: 'ESP32', ubec: 'UBEC 5 V', lipo: 'LiPo 3S', sw: 'Interruptor', p12: '+12 V', pgnd: 'GND', p5: '5 V'}[k];
  etiqueta(corto, () => raiz.localToWorld(new THREE.Vector3(def.c[0], def.c[1], def.z0 + def.s[2] + 6)), 'comp', () => seleccionarComp(k)).modos = ['elec', 'explorar'];
}
for (const [h, haz] of Object.entries(HACES))
  etiqueta(h + ' · ' + haz.nombre.replace(/ \(.*\)/, ''), () => mundo(haz.marcoEtq, ...haz.etiqueta), 'act', () => seleccionarHaz(h)).modos = ['elec'];
for (const [r, t, dx] of [['5V', '5 V', 92], ['GNDa', 'GND', -96], ['3V3', '3,3 V', 92]])
  etiqueta(t, () => raiz.localToWorld(new THREE.Vector3(C.proto.c[0] + dx, RIEL_Y[r], C.proto.z0 + 4)), 'riel r' + r).modos = ['elec'];
function moverEtiquetas() {
  const w = vista.clientWidth, h = vista.clientHeight;
  for (const e of etiquetas) {
    const ver = e.modos.includes(modo) && !(modo === 'montaje');
    if (!ver) { e.d.style.display = 'none'; continue; }
    const p = e.fn().project(cam);
    if (p.z > 1) { e.d.style.display = 'none'; continue; }
    e.d.style.display = '';
    e.d.style.transform = `translate(-50%,-100%) translate(${(p.x + 1) / 2 * w}px,${(1 - p.y) / 2 * h}px)`;
  }
}

// ------------------------------------------------------------------ estado y modos
let modo = 'explorar', selPieza = null, selCable = null, selHaz = null, despiece = 0, opacResto = 0.12, paso = 0;
let sigue = null;   // recorrido del cable
const bola = new THREE.Mesh(new THREE.SphereGeometry(3.2, 20, 14), new THREE.MeshBasicMaterial({color: 0xffffff}));
const halo = new THREE.Mesh(new THREE.SphereGeometry(7, 20, 14), new THREE.MeshBasicMaterial({color: 0xffffff, transparent: true, opacity: 0.25, depthWrite: false}));
bola.add(halo); bola.visible = false; escena.add(bola);

function ponerModo(m) {
  modo = m;
  document.querySelectorAll('.pestanas button').forEach(b => b.classList.toggle('activa', b.dataset.modo === m));
  vista.dataset.modo = m;
  pararSeguir(); selCable = null; selHaz = null;
  if (m !== 'explorar') soltarPieza();
  if (m === 'montaje') { pararDemo(); animarA({b: 0, h: 0, c: 0, m: 0, pz: 10}); irPaso(paso, true); }
  else for (const p of Object.values(piezas)) { p.montaje = 0; p.grupo.visible = true; }
  if (m === 'elec') volar(...VISTA_ELEC);
  if (m === 'montaje') volar([420, 360, 520], [0, 130, 0]);
  if (m === 'explorar') volar([640, 480, 800], [210, 130, -20]);
  if (m === 'explorar') info(null);
  if (m === 'elec') info('elec');
  actualizarVisibilidad();
}
document.querySelectorAll('.pestanas button').forEach(b => b.addEventListener('click', () => ponerModo(b.dataset.modo)));

function actualizarVisibilidad() {
  const enMontaje = modo === 'montaje', ultimo = paso === PASOS.length - 1;
  elec.visible = !enMontaje || ultimo;
  capaCables.visible = !enMontaje || ultimo;
  const fantasma = modo === 'elec';
  for (const p of Object.values(piezas)) {
    const mt = p.malla.material;
    const op = fantasma ? 0.12 : p.opacidad;
    mt.transparent = op < 1; mt.opacity = op; mt.depthWrite = op >= 1;
    mt.emissive.set(p === selPieza ? 0x3a6dff : 0x000000); mt.emissiveIntensity = p === selPieza ? 0.55 : 0;
  }
  for (const c of cables) {
    const foco = selCable ? c === selCable : selHaz ? c.haz === selHaz : true;
    const mt = c.malla.material;
    mt.opacity = foco ? 1 : opacResto; mt.depthWrite = foco;
    mt.emissiveIntensity = (selCable && c === selCable) ? 0.75 : (selHaz && foco) ? 0.35 : 0;
    c.malla.renderOrder = foco ? 2 : 1;
  }
  for (const [k, m] of Object.entries(comps)) {
    const ms = Array.isArray(m.material) ? m.material : [m.material];
    for (const mt of ms) { mt.emissive?.set(k === selComp ? 0x3a6dff : 0); mt.emissiveIntensity = k === selComp ? 0.5 : 0; }
  }
}

// ------------------------------------------------------------------ panel de información
const panel = $('#panel');
function chip(t, clase = '') { return `<span class="chip ${clase}">${esc(t)}</span>`; }
function info(que) {
  let h = '';
  if (que === null) {
    h = `<h3>Explora el brazo</h3>
      <p>Haz <b>click en cualquier pieza</b> para ver qué es: se sale de su sitio y aquí te cuento para qué sirve. Vuelve a hacer click (o en el fondo) para devolverla.</p>
      <p>Mueve las articulaciones con los deslizadores de abajo o pulsa <b>Demo</b> para ver el movimiento del ensayo real.</p>
      <p>Arrastra para girar la vista, rueda para acercar, botón derecho para desplazar.</p>
      <h4>Las 5 articulaciones</h4>
      <ul class="lista-art">
        <li><i style="background:#7d8794"></i><b>Base</b>: motor DC con encoder + PID</li>
        <li><i style="background:#c8323a"></i><b>Hombro</b>: motor DC con encoder + PID</li>
        <li><i style="background:#d9b44a"></i><b>Codo</b>: servo MG90S</li>
        <li><i style="background:#3d86f0"></i><b>Muñeca</b>: servo MG90S</li>
        <li><i style="background:#2fbf68"></i><b>Pinza</b>: servo MG90S</li>
      </ul>`;
  } else if (que === 'demo') {
    h = `<h3>Demo: «Recoger y dejar»</h3><p>Es el movimiento del ensayo de repetibilidad real del 14 de diciembre: arriba al centro, coger abajo a la derecha, arriba al centro y dejar abajo a la izquierda.</p>
      <p>Las bolas naranjas son los 4 puntos mandados; la verde, el siguiente objetivo. Con PID el brazo llegó de media a <b>1,6 mm</b> del punto; sin PID, a 7,4 mm.</p>`;
  } else if (que === 'elec') {
    h = panelElec();
  } else if (que?.pieza) {
    const p = que.pieza, i = p.info, vol = M.piezas[p.clave]?.vol_cm3;
    h = `<div class="cab">${chip(TIPOS[i.tipo] || i.tipo, i.tipo)}${i.esquematico ? chip('representación', 'aviso') : ''}</div>
      <h3>${esc(i.nombre)}</h3><p>${esc(i.desc || '')}</p>
      ${i.datos ? '<ul>' + i.datos.map(d => `<li>${esc(d)}</li>`).join('') + '</ul>' : ''}
      ${i.nota ? `<div class="nota"><b>Lo que aprendimos</b><br>${esc(i.nota)}</div>` : ''}
      ${vol && i.tipo === 'impreso' ? `<p class="peq">Volumen en el CAD: ${vol.toLocaleString('es')} cm³ (≈ ${Math.round(vol * 1.27 * 0.45)} g en PETG con relleno efectivo del 45 %, estimado).</p>` : ''}
      <p class="peq">Va en: <b>${{base: 'la base (fija)', torreta: 'la torreta (gira con la base)', brazo: 'el brazo (gira con el hombro)', antebrazo: 'el antebrazo (gira con el codo)', pinza: 'la pinza (gira con la muñeca)'}[p.eslabon]}</b></p>
      <button class="btn" id="btn-soltar">Devolver a su sitio</button>`;
  } else if (que?.comp) {
    const d = COMPONENTES[que.comp];
    const conect = cables.filter(c => c.a.startsWith(prefComp(que.comp)) || c.de?.startsWith(prefComp(que.comp)));
    h = `<div class="cab">${chip('Electrónica', 'electronica')}</div><h3>${esc(d.nombre)}</h3><p>${esc(d.desc || '')}</p>
      ${d.datos ? '<ul>' + d.datos.map(x => `<li>${esc(x)}</li>`).join('') + '</ul>' : ''}
      ${d.nota ? `<div class="nota">${esc(d.nota)}</div>` : ''}
      ${conect.length ? `<h4>Cables que llegan aquí (${conect.length})</h4><div class="lista-cables">${conect.map(filaCable).join('')}</div>` : ''}`;
  }
  panel.innerHTML = h;
  panel.scrollTop = 0;
  $('#btn-soltar')?.addEventListener('click', soltarPieza);
  enlazarFilas();
}
const prefComp = k => ({esp: 'esp:', tb: 'tb:', proto: 'riel:', ubec: 'ubec:', lipo: 'lipo:', sw: 'sw:', p12: 'pal:12', pgnd: 'pal:GND', p5: 'pal:5'}[k]);
function filaCable(c) {
  return `<button class="fila-cable ${c === selCable ? 'sel' : ''}" data-cable="${c.id}"><i style="background:${c.color}"></i><span>${esc(c.haz in HACES ? c.haz + ' · ' + c.nombre : c.nombre)}</span></button>`;
}
function enlazarFilas() {
  panel.querySelectorAll('[data-cable]').forEach(b => {
    b.addEventListener('click', () => { if (modo !== 'elec') ponerModo('elec'); seleccionarCable(porId[b.dataset.cable]); });
    b.addEventListener('mouseenter', () => { if (!selCable) { hoverCable = porId[b.dataset.cable]; } });
    b.addEventListener('mouseleave', () => { hoverCable = null; });
  });
  panel.querySelectorAll('[data-haz]').forEach(b => b.addEventListener('click', () => seleccionarHaz(b.dataset.haz)));
  panel.querySelector('#opac-resto')?.addEventListener('input', e => { opacResto = +e.target.value; actualizarVisibilidad(); });
  panel.querySelector('#btn-seguir')?.addEventListener('click', () => sigue ? pararSeguir() : seguir(selCable));
  panel.querySelector('#chk-camara')?.addEventListener('change', e => { camSigue = e.target.checked; });
  panel.querySelector('#btn-todos')?.addEventListener('click', () => { selCable = null; selHaz = null; pararSeguir(); actualizarVisibilidad(); info('elec'); });
}
let hoverCable = null, camSigue = true, selComp = null;
function panelElec() {
  if (selCable) {
    const c = selCable;
    return `<div class="cab">${chip(TIPOS_CABLE[c.tipo], 'cable-' + c.tipo)}${chip(GRUPOS[c.haz])}</div>
      <h3><i class="muestra" style="background:${c.color}"></i>${esc(c.nombre)}</h3>
      <p class="ruta"><b>De:</b> ${esc(c.de ? nombrePunto(c.de) : HACES[c.haz].nombre)}<br><b>A:</b> ${esc(nombrePunto(c.a))}</p>
      <p>${esc(c.que)}</p>
      <div class="seguir"><button class="btn primario" id="btn-seguir">${sigue ? '■ Parar' : '▶ Seguir el recorrido'}</button>
        <label class="peq"><input type="checkbox" id="chk-camara" ${camSigue ? 'checked' : ''}> la cámara lo sigue</label></div>
      <div id="etapa" class="etapa">${sigue ? '' : 'Pulsa «Seguir el recorrido» para ver por dónde va.'}</div>
      <label class="opac">Resto de cables <input type="range" id="opac-resto" min="0" max="1" step="0.02" value="${opacResto}"></label>
      <button class="btn" id="btn-todos">← Ver todos los cables</button>
      ${c.haz in HACES ? `<h4>Mismo mazo: ${esc(HACES[c.haz].nombre)}</h4><div class="lista-cables">${cables.filter(x => x.haz === c.haz).map(filaCable).join('')}</div>` : ''}`;
  }
  const grupos = Object.keys(GRUPOS).map(g => {
    const cs = cables.filter(c => c.haz === g);
    return `<details ${selHaz === g ? 'open' : ''}><summary><span data-haz="${g}" class="enl">${esc(GRUPOS[g])}</span> <small>${cs.length}</small></summary><div class="lista-cables">${cs.map(filaCable).join('')}</div></details>`;
  }).join('');
  return `<h3>Electrónica y cables</h3>
    <p>Cada motor y cada servo manda su mazo de cables por dentro del brazo hasta la base, y de ahí a la <b>mesa de electrónica</b>: batería, interruptor, UBEC, driver TB6612, protoboard y ESP32.</p>
    <p><b>Haz click en un cable</b> (en el 3D o en la lista) para resaltarlo y seguir su recorrido. Mueve una articulación y verás parpadear los cables que trabajan.</p>
    ${selHaz ? `<p class="peq">Resaltado: ${esc(GRUPOS[selHaz])}. <a href="#" id="btn-todos-l">ver todos</a></p>` : ''}
    <label class="opac">Opacidad de los no seleccionados <input type="range" id="opac-resto" min="0" max="1" step="0.02" value="${opacResto}"></label>
    <div class="leyenda-cables">${Object.entries({potencia: '#d42a2a', encoder: '#f2d22a', senal: '#3d8bfd', alim: '#f08a24', gnd: '#202020'}).map(([t, col]) => `<span><i style="background:${col}"></i>${TIPOS_CABLE[t]}</span>`).join('')}</div>
    ${grupos}`;
}
function seleccionarCable(c) {
  selCable = c; selHaz = null; selComp = null; pararSeguir(); actualizarVisibilidad(); info('elec');
}
function seleccionarHaz(h) {
  if (modo !== 'elec') ponerModo('elec');
  selHaz = selHaz === h ? null : h; selCable = null; pararSeguir(); actualizarVisibilidad(); info('elec');
}
function seleccionarComp(k) {
  selComp = k; selCable = null; selHaz = null;
  soltarPieza(true);
  actualizarVisibilidad(); info({comp: k});
}

// recorrido
function seguir(c) {
  if (!c) return;
  const L = c.curva.getLength();
  sigue = {c, t0: performance.now(), dur: Math.max(4000, Math.min(11000, L * 14))};
  bola.visible = true; bola.material.color.set(c.color === '#202020' ? '#aaaaaa' : c.color); halo.material.color.copy(bola.material.color);
  const b = $('#btn-seguir'); if (b) b.textContent = '■ Parar';
}
function pararSeguir() {
  sigue = null; bola.visible = false;
  const b = $('#btn-seguir'); if (b) b.textContent = '▶ Seguir el recorrido';
}
function pasoSeguir(ahora) {
  if (!sigue) return;
  let u = (ahora - sigue.t0) / sigue.dur;
  if (u > 1.25) { sigue.t0 = ahora; u = 0; }
  const uu = Math.max(0, Math.min(1, u)), p = sigue.c.curva.getPointAt(uu);
  bola.position.copy(p);
  halo.scale.setScalar(1 + 0.25 * Math.sin(ahora / 120));
  if (camSigue) { orb.target.lerp(p, 0.06); }
  let txt = sigue.c.etapas[0]?.[1] || '';
  for (const [f, t] of sigue.c.etapas) if (uu >= f) txt = t;
  const e = $('#etapa'); if (e && e.textContent !== txt) e.textContent = txt;
}

// ------------------------------------------------------------------ piezas: seleccionar y despiece
function elegirPieza(p) {
  if (selPieza === p) { soltarPieza(); return; }
  if (selPieza) selPieza.popObj = 0;
  selPieza = p; selComp = null; p.popObj = 1;
  actualizarVisibilidad(); info({pieza: p});
}
function soltarPieza(sinPanel) {
  if (selPieza) selPieza.popObj = 0;
  selPieza = null; actualizarVisibilidad();
  if (!sinPanel && modo === 'explorar') info(null);
}
$('#despiece').addEventListener('input', e => { despiece = +e.target.value; });
function colocarPiezas(dt) {
  for (const p of Object.values(piezas)) {
    p.pop += (p.popObj - p.pop) * Math.min(1, dt * 8);
    const d = despiece * p.dist * 1.2 + suave(p.pop) * 70 + p.montaje * 160;
    p.grupo.position.copy(p.base).addScaledVector(p.dir, d);
  }
}

// ------------------------------------------------------------------ montaje
function irPaso(n, sinAnim) {
  paso = Math.max(0, Math.min(PASOS.length - 1, n));
  const ahora = performance.now();
  for (const p of Object.values(piezas)) {
    p.grupo.visible = p.info.paso <= paso + 1;
    p.animIni = p.info.paso === paso + 1 && !sinAnim ? ahora : null;
    p.montaje = p.animIni ? 1 : 0;
  }
  const s = PASOS[paso];
  const lista = Object.values(piezas).filter(p => p.info.paso === paso + 1);
  panel.innerHTML = `<div class="cab">${chip('Paso ' + (paso + 1) + ' de ' + PASOS.length, 'paso')}</div><h3>${esc(s.titulo)}</h3><p>${esc(s.texto)}</p>
    ${lista.length ? `<h4>Piezas de este paso</h4><ul class="piezas-paso">${lista.map(p => `<li data-p="${p.clave}">${esc(p.info.nombre)}</li>`).join('')}</ul>` : ''}
    <div class="nav-pasos"><button class="btn" id="paso-ant" ${paso === 0 ? 'disabled' : ''}>← Anterior</button>
    <button class="btn primario" id="paso-sig">${paso === PASOS.length - 1 ? 'Volver a empezar' : 'Siguiente →'}</button></div>
    <div class="puntos-paso">${PASOS.map((_, i) => `<button data-i="${i}" class="${i === paso ? 'activa' : i < paso ? 'hecho' : ''}" title="${esc(PASOS[i].titulo)}"></button>`).join('')}</div>`;
  $('#paso-ant').onclick = () => irPaso(paso - 1);
  $('#paso-sig').onclick = () => irPaso(paso === PASOS.length - 1 ? 0 : paso + 1);
  panel.querySelectorAll('.puntos-paso button').forEach(b => b.onclick = () => irPaso(+b.dataset.i));
  panel.querySelectorAll('.piezas-paso li').forEach(li => {
    li.onmouseenter = () => { const p = piezas[li.dataset.p]; p.malla.material.emissive.set(0x3a6dff); p.malla.material.emissiveIntensity = 0.6; };
    li.onmouseleave = () => { const p = piezas[li.dataset.p]; p.malla.material.emissiveIntensity = 0; };
  });
  actualizarVisibilidad();
}
function pasoMontaje(ahora) {
  if (modo !== 'montaje') return;
  for (const p of Object.values(piezas)) if (p.animIni) {
    const a = (ahora - p.animIni) / 1300;
    p.montaje = 1 - suave(a);
    if (a >= 1) p.animIni = null;
  }
}

// ------------------------------------------------------------------ ratón
const ray = new THREE.Raycaster(), raton = new THREE.Vector2();
let abajo = null;
const tip = $('#tip');
function coords(e) { const r = ren.domElement.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top, r.width, r.height]; }
function cableCerca(x, y, w, h, maxPx = 9) {
  if (!capaCables.visible) return null;
  let mejor = null, md = maxPx * maxPx;
  for (const c of cables) {
    if (modo === 'elec' && selCable && c !== selCable && opacResto < 0.05) continue;
    for (const p of c.muestras) {
      tmp.copy(p).project(cam);
      const dx = (tmp.x + 1) / 2 * w - x, dy = (1 - tmp.y) / 2 * h - y, d = dx * dx + dy * dy;
      if (d < md && tmp.z < 1) { md = d; mejor = c; }
    }
  }
  return mejor;
}
function objetoBajo(e) {
  const [x, y, w, h] = coords(e);
  raton.set(x / w * 2 - 1, -(y / h) * 2 + 1);
  ray.setFromCamera(raton, cam);
  const vis = mallasClick.filter(m => { let o = m; while (o) { if (!o.visible) return false; o = o.parent; } return true; });
  const hit = ray.intersectObjects(vis, false)[0];
  const cab = (modo === 'elec' || !hit || modo === 'explorar') ? cableCerca(x, y, w, h, modo === 'elec' ? 10 : 6) : null;
  if (modo === 'elec' && cab) return {cable: cab};
  if (hit) {
    if (modo === 'elec' && hit.object.userData.pieza) return cab ? {cable: cab} : null;
    if (cab && modo === 'explorar' && hit.distance > 0) {
      // en explorar, el cable gana solo si está claramente más cerca de la cámara
      const dCab = cab.muestras.reduce((m, p) => Math.min(m, p.distanceTo(cam.position)), 1e9);
      if (dCab < hit.distance - 5) return {cable: cab};
    }
    return hit.object.userData.pieza ? {pieza: hit.object.userData.pieza} : {comp: hit.object.userData.comp};
  }
  return cab ? {cable: cab} : null;
}
ren.domElement.addEventListener('pointerdown', e => { abajo = [e.clientX, e.clientY]; });
ren.domElement.addEventListener('pointerup', e => {
  if (!abajo || Math.hypot(e.clientX - abajo[0], e.clientY - abajo[1]) > 5) return;
  const o = objetoBajo(e);
  if (modo === 'montaje') { if (o?.pieza) { const p = o.pieza; tip.innerHTML = `<b>${esc(p.info.nombre)}</b><br>${esc(p.info.desc || '')}`; tip.style.display = 'block'; } return; }
  if (!o) {
    if (modo === 'explorar') { selComp = null; soltarPieza(); }
    else if (modo === 'elec') { selCable = null; selHaz = null; selComp = null; pararSeguir(); actualizarVisibilidad(); info('elec'); }
    return;
  }
  if (o.cable) { if (modo !== 'elec') ponerModo('elec'); seleccionarCable(o.cable); }
  else if (o.pieza) { if (modo === 'explorar') elegirPieza(o.pieza); }
  else if (o.comp) seleccionarComp(o.comp);
});
let ultimoHover = 0;
ren.domElement.addEventListener('pointermove', e => {
  const ahora = performance.now(); if (ahora - ultimoHover < 50) return; ultimoHover = ahora;
  if (e.buttons) { tip.style.display = 'none'; return; }
  const o = objetoBajo(e);
  const [x, y] = coords(e);
  let t = '';
  if (o?.pieza && modo !== 'elec') t = o.pieza.info.nombre;
  else if (o?.cable) t = (o.cable.haz in HACES ? o.cable.haz + ' · ' : '') + o.cable.nombre + ' → ' + nombrePunto(o.cable.a);
  else if (o?.comp) t = COMPONENTES[o.comp].nombre;
  hoverCable = o?.cable || null;
  ren.domElement.style.cursor = t ? 'pointer' : 'grab';
  if (t) { tip.textContent = t; tip.style.display = 'block'; tip.style.left = (x + 14) + 'px'; tip.style.top = (y + 12) + 'px'; }
  else tip.style.display = 'none';
});
ren.domElement.addEventListener('pointerleave', () => { tip.style.display = 'none'; hoverCable = null; });

// ------------------------------------------------------------------ cámara
let vuelo = null;
const VISTA_ELEC = [[340, 640, 780], [280, 95, 10]];
function volar(pos, obj) {   // en coordenadas de three (y arriba)
  vuelo = {t0: performance.now(), p0: cam.position.clone(), o0: orb.target.clone(), p1: new THREE.Vector3(...pos), o1: new THREE.Vector3(...obj)};
}
cam.position.set(640, 480, 800); orb.target.set(210, 130, -20); orb.update();
$('#btn-vista').addEventListener('click', () => modo === 'elec' ? volar(...VISTA_ELEC) : modo === 'montaje' ? volar([420, 360, 520], [0, 130, 0]) : volar([640, 480, 800], [210, 130, -20]));

// ------------------------------------------------------------------ bucle
let tAnt = performance.now();
function bucle(ahora) {
  const dt = Math.min(0.05, (ahora - tAnt) / 1000); tAnt = ahora;
  pasoDemo(ahora); pasoAnimPose(ahora); pasoMontaje(ahora);
  colocarPiezas(dt);
  if (cablesSucios && capaCables.visible) construirHaces();
  if (vuelo) {
    const a = suave((ahora - vuelo.t0) / 1100);
    cam.position.lerpVectors(vuelo.p0, vuelo.p1, a); orb.target.lerpVectors(vuelo.o0, vuelo.o1, a);
    if (a >= 1) vuelo = null;
  }
  pasoSeguir(ahora);
  // cables que trabajan: parpadean al mover su articulación
  for (const c of cables) {
    const mt = c.malla.material;
    const base = (selCable && c === selCable) ? 0.75 : (selHaz && c.haz === selHaz) ? 0.35 : 0;
    let extra = 0;
    const act = actividad[c.actHaz];
    if (act && ahora - act < 700 && (c.tipo === 'potencia' || c.tipo === 'senal' || c.tipo === 'encoder'))
      extra = (1 - (ahora - act) / 700) * (0.5 + 0.5 * Math.sin(ahora / 55));
    if (c === hoverCable && c !== selCable) extra = Math.max(extra, 0.5);
    mt.emissiveIntensity = Math.max(base, extra);
  }
  orb.update();
  ren.render(escena, cam);
  moverEtiquetas();
  requestAnimationFrame(bucle);
}
redim();
info(null);
requestAnimationFrame(bucle);

// ------------------------------------------------------------------ el resto de la página
iniciarPID();
iniciarResultados(E);

// para las pruebas automáticas
window.VISOR = {cables, piezas, ponerModo, ponerArt, elegirPieza: k => elegirPieza(piezas[k]), seleccionarCable: id => seleccionarCable(porId[id]), seguir: () => seguir(selCable),
  irPaso, volar, cam, orb, ren, escena, despiece: v => { despiece = v; }, pararDemo, lanzarDemo, seleccionarComp,
  render: () => { colocarPiezas(1); if (cablesSucios) construirHaces(); orb.update(); ren.render(escena, cam); moverEtiquetas(); }};
