// Gráfica del ensayo real de repetibilidad: error de cada llegada, con y sin PID.
const NS = 'http://www.w3.org/2000/svg';
const MODOS = [{k: 'pid', nom: 'Con PID', serie: 'var(--serie-1)'}, {k: 'cnt', nom: 'Sin PID', serie: 'var(--serie-2)'}];
const fmt = (v, d = 2) => v.toLocaleString('es', {minimumFractionDigits: d, maximumFractionDigits: d});

export function iniciarResultados(E) {
  const caja = document.getElementById('res-grafica');
  if (!caja) return;
  const filtros = document.getElementById('res-filtros'), tip = document.getElementById('res-tip');
  let punto = -1;
  // los puntos 0 y 2 son el mismo sitio ("arriba centro")
  const opciones = [[-1, 'Todos los puntos'], [0, 'Arriba centro'], [1, 'Coger (derecha)'], [3, 'Dejar (izquierda)']];
  filtros.innerHTML = opciones.map(([i, t]) => `<button data-i="${i}" class="${i === punto ? 'activa' : ''}">${t}</button>`).join('');
  filtros.querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
    punto = +b.dataset.i; filtros.querySelectorAll('button').forEach(x => x.classList.toggle('activa', x === b)); dibujar();
  }));
  const vale = l => punto === -1 || l.punto === punto || (punto === 0 && l.punto === 2);

  function dibujar() {
    const W = caja.clientWidth, H = 230, m = {l: 92, r: 24, t: 28, b: 40};
    const xmax = 12, X = v => m.l + v / xmax * (W - m.l - m.r);
    const filaY = i => m.t + 30 + i * 80;
    const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('width', W); svg.setAttribute('height', H); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Error de cada llegada en milímetros, con PID y sin PID');
    const add = (tag, at, txt) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (txt !== undefined) e.textContent = txt; svg.appendChild(e); return e; };
    for (let v = 0; v <= xmax; v += 2) {
      add('line', {x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, class: 'rej'});
      add('text', {x: X(v), y: H - m.b + 18, class: 'eje', 'text-anchor': 'middle'}, v + (v === xmax ? ' mm' : ''));
    }
    add('text', {x: (m.l + W - m.r) / 2, y: H - 4, class: 'eje', 'text-anchor': 'middle'}, 'distancia de la punta al punto mandado');
    add('line', {x1: X(5), x2: X(5), y1: m.t - 8, y2: H - m.b, class: 'tol'});
    add('text', {x: X(5) + 5, y: m.t - 12, class: 'eje'}, 'tolerancia 5 mm');
    MODOS.forEach((md, i) => {
      const ls = E.llegadas.filter(l => l.modo === md.k && vale(l)), y0 = filaY(i);
      add('text', {x: m.l - 12, y: y0 + 4, class: 'fila', 'text-anchor': 'end'}, md.nom);
      const media = ls.reduce((s, l) => s + l.err, 0) / ls.length;
      add('line', {x1: X(media), x2: X(media), y1: y0 - 26, y2: y0 + 26, class: 'media'});
      add('text', {x: X(media), y: y0 + 40, class: 'eje fuerte', 'text-anchor': 'middle'}, 'media ' + fmt(media) + ' mm');
      ls.forEach((l, j) => {
        const jit = (((l.rep * 7 + l.punto * 13) % 11) / 10 - 0.5) * 34;
        const c = add('circle', {cx: X(Math.min(l.err, xmax)), cy: y0 + jit, r: 5, fill: md.serie, class: 'punto'});
        c.addEventListener('pointerenter', e => {
          tip.innerHTML = `<b>${md.nom}</b> · repetición ${l.rep + 1}<br>${E.puntos[l.punto].nombre}<br>error <b>${fmt(l.err)} mm</b> · ${fmt(l.t)} s`;
          const r = caja.getBoundingClientRect(); tip.style.display = 'block';
          tip.style.left = Math.min(e.clientX - r.left + 12, W - 190) + 'px'; tip.style.top = (e.clientY - r.top - 50) + 'px';
          c.setAttribute('r', 7);
        });
        c.addEventListener('pointerleave', () => { tip.style.display = 'none'; c.setAttribute('r', 5); });
      });
    });
    caja.querySelector('svg')?.remove(); caja.prepend(svg);
    // tabla
    const filas = MODOS.map(md => {
      const ls = E.llegadas.filter(l => l.modo === md.k && vale(l));
      const med = ls.reduce((s, l) => s + l.err, 0) / ls.length, t = ls.reduce((s, l) => s + l.t, 0) / ls.length;
      const ok = ls.filter(l => l.err < 5).length / ls.length * 100;
      return `<tr><th>${md.nom}</th><td>${ls.length}</td><td>${fmt(med)} mm</td><td>${fmt(Math.max(...ls.map(l => l.err)))} mm</td><td>${fmt(ok, 0)} %</td><td>${fmt(t)} s</td></tr>`;
    }).join('');
    document.getElementById('res-tabla').innerHTML = `<table><thead><tr><th></th><th>Llegadas</th><th>Error medio</th><th>Peor</th><th>&lt; 5 mm</th><th>Tiempo medio</th></tr></thead><tbody>${filas}</tbody></table>`;
  }
  new ResizeObserver(dibujar).observe(caja);
  dibujar();
}
