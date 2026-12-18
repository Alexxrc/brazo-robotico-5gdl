"""
Dashboard 3D del brazo para el firmware mando_brazo (PID en el hombro), con CINEMATICA INVERSA.

    python dashboard.py                 # conecta al ESP32 en COM5
    python dashboard.py --puerto COM7
    python dashboard.py --sim           # sin brazo (simulador)

Abre solo el navegador en http://localhost:8000.
Necesita: pyserial (python -m pip install pyserial). Para "Sincronizar gemelo digital" tambien numpy
(python -m pip install numpy). El resto es la biblioteca estandar.
Todo lo que se ajusta (rangos, CPR, sentidos, ganancias del PID, gemelo y red) se guarda en el ESP32 y ademas en
config_brazo.json (junto a este archivo). Al arrancar, si el ESP32 tiene otros rangos o ganancias, se le ponen los del
archivo (el CPR y los sentidos mandan los del ESP32, porque se calibran en el).
three.js va incluido en la carpeta lib (no hace falta internet).
Cierra el monitor serie del Arduino IDE para liberar el puerto. El mando PS4 puede seguir conectado a la vez.
"""
import argparse, json, math, os, sys, threading, time, webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path: sys.path.insert(0, AQUI)      # gemelo_brazo.py
MALLAS = None
for _c in [os.path.join(AQUI, 'mallas'), os.path.join(AQUI, '..', 'gemelo', 'brazo', 'meshes')]:
    if os.path.isfile(os.path.join(_c, 'brazo.stl')):
        MALLAS = os.path.normpath(_c); break

# Articulaciones: clave = letra de la orden del firmware. min/max = topes absolutos (grados del firmware).
ARTIC = {
    'b':  dict(nombre='Base',   tipo='DC + encoder', min=-270, max=270),
    'h':  dict(nombre='Hombro', tipo='DC + PID',     min=-180, max=180),
    'c':  dict(nombre='Codo',   tipo='servo',        min=-90,  max=90),
    'm':  dict(nombre='Muñeca', tipo='servo (giro)', min=-90,  max=90),
    'pz': dict(nombre='Pinza',  tipo='servo',        min=0,    max=30),
}
ORDEN = ['b', 'h', 'c', 'm', 'pz']
ABS = {k: (v['min'], v['max']) for k, v in ARTIC.items()}   # topes absolutos del dashboard
# Los RANGOS de trabajo los guarda el ESP32 (orden "lim"); el dashboard los lee al conectar.
# Estos son los de por defecto del firmware, hasta que llegue la respuesta:
for _k, _r in {'b': (-178.5, 135.7), 'h': (-85, 86.9), 'c': (-90, 65), 'm': (-90, 90), 'pz': (0, 30)}.items():
    ARTIC[_k]['min'], ARTIC[_k]['max'] = _r

# ---- Relacion entre los grados del firmware y el modelo 3D:  modelo = SIGNO * firmware + CERO
# Con todo a 0 el brazo tiene que estar RECTO HACIA ARRIBA. Si al mover una articulacion el modelo va
# al reves que el brazo real, cambia su SIGNO a -1. Si el 0 del servo no es "recto", pon aqui cuantos
# grados tiene el modelo cuando el firmware dice 0 (por ejemplo el codo).
SIGNO_MODELO = {'b': 1, 'h': 1, 'c': 1, 'm': 1, 'pz': 1}
CERO_MODELO = {'b': 0, 'h': 0, 'c': 0, 'm': 0, 'pz': 0}

# ---- Geometria (mm, del CAD de Onshape / brazo.urdf). La punta de la pinza esta PINZA mm despues del eje de la muñeca.
GEOM = dict(z_base=77.0, z_hombro=41.74, l_brazo=121.99, l_antebrazo=52.02, pinza=90.0)   # antebrazo final (codo MG90S), 18-dic

FICH_PUNTOS = os.path.join(AQUI, 'puntos.json')
def recortar(k, v):
    return max(ARTIC[k]['min'], min(ARTIC[k]['max'], v))


estado = dict(conectado=False, modo='', real={k: 0.0 for k in ORDEN}, objetivo={k: 0.0 for k in ORDEN},
              base_activa=False, hombro_activo=False, pid=True, mando=False, cuentas={'b': 0, 'h': 0},
              pwm={'b': 0, 'h': 0}, t=0.0, log=[], trayectoria=0,
              lims={k: [ARTIC[k]['min'], ARTIC[k]['max']] for k in ORDEN}, lims_ok=False,
              par={'b': None, 'h': None}, cfg_ok=False)
cerrojo = threading.Lock()


def anotar(txt):
    with cerrojo:
        estado['log'] = (estado['log'] + [txt])[-60:]


def procesar_estado(v):
    """S,b,h,c,m,pz, ob,oh,oc,om,opz, baseActiva,hombroActivo, pidH,mando, cuentasB,cuentasH, pwmB,pwmH [,pidB]"""
    with cerrojo:
        for i, k in enumerate(ORDEN):
            estado['real'][k] = float(v[i]); estado['objetivo'][k] = float(v[5 + i])
        estado['base_activa'] = v[10] == '1'; estado['hombro_activo'] = v[11] == '1'
        estado['pid'] = v[12] == '1'; estado['mando'] = v[13] == '1'
        estado['pid_b'] = (v[18] == '1') if len(v) >= 19 else False
        estado['cuentas'] = {'b': int(v[14]), 'h': int(v[15])}
        estado['pwm'] = {'b': int(v[16]), 'h': int(v[17])}
        estado['t'] = time.time()


def procesar_rangos(v):
    """LIM,bmin,bmax,hmin,hmax,cmin,cmax,mmin,mmax,pzmin,pzmax (lo manda el ESP32 tras "lim")"""
    with cerrojo:
        for i, k in enumerate(ORDEN):
            ARTIC[k]['min'], ARTIC[k]['max'] = float(v[2 * i]), float(v[2 * i + 1])
        estado['lims'] = {k: [ARTIC[k]['min'], ARTIC[k]['max']] for k in ORDEN}
        estado['lims_ok'] = True
        ok = estado['cfg_ok']
    if ok:
        config['rangos'] = {k: list(r) for k, r in estado['lims'].items()}; guardar_cfg()


# ---------------- parametros de base y hombro (linea PAR del firmware) y archivo config_brazo.json
CAMPOS_PAR = ['cpr', 'inv', 'encinv', 'kp', 'ki', 'kd', 'f', 'zm', 'vel', 'v', 'vl', 'zf', 'tol']
GANANCIAS = ['kp', 'ki', 'kd', 'f', 'zm', 'vel', 'v', 'vl', 'zf', 'tol']      # lo que lleva la orden "par b ..."
FICH_CFG = os.path.join(AQUI, 'config_brazo.json')


def cargar_cfg():
    try:
        d = json.load(open(FICH_CFG, encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


config = cargar_cfg()
cerrojo_cfg = threading.Lock()


def guardar_cfg():
    with cerrojo_cfg:
        config['actualizado'] = time.strftime('%Y-%m-%d %H:%M:%S')
        tmp = FICH_CFG + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(config, f, indent=1, ensure_ascii=False)
        os.replace(tmp, FICH_CFG)


def procesar_par(v):
    """PAR,eje,cpr,inv,encinv,kp,ki,kd,f,zm,vel,v,vl,zf,tol"""
    k = v[0]
    if k not in ('b', 'h'): return
    d = {c: float(x) for c, x in zip(CAMPOS_PAR, v[1:])}
    for c in ('cpr', 'inv', 'encinv', 'v', 'vl'): d[c] = int(round(d[c]))
    with cerrojo:
        estado['par'][k] = d
        ok = estado['cfg_ok']
    if ok:                                   # ya se ha sincronizado con el archivo: el archivo sigue al ESP32
        config.setdefault('par', {})[k] = d; guardar_cfg()


def cadena_par(k, d):
    return f'par {k} ' + ' '.join(f'{d[c]:g}' for c in GANANCIAS)


def procesar_linea(l):
    if l.startswith('PAR,'):
        v = l.split(',')[1:]
        if len(v) >= 14:
            try: procesar_par(v)
            except ValueError: pass
        return
    if l.startswith('S,'):
        v = l.split(',')[1:]
        if len(v) >= 18:
            try: procesar_estado(v)
            except ValueError: pass
    elif l.startswith('LIM,'):
        v = l.split(',')[1:]
        if len(v) >= 10:
            try: procesar_rangos(v)
            except ValueError: pass
    elif l.startswith('L,'):
        v = l.split(',')
        if len(v) >= 8:
            try: procesar_L(v)
            except ValueError: pass
    elif l:
        anotar(l)


def pedir_rangos(enlace):
    """Al conectar: lee rangos y parametros del ESP32 y los junta con config_brazo.json.
    Rangos y ganancias: manda el archivo (se le ponen al ESP32 si son distintos). CPR y sentidos: manda el ESP32."""
    tiene_par = lambda: estado['par']['b'] is not None and estado['par']['h'] is not None
    for _ in range(4):
        time.sleep(1.0)
        enlace.enviar('lim'); enlace.enviar('par')
        time.sleep(0.6)
        if estado['lims_ok'] and tiene_par(): break
    if not estado['lims_ok']:
        anotar('! el ESP32 no informa de los rangos: ¿has subido el mando_brazo nuevo?')
    elif not tiene_par():
        anotar('! el ESP32 no informa de sus parámetros (PAR): sube el mando_brazo.ino nuevo para guardar ganancias')
    cambios = []
    if estado['lims_ok'] and isinstance(config.get('rangos'), dict):
        for k in ORDEN:
            r = config['rangos'].get(k)
            if r and len(r) == 2 and (abs(r[0] - ARTIC[k]['min']) > 0.05 or abs(r[1] - ARTIC[k]['max']) > 0.05):
                enlace.enviar(f'lim {k} {r[0]:g} {r[1]:g}'); cambios.append(f'rango {ARTIC[k]["nombre"]}'); time.sleep(0.1)
    if tiene_par() and isinstance(config.get('par'), dict):
        for k in ('b', 'h'):
            a, e = config['par'].get(k), estado['par'][k]
            if not a or any(c not in a for c in GANANCIAS): continue
            if any(abs(a[c] - e[c]) > 1e-3 * max(1, abs(e[c])) for c in GANANCIAS):
                d = dict(e); d.update({c: a[c] for c in GANANCIAS})
                enlace.enviar(cadena_par(k, d)); cambios.append(f'ganancias {ARTIC[k]["nombre"]}'); time.sleep(0.1)
        if cambios: enlace.enviar('guardar')
    if cambios:
        anotar('restaurado desde config_brazo.json: ' + ', '.join(cambios)); time.sleep(0.5)
        enlace.enviar('lim'); enlace.enviar('par'); time.sleep(0.6)
    with cerrojo: estado['cfg_ok'] = True
    if estado['lims_ok']: config['rangos'] = {k: [ARTIC[k]['min'], ARTIC[k]['max']] for k in ORDEN}
    if tiene_par(): config['par'] = {k: dict(estado['par'][k]) for k in ('b', 'h')}
    guardar_cfg()
    anotar('rangos y parámetros leídos del ESP32' + (' (también guardados en config_brazo.json)'))


# ---------------- ENSAYO de repetibilidad: con PID frente a sin PID
# Repite un movimiento (lista de posiciones) N veces en cada modo, espera a que base y hombro se paren en cada
# punto y apunta donde se han quedado (segun los encoders). Guarda todo en la carpeta "ensayos".
CARPETA_ENS = os.path.join(AQUI, 'ensayos')
ens = dict(activo=False, parar=False, fase='', hecho=0, total=0, resultado=None, grabando=False)
muestrasL = []            # (t, angB, objB, pwmB, angH, objH, pwmH) que van llegando (lineas L del firmware)
marca = dict(modo='', rep=-1, punto=-1, t0=0.0)
serie = []                # muestras del ensayo en curso, con su modo / repeticion / punto
grabacion = None          # sincronizacion del gemelo: (ms_esp32, angB, objB, pwmB, angH, objH, pwmH, t_pc)


def procesar_L(v):
    t = time.time()
    m = (t, float(v[2]), float(v[3]), int(v[4]), float(v[5]), float(v[6]), int(v[7]))   # v[1] = ms del ESP32
    with cerrojo:
        muestrasL.append(m)
        if len(muestrasL) > 500: del muestrasL[:100]
        if ens['grabando']:
            serie.append([round(t - marca['t0'], 3), marca['modo'], marca['rep'], marca['punto']] + list(m[1:]))
        if grabacion is not None:
            grabacion.append((int(v[1]),) + m[1:] + (t,))


def punta(q):
    """Punta de la pinza (mm) desde los angulos del firmware: la misma cuenta que el dashboard (directa)."""
    g = lambda k: math.radians(SIGNO_MODELO[k] * q[k] + CERO_MODELO[k])
    L1, L2 = GEOM['l_brazo'], GEOM['l_antebrazo'] + GEOM['pinza']
    b, h, c = g('b'), g('h'), g('c')
    r = L1 * math.sin(h) + L2 * math.sin(h + c)
    return (r * math.cos(b), r * math.sin(b), GEOM['z_base'] + GEOM['z_hombro'] + L1 * math.cos(h) + L2 * math.cos(h + c))


def esperar_parada(p, limite):
    """Espera a que base y hombro esten quietos (0,4 s sin moverse mas de 0,15 grados) con la rampa terminada."""
    t_ini = time.time()
    while time.time() - t_ini < limite:
        if ens['parar']: return False
        time.sleep(0.05)
        with cerrojo:
            ult = [m for m in muestrasL if m[0] > time.time() - 0.4]
        if len(ult) < 8 or time.time() - t_ini < 0.3: continue
        quieto = all(max(m[i] for m in ult) - min(m[i] for m in ult) < 0.15 for i in (1, 4))
        rampa_fin = abs(ult[-1][2] - p['b']) < 0.05 and abs(ult[-1][5] - p['h']) < 0.05
        if quieto and rampa_fin: return True
    return False


def estadistica(lleg, tol_mm, tol_deg):
    """Errores, exactitud y repetibilidad (ISO 9283: RP = media + 3 desviaciones de la distancia al centro)."""
    if not lleg: return None
    n = len(lleg)
    def media(xs): return sum(xs) / len(xs)
    def desv(xs):
        m = media(xs); return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else 0.0
    eb = [l['b'] - l['ob'] for l in lleg]; eh = [l['h'] - l['oh'] for l in lleg]
    cen = {}                                                       # centro de las llegadas de cada punto
    for i in {l['punto'] for l in lleg}:
        g = [l for l in lleg if l['punto'] == i]; cen[i] = [media([l['xyz'][j] for l in g]) for j in range(3)]
    dc = [math.dist(l['xyz'], cen[l['punto']]) for l in lleg]      # distancia al centro de las llegadas de su punto
    do = [math.dist(l['xyz'], l['xyz_obj']) for l in lleg]         # distancia al punto mandado
    return dict(n=n,
                err_b=media([abs(x) for x in eb]), err_h=media([abs(x) for x in eh]),
                max_b=max(abs(x) for x in eb), max_h=max(abs(x) for x in eh),
                sd_b=desv(eb), sd_h=desv(eh),
                exactitud_mm=media([math.dist(cen[l['punto']], l['xyz_obj']) for l in lleg]),   # ISO 9283 AP
                error_mm=media(do), rp_mm=media(dc) + 3 * desv(dc),
                pct_llega=100 * sum(d <= tol_mm for d in do) / n,
                pct_mismo=100 * sum(d <= tol_mm for d in dc) / n,
                pct_art=100 * sum(abs(a) <= tol_deg and abs(b) <= tol_deg for a, b in zip(eb, eh)) / n,
                tiempo=media([l['t'] for l in lleg]), sin_llegar=sum(l['timeout'] for l in lleg))


def correr_ensayo(cfg):
    puntos, reps, modos = cfg['puntos'], cfg['reps'], cfg['modos']
    tol_mm, tol_deg, pausa = cfg['tol_mm'], cfg['tol_deg'], cfg['pausa']
    lleg = []
    with cerrojo:
        serie.clear(); marca.update(modo='', rep=-1, punto=-1, t0=time.time())
    ens.update(activo=True, parar=False, hecho=0, total=len(modos) * reps * len(puntos), resultado=None, fase='empezando')
    anotar(f'ENSAYO: {len(puntos)} puntos x {reps} repeticiones, modos {", ".join(modos)}')
    try:
        enlace.enviar('log 1'); time.sleep(0.3)
        with cerrojo: ens['grabando'] = True
        def mover(p):
            for k in ORDEN:
                if k in p: enlace.enviar(f'{k} {recortar(k, p[k]):.2f}')
        for modo in modos:
            if ens['parar']: break
            enlace.enviar('pid 1' if modo == 'pid' else 'pid 0'); time.sleep(0.4)
            ens['fase'] = f'{"con PID" if modo == "pid" else "sin PID"}: yendo al punto de salida'
            with cerrojo: marca.update(modo=modo, rep=-1, punto=-1)
            mover(puntos[-1]); esperar_parada(puntos[-1], 15); time.sleep(pausa)
            for rep in range(reps):
                for i, p in enumerate(puntos):
                    if ens['parar']: break
                    ens['fase'] = f'{"con PID" if modo == "pid" else "sin PID"}: repetición {rep + 1}/{reps}, punto {i + 1}/{len(puntos)}'
                    t_ini = time.time()
                    with cerrojo: marca.update(rep=rep, punto=i)
                    mover(p)
                    ok = esperar_parada(p, cfg['limite'])
                    t_lleg = time.time() - t_ini
                    time.sleep(pausa)
                    with cerrojo: ult = muestrasL[-5:]
                    if not ult: raise RuntimeError('no llegan datos del firmware (¿mando_brazo nuevo con "log"?)')
                    b = sum(m[1] for m in ult) / len(ult); h = sum(m[4] for m in ult) / len(ult)
                    q = dict(b=b, h=h, c=p['c']); qo = dict(b=p['b'], h=p['h'], c=p['c'])
                    lleg.append(dict(modo=modo, rep=rep, punto=i, t=round(t_lleg, 3), b=round(b, 3), h=round(h, 3),
                                     ob=p['b'], oh=p['h'], xyz=[round(x, 2) for x in punta(q)],
                                     xyz_obj=[round(x, 2) for x in punta(qo)], timeout=not ok))
                    ens['hecho'] += 1
    except Exception as e:
        anotar(f'! ensayo: {e}')
    finally:
        with cerrojo: ens['grabando'] = False
        try: enlace.enviar('log 0'); enlace.enviar('pid 1')
        except Exception: pass
    res = dict(fecha=time.strftime('%Y-%m-%d %H:%M:%S'), simulado=isinstance(enlace, Simulador) or isinstance(enlace, Proceso),
               config={k: v for k, v in cfg.items()}, llegadas=lleg,
               serie=[list(x) for x in serie], columnas=['t', 'modo', 'rep', 'punto', 'angB', 'objB', 'pwmB', 'angH', 'objH', 'pwmH'],
               stats={}, interrumpido=ens['parar'])
    for modo in modos:
        lm = [l for l in lleg if l['modo'] == modo]
        res['stats'][modo] = dict(total=estadistica(lm, tol_mm, tol_deg),
                                  puntos=[estadistica([l for l in lm if l['punto'] == i], tol_mm, tol_deg) for i in range(len(puntos))])
    os.makedirs(CARPETA_ENS, exist_ok=True)
    nombre = time.strftime('%Y%m%d_%H%M%S') + ('_SIMULADO' if res['simulado'] else '')
    json.dump(res, open(os.path.join(CARPETA_ENS, nombre + '.json'), 'w'))
    with open(os.path.join(CARPETA_ENS, nombre + '_llegadas.csv'), 'w') as f:
        f.write('modo,repeticion,punto,tiempo_s,base,hombro,obj_base,obj_hombro,x_mm,y_mm,z_mm,x_obj,y_obj,z_obj,no_llego\n')
        for l in lleg:
            f.write(f"{l['modo']},{l['rep'] + 1},{l['punto'] + 1},{l['t']},{l['b']},{l['h']},{l['ob']},{l['oh']},"
                    f"{','.join(map(str, l['xyz']))},{','.join(map(str, l['xyz_obj']))},{int(l['timeout'])}\n")
    with open(os.path.join(CARPETA_ENS, nombre + '_curvas.csv'), 'w') as f:
        f.write(','.join(res['columnas']) + '\n')
        for x in serie: f.write(','.join(map(str, x)) + '\n')
    res['nombre'] = nombre
    ens.update(activo=False, resultado=res, fase='terminado' if not ens['parar'] else 'parado')
    anotar(f'ENSAYO terminado: guardado en ensayos/{nombre}.json (+ CSV)')


# ---------------- SINCRONIZAR EL GEMELO DIGITAL (brazo real)
# 1. excitacion en lazo abierto (orden "u") de base y hombro, alrededor del centro de su rango
# 2. pasos con el PID que tiene ahora (antes)
# 3. identifica el modelo, entrena la red y hace autotune del PID en el gemelo (gemelo_brazo.py, numpy)
# 4. pone las ganancias nuevas, las guarda (ESP32 + config_brazo.json) y repite los pasos (despues).
#    Si con las nuevas va peor en el brazo real, vuelve a las de antes.
# 5. el gemelo y el gemelo + red repiten los mismos pasos: real / gemelo / gemelo + red
CARPETA_SIN = os.path.join(AQUI, 'sincronizaciones')
sincro = dict(activo=False, parar=False, fase='', pct=0, ultimo=None)
POLL = dict(dt=0.05)


class Parado(Exception):
    pass


def _ult(k, seg=0.4):
    i = 1 if k == 'b' else 4
    with cerrojo: return [(m[0], m[i], m[i + 1]) for m in muestrasL if m[0] > time.time() - seg]


def _angulo(k):
    with cerrojo:
        if not muestrasL or muestrasL[-1][0] < time.time() - 0.5: return None
        return muestrasL[-1][1 if k == 'b' else 4]


def _dormir(s):
    f = time.time() + s
    while time.time() < f:
        if sincro['parar']: raise Parado()
        time.sleep(0.02)


def _esperar_quieto(k, destino, limite):
    t0 = time.time()
    while time.time() - t0 < limite:
        _dormir(0.05)
        u = _ult(k)
        if len(u) < 15 or time.time() - t0 < 0.3: continue
        if max(x[1] for x in u) - min(x[1] for x in u) < 0.15 and abs(u[-1][2] - destino) < 0.05: return True
    return False


def _fase(txt, pct=None):
    sincro['fase'] = txt
    if pct is not None: sincro['pct'] = pct
    anotar('SINCRO: ' + txt)


def _centro(k):
    lo, hi = ARTIC[k]['min'], ARTIC[k]['max']
    return (lo + hi) / 2, min(40.0, 0.3 * (hi - lo)), min(30.0, 0.3 * (hi - lo))   # centro, banda de excitacion, salto


def excitar(k, duracion):
    """Lazo abierto: escalones, PRBS y barrido de frecuencia, sin salirse de centro +- banda."""
    import random
    rnd = random.Random(3)
    centro, banda, _ = _centro(k)
    excitar._i = -1
    enlace.enviar(f'pid {k} 1'); enlace.enviar(f'{k} {centro:.2f}')
    if not _esperar_quieto(k, round(recortar(k, centro), 2), 20): anotar(f'! {k}: no llega al centro, sigo igualmente')
    global grabacion
    with cerrojo: grabacion = []
    t0 = time.time(); tercio = duracion / 3
    niveles = [70, 100, 130, 160, 90, 120, 150, 80]
    sig_cambio, u_prbs, sentido = 0.0, 0, 1
    hist = []
    try:
        while True:
            t = time.time() - t0
            if t > duracion: break
            a = _angulo(k)
            if a is None: raise RuntimeError('no llegan datos del ESP32')
            x = a - centro
            if t < tercio:                                   # escalones con freno entre medias
                i = int(t / 1.0); fase = t - i * 1.0
                if fase < 0.02 or i != getattr(excitar, '_i', -1):
                    excitar._i = i; sentido = -1 if x > 3 else (1 if x < -3 else -sentido)
                u = sentido * niveles[i % len(niveles)] if fase < 0.6 else 0
            elif t < 2 * tercio:                             # PRBS
                if t >= sig_cambio:
                    sig_cambio = t + rnd.uniform(0.08, 0.35)
                    u_prbs = 0 if rnd.random() < 0.15 else rnd.choice([-1, 1]) * rnd.randint(70, 150)
                    if abs(x) > 0.6 * banda and u_prbs * x > 0: u_prbs = -u_prbs
                u = u_prbs
            else:                                            # barrido de frecuencia 0,3 -> 2,5 Hz
                tt = t - 2 * tercio; f = 0.3 + 2.2 * tt / tercio
                u = int(130 * math.sin(2 * math.pi * (0.3 * tt + 1.1 * tt * tt / tercio)))
                if abs(x) > 0.7 * banda and u * x > 0: u = int(-math.copysign(100, x))
            if abs(x) > banda: u = int(-math.copysign(110, x))   # vuelve hacia el centro
            enlace.enviar(f'u {k} {u}')
            hist.append((time.time(), u, a))
            # protecciones: no se mueve con PWM alto (encoder) o va al reves (sentido)
            ult = [h for h in hist if h[0] > time.time() - 1.2]
            if len(ult) > 40 and all(abs(h[1]) >= 90 and h[1] * ult[0][1] > 0 for h in ult) and abs(ult[-1][2] - ult[0][2]) < 0.5:
                raise RuntimeError(f'{ARTIC[k]["nombre"]}: con PWM alto no se mueve (¿encoder o motor?)')
            ult = [h for h in hist if h[0] > time.time() - 0.5]
            if len(ult) > 20 and all(abs(h[1]) >= 90 and h[1] * ult[0][1] > 0 for h in ult) and (ult[-1][2] - ult[0][2]) * ult[0][1] < -3:
                raise RuntimeError(f'{ARTIC[k]["nombre"]}: se mueve AL REVÉS del PWM (prueba "inv {k}")')
            _dormir(0.02)
    finally:
        try: enlace.enviar(f'u {k} 0')
        except Exception: pass
        with cerrojo: datos, grabacion = list(grabacion), None
    time.sleep(0.3)
    enlace.enviar(f'{k} {centro:.2f}'); _esperar_quieto(k, round(recortar(k, centro), 2), 15)
    return datos


def pasos(k, etiqueta):
    """Pasos con el PID del ESP32: centro -> +salto -> -0,6 salto -> centro (lo mismo que usa el autotune)."""
    global grabacion
    centro, _, salto = _centro(k)
    enlace.enviar(f'pid {k} 1'); enlace.enviar(f'{k} {centro:.2f}'); _esperar_quieto(k, round(recortar(k, centro), 2), 20); _dormir(0.5)
    destinos = [centro + salto, centro - 0.6 * salto, centro]
    with cerrojo: grabacion = []
    marcas_t = []
    try:
        for i, d in enumerate(destinos):
            _fase(f'{ARTIC[k]["nombre"]}: pasos con el PID {etiqueta} ({i + 1}/3)')
            d = round(recortar(k, d), 2)
            marcas_t.append((time.time(), d))
            enlace.enviar(f'{k} {d:.2f}')
            _esperar_quieto(k, d, 8); _dormir(0.6)
    finally:
        with cerrojo: datos, grabacion = list(grabacion), None
    marcas_t.append((time.time(), None))
    col = 1 if k == 'b' else 4
    tramos = []
    for (t0, d), (t1, _) in zip(marcas_t[:-1], marcas_t[1:]):
        seg = [m for m in datos if t0 <= m[7] < t1]
        if len(seg) < 10: continue
        ms0 = seg[0][0]
        prev = [m for m in datos if m[7] < t0]
        ini = prev[-1][col] if prev else seg[0][col]
        tramos.append(dict(destino=d, inicio=round(ini, 3), t=[round((m[0] - ms0) / 1000, 3) for m in seg],
                           real=[round(m[col], 3) for m in seg], obj=[round(m[col + 1], 3) for m in seg],
                           pwm=[m[col + 2] for m in seg]))
    return tramos


def _metricas(G, tramos, clave='real'):
    out = []
    for tr in tramos:
        out.append(G.metricas_paso(tr['t'], tr[clave], tr['destino'], tr['inicio'], banda=1.0))
    return out


def _coste_real(tramos, zm):
    import numpy as np
    c = 0.0
    for tr in tramos:
        a, o, d = np.array(tr['real']), np.array(tr['obj']), tr['destino']
        s = 1 if d >= tr['inicio'] else -1
        c += np.mean(np.abs(o - a)) + 4 * abs(np.mean(a[-30:]) - d) + 2 * max(0.0, np.max((a - d) * s)) \
            + 3 * np.mean(np.abs(a[len(a) // 2:] - d) > max(zm, 1.0))
    return round(float(c), 3)


def correr_sincro(opc):
    try:
        import numpy as np
        import gemelo_brazo as G
    except ImportError as e:
        sincro.update(activo=False, fase=f'falta numpy: python -m pip install numpy ({e})'); anotar('! ' + sincro['fase']); return
    arts, auto, dur = opc['articulaciones'], opc['autotune'], opc['duracion']
    sincro.update(activo=True, parar=False, pct=0, fase='empezando')
    POLL['dt'] = 0.2                                    # menos "st" para dejar sitio a los datos a 100 Hz
    simulado = isinstance(enlace, (Simulador, Proceso))
    res = dict(fecha=time.strftime('%Y-%m-%d %H:%M:%S'), simulado=simulado, articulaciones=arts, autotune=auto, ejes={},
               interrumpido=False, error=None)
    n = len(arts); hecho = 0
    def pct(x): return int(100 * (hecho + x) / max(1, n * 4))
    try:
        if estado['par']['b'] is None: enlace.enviar('par'); time.sleep(0.5)
        if estado['par']['b'] is None: raise RuntimeError('el ESP32 no informa de sus parámetros: sube el mando_brazo.ino nuevo')
        enlace.enviar('log 2'); time.sleep(0.3)
        datos, antes = {}, {}
        for k in arts:                                   # 1 y 2: medir en el brazo
            _fase(f'{ARTIC[k]["nombre"]}: excitación en lazo abierto ({dur:.0f} s)', pct(0))
            datos[k] = excitar(k, dur); hecho += 1
            _fase(f'{ARTIC[k]["nombre"]}: pasos con el PID actual', pct(0))
            antes[k] = pasos(k, 'actual')
        for k in arts:                                   # 3: gemelo, red y autotune
            e = estado['par'][k]; g0 = {c: e[c] for c in GANANCIAS}
            series = G.a_series(datos[k], k)
            if not series: raise RuntimeError(f'{ARTIC[k]["nombre"]}: no hay datos de la excitación')
            ident = G.identificar(series, k, aviso=lambda t, k=k: _fase(f'{ARTIC[k]["nombre"]}: {t.split(": ", 1)[-1]}'))
            p = G.vec(ident['modelo']); red = G.MLP.de_json(ident['red'])
            lim = (ARTIC[k]['min'], ARTIC[k]['max'])
            r = dict(ident, g_antes=g0, cpr=e['cpr'], lim=list(lim))
            # validacion en lazo abierto (tramos de 1 s desde el estado medido), para la grafica
            _, val = G.partir(series)
            val = val or series
            u, th, w = val[0]
            L = min((len(u) - 1) // 100 * 100, 800)
            if L >= 100:
                tr = [(u[:L + 1], th[:L + 1], w[:L + 1])]                      # L + 1: ventanas() deja fuera el final
                _, (U, TH, A1) = G.error_tramos(p, tr, None, 100)
                _, (_, _, A2) = G.error_tramos(p, tr, red, 100) if red else (None, (None, None, A1))
                r['abierto'] = dict(t=[round(i * G.DT, 2) for i in range(TH.size)], real=[round(x, 3) for x in TH.ravel()],
                                    gemelo=[round(x, 3) for x in A1.ravel()], red=[round(x, 3) for x in A2.ravel()],
                                    u=[int(x) for x in U.ravel()])
            hecho += 1
            if auto:
                _fase(f'{ARTIC[k]["nombre"]}: autotune del PID en el gemelo', pct(0))
                g1, info = G.autotune(p, red, g0, lim, k, e['cpr'], aviso=lambda t: _fase(t.replace('b:', 'Base:').replace('h:', 'Hombro:')))
                r['g_despues'], r['autotune'] = g1, info
                r['sim_antes'] = G.respuesta(p, red, g0, lim, k, e['cpr'], info['centro'], info['salto'])
                r['sim_despues'] = G.respuesta(p, red, g1, lim, k, e['cpr'], info['centro'], info['salto'])
            else:
                r['g_despues'] = g0
            res['ejes'][k] = r
            with cerrojo_cfg:
                config.setdefault('gemelo', {})[k] = dict(fecha=res['fecha'], modelo=ident['modelo'], red=ident['red'],
                                                         err_gemelo=ident['err_gemelo'], err_red=ident['err_red'], simulado=simulado)
            guardar_cfg()
        for k in arts:                                   # 4: poner las ganancias y repetir los pasos
            r = res['ejes'][k]
            if auto and r['g_despues'] != r['g_antes']:
                d = dict(estado['par'][k]); d.update(r['g_despues'])
                enlace.enviar(cadena_par(k, d)); time.sleep(0.2); enlace.enviar('guardar'); time.sleep(0.4)
                _fase(f'{ARTIC[k]["nombre"]}: ganancias nuevas puestas y guardadas', pct(0))
            despues = pasos(k, 'nuevo' if auto else 'actual (repetición)')
            r['pasos_antes'], r['pasos_despues'] = antes[k], despues
            r['coste_real_antes'] = _coste_real(antes[k], r['g_antes']['zm'])
            r['coste_real_despues'] = _coste_real(despues, r['g_despues']['zm'])
            r['revertido'] = False
            if auto and r['g_despues'] != r['g_antes'] and r['coste_real_despues'] > 1.15 * r['coste_real_antes']:
                d = dict(estado['par'][k]); d.update(r['g_antes'])
                enlace.enviar(cadena_par(k, d)); time.sleep(0.2); enlace.enviar('guardar')
                r['revertido'] = True
                anotar(f'! {ARTIC[k]["nombre"]}: con las ganancias nuevas iba peor en el brazo real: vuelvo a las de antes')
            hecho += 1
            # 5: el gemelo repite los pasos reales con las ganancias de "despues"
            _fase(f'{ARTIC[k]["nombre"]}: el gemelo repite los pasos', pct(0))
            p = G.vec(r['modelo']); red = G.MLP.de_json(r['red'])
            for tr in despues:
                T = len(tr['t']) * G.DT
                for clave, rr in (('gemelo', None), ('red', red)):
                    if clave == 'red' and rr is None: tr['red'] = tr['gemelo']; continue
                    _, a, _, _ = G.lazo_cerrado(p, rr, r['g_despues'], r['lim'], k, r['cpr'], tr['real'][0], [(0.0, tr['destino'])], T)
                    tr[clave] = [round(float(x), 3) for x in a[:len(tr['t'])]]
            def rms(cl):
                e2 = [(x - y) ** 2 for tr in despues for x, y in zip(tr[cl], tr['real'])]
                return round(math.sqrt(sum(e2) / len(e2)), 3) if e2 else None
            r['rms_lazo_gemelo'], r['rms_lazo_red'] = rms('gemelo'), rms('red')
            r['met_antes'], r['met_despues'] = _metricas(G, antes[k]), _metricas(G, despues)
            r['met_gemelo'], r['met_red'] = _metricas(G, despues, 'gemelo'), _metricas(G, despues, 'red')
            r['datos'] = [list(m[:7]) for m in datos[k]]
            hecho += 1
            with cerrojo_cfg:
                config.setdefault('gemelo', {}).setdefault(k, {}).update(rms_lazo_gemelo=r['rms_lazo_gemelo'], rms_lazo_red=r['rms_lazo_red'])
                config.setdefault('autotune', {})[k] = dict(fecha=res['fecha'], antes=r['g_antes'],
                                                            despues=r['g_antes'] if r['revertido'] else r['g_despues'],
                                                            revertido=r['revertido'], coste_real_antes=r['coste_real_antes'],
                                                            coste_real_despues=r['coste_real_despues'])
            guardar_cfg()
        _fase('terminado', 100)
    except Parado:
        res['interrumpido'] = True; _fase('parado')
    except Exception as e:
        res['error'] = str(e); _fase(f'error: {e}')
        import traceback; traceback.print_exc()
    finally:
        global grabacion
        with cerrojo: grabacion = None
        POLL['dt'] = 0.05
        try:
            enlace.enviar('log 0')
            for k in arts: enlace.enviar(f'u {k} 0')
            enlace.enviar('par')
        except Exception: pass
    if res['ejes']:
        os.makedirs(CARPETA_SIN, exist_ok=True)
        nombre = time.strftime('%Y%m%d_%H%M%S') + ('_SIMULADO' if simulado else '')
        res['nombre'] = nombre
        json.dump(res, open(os.path.join(CARPETA_SIN, nombre + '.json'), 'w'))
        with open(os.path.join(CARPETA_SIN, nombre + '_excitacion.csv'), 'w') as f:
            f.write('eje,ms,angB,objB,pwmB,angH,objH,pwmH\n')
            for k, r in res['ejes'].items():
                for m in r.get('datos', []): f.write(k + ',' + ','.join(map(str, m)) + '\n')
        sincro['ultimo'] = nombre
        anotar(f'SINCRO guardada en sincronizaciones/{nombre}.json (+ CSV); gemelo y ganancias en config_brazo.json')
    sincro['activo'] = False


# ---------------- trayectorias (lista de posiciones que se mandan una tras otra)
tray = dict(id=0)


def reproducir(puntos, dt, ident):
    with cerrojo: estado['trayectoria'] = len(puntos)
    ultimo = {}
    for i, q in enumerate(puntos):
        if tray['id'] != ident: break
        for k in ORDEN:
            if k in q:
                v = round(recortar(k, float(q[k])), 2)
                if ultimo.get(k) != v: enlace.enviar(f'{k} {v:.2f}'); ultimo[k] = v
        with cerrojo: estado['trayectoria'] = len(puntos) - i - 1
        time.sleep(dt)
    with cerrojo: estado['trayectoria'] = 0


class Serie:
    def __init__(self, puerto):
        import serial  # pyserial
        s = serial.Serial()
        s.port, s.baudrate, s.timeout = puerto, 115200, 0.05
        s.dtr = False; s.rts = False      # intenta no reiniciar el ESP32 al abrir (asi no pierde el cero)
        s.open()
        self.s = s
        self.lw = threading.Lock()
        estado['conectado'] = True
        estado['modo'] = f'ESP32 en {puerto}'
        threading.Thread(target=self.leer, daemon=True).start()
        threading.Thread(target=self.sondear, daemon=True).start()
        threading.Thread(target=pedir_rangos, args=(self,), daemon=True).start()

    def enviar(self, linea):
        with self.lw:
            self.s.write((linea.strip() + '\n').encode())

    def sondear(self):          # pide el estado 20 veces por segundo
        while True:
            try: self.enviar('st')
            except Exception as e: anotar(f'error escribiendo: {e}'); estado['conectado'] = False; return
            time.sleep(POLL['dt'])

    def leer(self):
        buf = b''
        while True:
            try: buf += self.s.read(256)
            except Exception as e: anotar(f'error leyendo: {e}'); estado['conectado'] = False; return
            while b'\n' in buf:
                linea, buf = buf.split(b'\n', 1)
                procesar_linea(linea.decode(errors='replace').strip())


class Proceso:
    """Firmware real compilado para PC (mando_brazo/sim): habla por stdin/stdout. Solo para pruebas en Linux."""
    def __init__(self, ruta):
        import subprocess
        self.p = subprocess.Popen([ruta], stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        self.lw = threading.Lock()
        estado['conectado'] = True; estado['modo'] = 'firmware simulado en el PC'
        threading.Thread(target=self.leer, daemon=True).start()
        threading.Thread(target=self.sondear, daemon=True).start()
        threading.Thread(target=pedir_rangos, args=(self,), daemon=True).start()

    def enviar(self, linea):
        with self.lw:
            self.p.stdin.write((linea.strip() + '\n').encode())

    def sondear(self):
        while True:
            self.enviar('st'); time.sleep(POLL['dt'])

    def leer(self):
        for linea in self.p.stdout:
            procesar_linea(linea.decode(errors='replace').strip())


class Simulador:
    """Sin hardware. Imita a mando_brazo por encima: con PID el objetivo va con rampa y llega con poco error;
    sin PID ("contando") va rapido y luego lento y se para con mas error, distinto cada vez.
    Los numeros de un ensayo en simulacion son INVENTADOS: solo sirven para ver como queda."""
    LIM0 = {'b': [-178.5, 135.7], 'h': [-85, 86.9], 'c': [-90, 65], 'm': [-90, 90], 'pz': [0, 30]}

    def __init__(self):
        import random
        self.rnd = random.Random(7)
        self.q = {k: 0.0 for k in ORDEN}; self.obj = dict(self.q); self.fin = dict(self.q); self.parada = dict(self.q)
        self.lim = {k: list(v) for k, v in self.LIM0.items()}
        self.activo = {'b': False, 'h': False}; self.pid = {'b': True, 'h': True}; self.log = False
        self.pwm = {'b': 0, 'h': 0}
        self.u = {'b': [0, 0.0], 'h': [0, 0.0]}; self.w = {'b': 0.0, 'h': 0.0}
        par0 = dict(cpr=11880, inv=0, encinv=0, kp=13.31, ki=0.53, kd=0.341, f=24, zm=1.0, vel=40, v=90, vl=45, zf=15, tol=1.5)
        self.par = {'b': dict(par0), 'h': dict(par0, cpr=22000, zm=2.0, v=70, vl=35, tol=2.0)}
        estado['conectado'] = True; estado['modo'] = 'simulación (sin brazo)'
        threading.Thread(target=self.bucle, daemon=True).start()
        threading.Thread(target=pedir_rangos, args=(self,), daemon=True).start()

    def ir(self, k, v):
        self.fin[k] = v
        if k in self.activo:
            self.activo[k] = True
            # donde se va a parar de verdad: con PID cerca (zona muerta), sin PID mas lejos y con sesgo
            if self.pid[k]: err = self.rnd.gauss(0, 0.35 if k == 'b' else 0.6)
            else: err = self.rnd.gauss(-0.8 if v > self.q[k] else 0.8, 1.3 if k == 'b' else 1.8)
            self.parada[k] = v + err
            if not self.pid[k]: self.obj[k] = v

    def enviar(self, linea):
        p = linea.split(); c = p[0]
        if c == 'st': return
        with cerrojo:
            if c in ORDEN and len(p) > 1:
                self.ir(c, max(self.lim[c][0], min(self.lim[c][1], float(p[1]))))
            elif c == 'casa':
                for k in ('b', 'h', 'c', 'm'): self.ir(k, 0.0)
            elif c == 'p':
                self.activo = {'b': False, 'h': False}
                for k in ('b', 'h'): self.fin[k] = self.obj[k] = self.parada[k] = self.q[k]
            elif c == 'z':
                for k in ('b', 'h'):
                    if len(p) == 1 or p[1] == k: self.q[k] = self.obj[k] = self.fin[k] = self.parada[k] = 0.0
            elif c == 'pid' and len(p) > 1:
                ks = [p[1]] if p[1] in ('b', 'h') else ['b', 'h']
                for k in ks:
                    self.pid[k] = p[-1] != '0'; self.fin[k] = self.obj[k] = self.parada[k] = self.q[k]
            elif c == 'log' and len(p) > 1:
                self.log = 0 if p[1] == '0' else (2 if p[1] == '2' else 1)
            elif c == 'u' and len(p) == 3 and p[1] in self.u:
                self.activo[p[1]] = False; self.u[p[1]] = [int(float(p[2])), time.time()]
            elif c == 'par' and len(p) == 12 and p[1] in self.par:
                self.par[p[1]].update({g: float(x) for g, x in zip(GANANCIAS, p[2:])})
            if c in ('par', 'guardar'):
                for k in (['b', 'h'] if len(p) < 2 else [p[1]]):
                    d = self.par[k]
                    threading.Timer(0.05, procesar_linea, args=('PAR,' + k + ',' + ','.join(f'{d[x]:g}' for x in CAMPOS_PAR),)).start()
            elif c == 'lim' and len(p) == 4 and p[1] in self.lim:
                lo, hi = min(float(p[2]), float(p[3])), max(float(p[2]), float(p[3]))
                if hi - lo >= 1: self.lim[p[1]] = [lo, hi]; self.recortar()
            elif c == 'limaqui' and len(p) == 3 and p[1] in self.lim and p[2] in ('min', 'max'):
                a, L = self.q[p[1]], self.lim[p[1]]
                if (p[2] == 'min' and a < L[1]) or (p[2] == 'max' and a > L[0]):
                    L[0 if p[2] == 'min' else 1] = round(a, 1); self.recortar()
            elif c == 'limreset':
                self.lim = {k: list(v) for k, v in self.LIM0.items()}
            if c in ('lim', 'limaqui', 'limreset'):
                L = self.lim; fila = [L[k][i] for k in ORDEN for i in (0, 1)]
                threading.Timer(0.05, procesar_linea, args=('LIM,' + ','.join(f'{x:.1f}' for x in fila),)).start()
        if c not in ORDEN and c != 'log' and not (c == 'lim' and len(p) == 1): anotar(f'(sim) {linea}')

    def recortar(self):
        for k in ORDEN:
            self.fin[k] = max(self.lim[k][0], min(self.lim[k][1], self.fin[k]))

    def bucle(self):
        dt = 0.01; n = 0
        vel = {'b': 40, 'h': 40, 'c': 120, 'm': 120, 'pz': 60}
        while True:
            with cerrojo:
                for k in ORDEN:
                    if k in self.activo:
                        u, tu = self.u[k]
                        if tu and time.time() - tu < 0.25:      # lazo abierto ("u"): motor de primer orden con zona muerta
                            ve = math.copysign(max(abs(u) - 18, 0) * (0.9 if k == 'b' else 0.7), u)
                            if k == 'h': ve -= 12 * math.sin(math.radians(self.q[k])) if u else 0
                            self.w[k] += (ve - self.w[k]) * dt / 0.07
                            if u == 0 and abs(self.w[k]) < 8: self.w[k] = 0
                            nq = self.q[k] + self.w[k] * dt
                            if not self.lim[k][0] <= nq <= self.lim[k][1]: self.w[k] = 0; nq = self.q[k]
                            self.q[k] = nq; self.pwm[k] = u; self.fin[k] = self.obj[k] = self.parada[k] = self.q[k]; continue
                        self.w[k] = 0
                        if not self.activo[k]: self.pwm[k] = 0; continue
                        if self.pid[k]:      # objetivo con rampa; el motor lo sigue con algo de retraso
                            d = self.fin[k] - self.obj[k]; self.obj[k] += max(-vel[k] * dt, min(vel[k] * dt, d))
                            meta = self.parada[k] if self.obj[k] == self.fin[k] else self.obj[k]
                            d = meta - self.q[k]; v = max(-55 * dt, min(55 * dt, d * 6 * dt))
                        else:                # contando: rapido lejos, lento cerca
                            d = self.parada[k] - self.q[k]
                            vmax = (70 if abs(d) > 15 else 22) * dt
                            v = max(-vmax, min(vmax, d))
                        self.q[k] += v; self.pwm[k] = int(max(-160, min(160, v / dt * 2.5)))
                    else:
                        d = self.fin[k] - self.q[k]; self.q[k] += max(-vel[k] * dt, min(vel[k] * dt, d))
                v = [self.q[k] for k in ORDEN] + [self.fin[k] for k in ORDEN]
                linea = [f'{x:.2f}' for x in v] + [str(int(self.activo['b'])), str(int(self.activo['h'])),
                                                   str(int(self.pid['h'])), '0', '0', '0',
                                                   str(self.pwm['b']), str(self.pwm['h']), str(int(self.pid['b']))]
                lineaL = None
                n += 1
                if self.log == 2 or (self.log and n % 2 == 0):
                    lineaL = (f"L,{int(time.time() * 1000) % 1000000000},{self.q['b']:.2f},{self.obj['b']:.2f},{self.pwm['b']},"
                              f"{self.q['h']:.2f},{self.obj['h']:.2f},{self.pwm['h']}")
            procesar_estado(linea)
            if lineaL: procesar_linea(lineaL)
            time.sleep(dt)


enlace = None


class Manejador(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

    def _cuerpo(self):
        n = int(self.headers.get('Content-Length', 0))
        return json.loads(self.rfile.read(n) or b'{}')

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            return self._fichero(os.path.join(AQUI, 'dashboard.html'), 'text/html; charset=utf-8')
        if self.path == '/config':
            try: puntos = json.load(open(FICH_PUNTOS))
            except (OSError, ValueError): puntos = []
            return self._json(dict(artic=ARTIC, orden=ORDEN, signo=SIGNO_MODELO, cero=CERO_MODELO, abs=ABS,
                                   geom=GEOM, puntos=puntos))
        if self.path == '/estado':
            with cerrojo:
                e = json.loads(json.dumps(estado)); estado['log'] = []
            e['edad'] = time.time() - e['t'] if e['t'] else None
            return self._json(e)
        if self.path == '/ensayo':
            r = {k: ens[k] for k in ('activo', 'fase', 'hecho', 'total')}
            r['ultimo'] = ens['resultado']['nombre'] if ens['resultado'] else None
            return self._json(r)
        if self.path == '/ensayos':
            try: l = sorted((f[:-5] for f in os.listdir(CARPETA_ENS) if f.endswith('.json')), reverse=True)
            except OSError: l = []
            return self._json(l)
        if self.path.startswith('/ensayos/'):
            n = os.path.basename(self.path)
            try: return self._json(json.load(open(os.path.join(CARPETA_ENS, n + '.json'))))
            except (OSError, ValueError): return self.send_error(404)
        if self.path == '/sincro':
            return self._json({k: sincro[k] for k in ('activo', 'fase', 'pct', 'ultimo')})
        if self.path == '/sincros':
            try: l = sorted((f[:-5] for f in os.listdir(CARPETA_SIN) if f.endswith('.json')), reverse=True)
            except OSError: l = []
            return self._json(l)
        if self.path.startswith('/sincros/'):
            n = os.path.basename(self.path)
            try: d = json.load(open(os.path.join(CARPETA_SIN, n + '.json')))
            except (OSError, ValueError): return self.send_error(404)
            for r in d.get('ejes', {}).values(): r.pop('datos', None); r.pop('red', None)
            return self._json(d)
        if self.path == '/cfg':
            with cerrojo_cfg: c = json.loads(json.dumps(config))
            for g in c.get('gemelo', {}).values(): g['red'] = bool(g.get('red'))
            c['archivo'] = FICH_CFG
            return self._json(c)
        if self.path.startswith('/lib/'):
            n = os.path.basename(self.path)
            if n.endswith('.js'): return self._fichero(os.path.join(AQUI, 'lib', n), 'text/javascript')
        if self.path.startswith('/mallas/'):
            n = os.path.basename(self.path)
            if n.endswith('.stl') and MALLAS: return self._fichero(os.path.join(MALLAS, n), 'model/stl')
        self.send_error(404)

    def do_POST(self):
        if self.path == '/orden':
            d = self._cuerpo(); linea = str(d.get('linea', '')).strip()
            if not linea: return self._json({'ok': False}, 400)
            p = linea.split()
            if p[0] in ('p', 'casa', 'z'):                     # corta trayectoria, ensayo y sincronizacion
                tray['id'] += 1; ens['parar'] = ens['activo']; sincro['parar'] = sincro['activo']
            if p[0] in ARTIC and len(p) == 2:
                try: linea = f'{p[0]} {recortar(p[0], float(p[1])):g}'
                except ValueError: return self._json({'ok': False, 'error': 'número no válido'}, 400)
            try: enlace.enviar(linea)
            except Exception as e: return self._json({'ok': False, 'error': str(e)}, 500)
            if not d.get('silencio'): anotar(f'> {linea}')
            return self._json({'ok': True})
        if self.path == '/trayectoria':
            d = self._cuerpo()
            try:
                puntos = [{k: float(v) for k, v in q.items() if k in ARTIC} for q in d['puntos']][:5000]
                dt = max(0.02, min(1.0, float(d.get('dt', 0.05))))
            except (KeyError, TypeError, ValueError, AttributeError):
                return self._json({'ok': False, 'error': 'trayectoria no válida'}, 400)
            tray['id'] += 1
            threading.Thread(target=reproducir, args=(puntos, dt, tray['id']), daemon=True).start()
            anotar(f'> trayectoria de {len(puntos)} pasos ({len(puntos) * dt:.1f} s)')
            return self._json({'ok': True})
        if self.path == '/limites':
            d = self._cuerpo(); k = d.get('k')
            try: lo, hi = float(d.get('min')), float(d.get('max'))
            except (TypeError, ValueError): return self._json({'ok': False, 'error': 'números no válidos'}, 400)
            if k not in ARTIC: return self._json({'ok': False, 'error': 'articulación desconocida'}, 400)
            lo, hi = max(lo, ABS[k][0]), min(hi, ABS[k][1])
            if hi - lo < 1: return self._json({'ok': False, 'error': 'el mínimo tiene que ser menor que el máximo'}, 400)
            try: enlace.enviar(f'lim {k} {lo:g} {hi:g}')
            except Exception as e: return self._json({'ok': False, 'error': str(e)}, 500)
            anotar(f'> rango {ARTIC[k]["nombre"]}: {lo:g} a {hi:g}')
            return self._json({'ok': True})
        if self.path == '/ensayo':
            d = self._cuerpo()
            if d.get('parar'):
                ens['parar'] = True; tray['id'] += 1; return self._json({'ok': True})
            if ens['activo']: return self._json({'ok': False, 'error': 'ya hay un ensayo en marcha'}, 400)
            try:
                puntos = [{k: float(q[k]) for k in ORDEN} for q in d['puntos']]
                cfg = dict(puntos=puntos, reps=max(1, min(50, int(d.get('reps', 5)))),
                           modos=[m for m in d.get('modos', ['pid', 'cnt']) if m in ('pid', 'cnt')],
                           tol_mm=float(d.get('tol_mm', 5)), tol_deg=float(d.get('tol_deg', 1)),
                           pausa=float(d.get('pausa', 0.5)), limite=float(d.get('limite', 10)),
                           nombre_mov=str(d.get('nombre_mov', ''))[:60], xyz=d.get('xyz'),
                           nombres=[str(x)[:40] for x in d.get('nombres', [])])
            except (KeyError, TypeError, ValueError): return self._json({'ok': False, 'error': 'ensayo no válido'}, 400)
            if len(puntos) < 2 or not cfg['modos']: return self._json({'ok': False, 'error': 'hacen falta 2 puntos y un modo'}, 400)
            for p in puntos:
                for k in ORDEN:
                    if not ARTIC[k]['min'] - 0.01 <= p[k] <= ARTIC[k]['max'] + 0.01:
                        return self._json({'ok': False, 'error': f'un punto se sale del rango de {ARTIC[k]["nombre"]}'}, 400)
            tray['id'] += 1
            threading.Thread(target=correr_ensayo, args=(cfg,), daemon=True).start()
            return self._json({'ok': True})
        if self.path == '/sincro':
            d = self._cuerpo()
            if d.get('parar'):
                sincro['parar'] = True; return self._json({'ok': True})
            if sincro['activo'] or ens['activo']: return self._json({'ok': False, 'error': 'ya hay una prueba en marcha'}, 400)
            arts = [k for k in d.get('articulaciones', ['b', 'h']) if k in ('b', 'h')]
            if not arts: return self._json({'ok': False, 'error': 'elige base, hombro o las dos'}, 400)
            try: dur = max(9.0, min(90.0, float(d.get('duracion', 30))))
            except (TypeError, ValueError): dur = 30.0
            tray['id'] += 1
            sincro.update(activo=True, parar=False, fase='empezando', pct=0)
            threading.Thread(target=correr_sincro, args=(dict(articulaciones=arts, autotune=bool(d.get('autotune', True)), duracion=dur),),
                             daemon=True).start()
            return self._json({'ok': True})
        if self.path == '/par':
            d = self._cuerpo(); k = d.get('k')
            if k not in ('b', 'h') or estado['par'][k] is None: return self._json({'ok': False, 'error': 'sin parámetros del ESP32'}, 400)
            nuevo = dict(estado['par'][k])
            try:
                for c in GANANCIAS:
                    if c in d: nuevo[c] = float(d[c])
            except (TypeError, ValueError): return self._json({'ok': False, 'error': 'número no válido'}, 400)
            if nuevo['kp'] < 0 or nuevo['ki'] < 0 or nuevo['kd'] < 0: return self._json({'ok': False, 'error': 'las ganancias no pueden ser negativas'}, 400)
            enlace.enviar(cadena_par(k, nuevo)); enlace.enviar('guardar')
            anotar(f'> {cadena_par(k, nuevo)} + guardar')
            return self._json({'ok': True})
        if self.path == '/puntos':
            d = self._cuerpo()
            if not isinstance(d.get('puntos'), list): return self._json({'ok': False}, 400)
            json.dump(d['puntos'], open(FICH_PUNTOS, 'w'), indent=1)
            return self._json({'ok': True})
        self.send_error(404)

    def _fichero(self, ruta, tipo):
        try: data = open(ruta, 'rb').read()
        except OSError: return self.send_error(404)
        self.send_response(200); self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(data))); self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError): pass


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--puerto', default='COM5')
    ap.add_argument('--sim', action='store_true', help='sin brazo conectado')
    ap.add_argument('--http', type=int, default=8000)
    ap.add_argument('--no-navegador', action='store_true')
    ap.add_argument('--sim-firmware', help='(pruebas en Linux) programa del firmware compilado con mando_brazo/sim')
    a = ap.parse_args()
    if a.sim_firmware:
        enlace = Proceso(a.sim_firmware)
    elif a.sim:
        enlace = Simulador()
    else:
        try:
            enlace = Serie(a.puerto)
        except Exception as e:
            print(f'No puedo abrir {a.puerto}: {e}\n¿Está el monitor serie del Arduino IDE abierto? Arrancando en simulación.')
            enlace = Simulador()
    print(f'Piezas 3D: {MALLAS}' if MALLAS else 'AVISO: no encuentro las piezas 3D. Pon la carpeta "mallas" junto a dashboard.py.')
    url = f'http://localhost:{a.http}'
    print(f'Dashboard en {url}  ({estado["modo"]}). Ctrl+C para salir.')
    if not a.no_navegador: threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    ThreadingHTTPServer(('127.0.0.1', a.http), Manejador).serve_forever()
