// Escena de estudio para sacar renders del brazo (montado y despiezado).
import * as THREE from 'three';
import {toCreasedNormals} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {EffectComposer} from 'three/examples/jsm/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/examples/jsm/postprocessing/RenderPass.js';
import {GTAOPass} from 'three/examples/jsm/postprocessing/GTAOPass.js';
import {OutputPass} from 'three/examples/jsm/postprocessing/OutputPass.js';

const W = 2400, H = 1600;
const ren = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
ren.setPixelRatio(1); ren.setSize(W, H);
ren.outputColorSpace = THREE.SRGBColorSpace;
ren.toneMapping = THREE.NeutralToneMapping; ren.toneMappingExposure = 1.0;
ren.shadowMap.enabled = true; ren.shadowMap.type = THREE.PCFSoftShadowMap;
document.body.appendChild(ren.domElement);
const esc = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(ren);
esc.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
esc.environmentIntensity = 0.4;

function fondo(c1, c2) {
  const c = document.createElement('canvas'); c.width = 16; c.height = 512; const g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, 512); gr.addColorStop(0, c1); gr.addColorStop(1, c2);
  g.fillStyle = gr; g.fillRect(0, 0, 16, 512);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
const suelo = new THREE.Mesh(new THREE.PlaneGeometry(6000, 6000), new THREE.ShadowMaterial({opacity: 0.22}));
suelo.rotation.x = -Math.PI / 2; suelo.receiveShadow = true; esc.add(suelo);
const llave = new THREE.DirectionalLight(0xffffff, 2.2); llave.position.set(-260, 1600, 520); llave.castShadow = true;
llave.shadow.mapSize.set(4096, 4096); llave.shadow.radius = 6; llave.shadow.bias = -0.0004; llave.shadow.normalBias = 0.6;
Object.assign(llave.shadow.camera, {left: -700, right: 700, top: 900, bottom: -500, near: 10, far: 3000});
esc.add(llave);
const relleno = new THREE.DirectionalLight(0xdfe8ff, 0.6); relleno.position.set(700, 300, 300); esc.add(relleno);
const contra = new THREE.DirectionalLight(0xffffff, 1.4); contra.position.set(200, 500, -900); esc.add(contra);
esc.add(new THREE.HemisphereLight(0xffffff, 0x8a8f99, 0.35));

const raiz = new THREE.Group(); raiz.rotation.x = -Math.PI / 2; esc.add(raiz);
// J = articulación; sep = desplazamiento del despiece (los eslabones de después cuelgan de sep, así se acumula)
const J = {base: new THREE.Group()}, sep = {base: new THREE.Group()}; raiz.add(J.base); J.base.add(sep.base);
const z = {torreta: ['base', 77], brazo: ['torreta', 41.74], antebrazo: ['brazo', 121.99], pinza: ['antebrazo', 52.02]};
for (const [k, [p, d]] of Object.entries(z)) { J[k] = new THREE.Group(); J[k].position.z = d; sep[p].add(J[k]); sep[k] = new THREE.Group(); J[k].add(sep[k]); }

const COL = {base: 0x6f7a87, torreta: 0xc01f2c, brazo: 0xe0a91c, antebrazo: 0x1f6fe0, pinza: 0x17a556};
const TIPO = {hom_motor: 'motor', codo_motor: 'motor', motor_base: 'motor', servo_muneca: 'servo', servo_pinza: 'servo',
  hom_tornillos: 'tornillo', codo_tornillos: 'tornillo', base_corona: 'rodamiento'};
const EXPL = {
  base_placa: [0, 0, -1, 0.6], base_carcasa: [0, 0, 0, 0], motor_base: [0, 0, 1, 0.9], base_corona: [0, 0, 1, 1.9], tor_plato: [0, 0, 1, 1.4],
  tor_cuerpo: [0, 0, 0, 0], hom_carcasa_a: [0, -1, 0, 0.9], hom_carcasa_b: [0, 1, 0, 0.55], hom_tapa: [0, -1, 0, 1.9], hom_soporte_motor: [0, 1, 0, 1.25],
  hom_motor: [0, 1, 0, 2.3], hom_acople: [0, -1, 0, 0.25], hom_tornillos: [0, 1, 0, 1.8],
  brazo: [0, 0, 0, 0], codo_carcasa_a: [0, 1, 0, 0.55], codo_carcasa_b: [0, -1, 0, 0.9], codo_tapa: [0, 1, 0, 1.9], codo_soporte: [0, -1, 0, 1.25],
  codo_motor: [0, -1, 0, 2.3], codo_acople: [0, 1, 0, 0.25], codo_tornillos: [0, -1, 0, 1.8],
  antebrazo: [0, 0, 0, 0], servo_muneca: [1, 0, 0, 1.4],
  pinza_adaptador: [0, 0, -1, 0.35], pinza_base: [0, 0, 0, 0], servo_pinza: [-1, 0, 0, 1.3], dedo_a: [0, 0, 1, 0.7], dedo_b: [0, 0, 1, 0.7],
};
const b64 = (s, T) => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); };
function geo(p) {
  const v = b64(p.v, Int16Array), f = new Float32Array(v.length); for (let i = 0; i < v.length; i++) f[i] = v[i] / 50;
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(f, 3));
  g.setIndex(new THREE.BufferAttribute(b64(p.f, p.i32 ? Uint32Array : Uint16Array), 1)); return g;
}
const piezas = [];
let o_col = {};
function material(clave, link, clay) {
  const t = TIPO[clave];
  if (clay) return new THREE.MeshPhysicalMaterial({color: t === 'tornillo' ? 0xb8bcc2 : t === 'motor' ? 0x9a9ea5 : 0xe4e3df, roughness: t ? 0.35 : 0.6, metalness: t === 'tornillo' || t === 'motor' ? 0.6 : 0});
  if (t === 'motor') return new THREE.MeshPhysicalMaterial({color: 0x8d939b, metalness: 0.85, roughness: 0.32});
  if (t === 'tornillo') return new THREE.MeshPhysicalMaterial({color: 0xd6d9de, metalness: 1, roughness: 0.22});
  if (t === 'rodamiento') return new THREE.MeshPhysicalMaterial({color: 0xc7ccd2, metalness: 0.9, roughness: 0.28});
  if (t === 'servo') return new THREE.MeshPhysicalMaterial({color: 0x1f3f9e, roughness: 0.35, clearcoat: 0.6, clearcoatRoughness: 0.3});
  // PETG impreso: plástico satinado
  return new THREE.MeshPhysicalMaterial({color: (o_col[link] ?? COL[link]), roughness: 0.42, metalness: 0, clearcoat: 0.25, clearcoatRoughness: 0.55, sheen: 0.2});
}
function crear(clave, g, link, clay) {
  const m = new THREE.Mesh(toCreasedNormals(g, Math.PI / 180 * 30), material(clave, link, clay));
  m.castShadow = true; m.receiveShadow = true;
  const grp = new THREE.Group(); grp.add(m); sep[link].add(grp);
  const e = EXPL[clave] || [0, 0, 0, 0];
  piezas.push({clave, link, grp, dir: new THREE.Vector3(e[0], e[1], e[2]), k: e[3]});
}
function construir(clay) {
  const M = window.MODELO.piezas;
  for (const [k, p] of Object.entries(M)) crear(k, geo(p), p.link, clay);
  const g = geo(M.hom_motor); g.applyMatrix4(new THREE.Matrix4().set(1, 0, 0, 7.1, 0, 0, 1, -41.7, 0, -1, 0, 90.8, 0, 0, 0, 1));
  crear('motor_base', g, 'base', clay);
}
const cam = new THREE.PerspectiveCamera(28, W / H, 10, 10000);
const comp = new EffectComposer(ren);
comp.setSize(W, H);
comp.addPass(new RenderPass(esc, cam));
const ao = new GTAOPass(esc, cam, W, H);
ao.updateGtaoMaterial({radius: 18, distanceExponent: 1.5, thickness: 4, scale: 1.2});
ao.blendIntensity = 0.9;
comp.addPass(ao);
comp.addPass(new OutputPass());

window.RENDER = (o) => {
  o_col = o.col || {};
  if (!piezas.length || o.clay !== window._clay || o.recrear) { piezas.forEach(p => p.grp.parent.remove(p.grp)); piezas.length = 0; construir(o.clay); window._clay = o.clay; }
  esc.background = fondo(o.bg1 || '#f4f5f7', o.bg2 || '#d9dde3');
  suelo.material.opacity = o.sombra ?? 0.28;
  llave.intensity = o.luz ?? 2.4;
  const q = o.q || {b: 0, h: 0, c: 0, m: 0, pz: 30};
  J.torreta.rotation.z = q.b * Math.PI / 180; J.brazo.rotation.y = q.h * Math.PI / 180; J.antebrazo.rotation.y = q.c * Math.PI / 180; J.pinza.rotation.z = q.m * Math.PI / 180;
  const D = o.despiece || 0;
  const sz = {base: 0, torreta: 70, brazo: 150, antebrazo: 240, pinza: 330};
  for (const k of Object.keys(sep)) sep[k].position.z = 0;
  // separación entre eslabones (acumulada por la cadena)
  sep.torreta.position.z = D * 70; sep.brazo.position.z = D * 70; sep.antebrazo.position.z = D * 80; sep.pinza.position.z = D * 80;
  for (const p of piezas) p.grp.position.copy(p.dir).multiplyScalar(D * p.k * (o.esp || 55));
  const w = o.w || W, h = o.h || H; ren.setSize(w, h); comp.setSize(w, h); ao.setSize(w, h); cam.aspect = w / h;
  cam.fov = o.fov || 28;
  raiz.updateMatrixWorld(true);
  if (o.dir) {   // encuadre automático: la esfera que envuelve el brazo cabe en la foto
    const caja = new THREE.Box3();
    for (const p of piezas) if (!o.solo || o.solo.includes(p.link)) caja.expandByObject(p.grp);
    const esf = caja.getBoundingSphere(new THREE.Sphere());
    const vf = cam.fov * Math.PI / 180, hf = 2 * Math.atan(Math.tan(vf / 2) * cam.aspect);
    const d = esf.radius * (o.margen || 1.08) / Math.sin(Math.min(vf, hf) / 2);
    const c = esf.center.clone().add(new THREE.Vector3(...(o.desp || [0, 0, 0])));
    cam.position.copy(c).addScaledVector(new THREE.Vector3(...o.dir).normalize(), d); cam.lookAt(c);
    o.mira = [c.x, c.y, c.z];
  } else { cam.position.set(...o.cam); cam.lookAt(...o.mira); }
  cam.updateProjectionMatrix();
  llave.target.position.set(o.mira[0], 0, o.mira[2]); llave.target.updateMatrixWorld();
  ao.enabled = o.ao !== false;
  comp.render();
  return ren.domElement.toDataURL('image/png');
};
window.LISTO = true;
