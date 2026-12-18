# Genera visualizacion/modelo.js: separa las mallas de cada eslabón (dashboard/mallas/) en piezas
# (componentes conexas, identificadas por su volumen con las piezas de cad/onshape_stl/), las simplifica
# y añade los datos del ensayo real de repetibilidad.
#   pip install trimesh numpy scipy
#   python build_modelo.py ../modelo.js
import trimesh, numpy as np, json, base64, sys, os
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..')+'/'
OUT=sys.argv[1]
# (eslabon, volumen cm3 aprox) -> clave de pieza
def clave(link, v, c):
    ctr=c.bounds.mean(0)
    T={
     'base':[(206.4,'base_carcasa'),(167.5,'base_placa'),(9.0,'base_corona')],
     'torreta':[(50.0,'hom_carcasa_a'),(36.8,'hom_carcasa_b'),(33.3,'tor_cuerpo'),(31.4,'hom_soporte_motor'),(31.0,'hom_tapa'),
                (28.5,'hom_motor'),(18.2,'hom_motor'),(12.4,'hom_motor'),(14.8,'tor_plato'),
                (1.6,'hom_acople'),(0.8,'hom_acople'),(0.7,'hom_acople')],
     'brazo':[(258.7,'brazo'),(50.0,'codo_carcasa_a'),(36.8,'codo_carcasa_b'),(31.4,'codo_soporte'),(31.0,'codo_tapa'),
              (28.5,'codo_motor'),(18.2,'codo_motor'),(12.4,'codo_motor'),(1.6,'codo_acople'),(0.8,'codo_acople'),(0.7,'codo_acople')],
     'antebrazo':[(101.3,'antebrazo'),(7.3,'servo_muneca')],
     'pinza':[(14.9,'pinza_base'),(12.5,'pinza_adaptador'),(7.1,'servo_pinza'),(6.1,'dedo_b'),(5.6,'dedo_a')],
    }[link]
    for vv,k in T:
        if abs(v-vv)<0.06: return k
    if len(c.faces)>=1000 or (len(c.faces)>=40 and max(c.extents)>20):  # tornillos y varillas
        return {'torreta':'hom_tornillos','brazo':'codo_tornillos'}.get(link)
    return None
def cluster(m,g):
    q=np.round(m.vertices/g).astype(np.int64)
    u,inv=np.unique(q,axis=0,return_inverse=True); inv=inv.ravel()
    V=np.zeros((len(u),3)); np.add.at(V,inv,m.vertices); V/=np.bincount(inv)[:,None]
    F=inv[m.faces]; ok=(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2]); F=F[ok]
    _,idx=np.unique(np.sort(F,1),axis=0,return_index=True)
    return trimesh.Trimesh(V,F[np.sort(idx)],process=True)
piezas={}
for link in ['base','torreta','brazo','antebrazo','pinza']:
    m=trimesh.load(R+'dashboard/mallas/'+link+'.stl'); m.merge_vertices()
    for c in m.split(only_watertight=False):
        v=abs(c.volume)/1000 if c.is_volume or True else 0
        if not np.isfinite(v): v=0
        k=clave(link,v,c)
        if k is None: continue
        piezas.setdefault(k,{'link':link,'mallas':[]})['mallas'].append(c)
tot=0; res={}
for k,p in piezas.items():
    partes=[]
    ratio=0.12 if 'tornillos' in k else 0.3
    for c in p['mallas']:
        g=0.3 if max(c.extents)<16 else 0.6
        c2=cluster(c,g)
        if len(c2.faces)>8: c=c2
        partes.append(c)
    mm=trimesh.util.concatenate(partes); nf=sum(len(c.faces) for c in p['mallas'])
    V=np.round(mm.vertices*50).astype(np.int16)   # 0,02 mm
    F=mm.faces.astype(np.uint16 if len(V)<65536 else np.uint32)
    tot+=len(F)
    res[k]={'link':p['link'],'v':base64.b64encode(V.tobytes()).decode(),'f':base64.b64encode(F.tobytes()).decode(),
            'i32':F.dtype==np.uint32,'centro':[round(x,1) for x in mm.bounds.mean(0)],'ext':[round(x,1) for x in mm.extents],
            'vol_cm3':round(sum(abs(c.volume) for c in p['mallas'] if np.isfinite(c.volume))/1000,1)}
    print(k,p['link'],nf,'->',len(F))
print('caras',tot)
E=json.load(open(R+'ensayos/datos_reales/20261214_145200_geometria_final.json'))
cf=E['config']
ens={'puntos':[{'nombre':cf['nombres'][i],'xyz':cf['xyz'][i],'q':{k:round(v,2) for k,v in cf['puntos'][i].items()}} for i in range(len(cf['xyz']))],
     'llegadas':[{'modo':l['modo'],'rep':l['rep'],'punto':l['punto'],'t':l['t'],'err':round(float(np.linalg.norm(np.subtract(l['xyz'],l['xyz_obj']))),3)} for l in E['llegadas']]}
for md in ['pid','cnt']:
    e=[l['err'] for l in ens['llegadas'] if l['modo']==md]; print(md,len(e),np.mean(e))
s='// Generado por fuente/build_modelo.py desde dashboard/mallas/ y ensayos/datos_reales/. No editar a mano.\nwindow.MODELO='+json.dumps({'piezas':res},separators=(',',':'))+';\nwindow.ENSAYO='+json.dumps(ens,separators=(',',':'),ensure_ascii=False)+';\n'

open(OUT,'w').write(s); print('bytes',len(s))
