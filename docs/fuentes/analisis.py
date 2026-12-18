import json, sys, math, collections
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
OUT='../figuras/'
d=json.load(open('../../ensayos/datos_reales/20261214_145200_geometria_final.json'))
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.color':'#e5e5e5'})
CP='#0F766E'; CC='#C2410C'; GR='#6b7280'
L=d['llegadas']
nombres=['P1 arriba centro','P2 coger (der., abajo)','P3 arriba centro','P4 dejar (izq., abajo)']
# --- 1 dispersión por punto (vista XY+Z: desviación respecto al objetivo, mm)
fig,ax=plt.subplots(1,4,figsize=(12,3.9))
for i in range(4):
    a=ax[i]
    for modo,col,lab in [('pid',CP,'con PID'),('cnt',CC,'sin PID')]:
        g=[l for l in L if l['modo']==modo and l['punto']==i]
        dx=[math.hypot(*l['xyz'][:2])-math.hypot(*l['xyz_obj'][:2]) for l in g]; dz=[l['xyz'][2]-l['xyz_obj'][2] for l in g]
        a.scatter(dx,dz,s=28,color=col,alpha=.75,label=lab,edgecolor='white',lw=.5)
    a.add_patch(plt.Circle((0,0),5,fill=False,ls='--',color=GR,lw=1))
    a.plot(0,0,'k+',ms=12,mew=1.5)
    a.set_title(nombres[i],fontsize=9.5); a.set_aspect('equal'); a.set_xlim(-11,11); a.set_ylim(-12,10)
    a.set_xlabel('Δ alcance horizontal (mm)')
    if i==0: a.set_ylabel('Δz (mm)')
ax[0].legend(loc='lower left',fontsize=8,frameon=False)
fig.suptitle('Dónde se para la punta en cada llegada (10 por punto y modo). + = punto mandado, círculo = tolerancia 5 mm',fontsize=10.5)
fig.tight_layout(); fig.savefig(OUT+'dispersion_llegadas.png',dpi=200); plt.close()

# --- 2 errores articulares por repetición
fig,ax=plt.subplots(1,2,figsize=(11,3.4))
for j,(k,ko,tit) in enumerate([('b','ob','Base'),('h','oh','Hombro')]):
    for modo,col,lab in [('pid',CP,'con PID'),('cnt',CC,'sin PID')]:
        g=[l for l in L if l['modo']==modo]
        x=[l['rep']*4+l['punto']+1 for l in g]
        pts=d['config']['puntos']; kk={'b':'b','h':'h'}[k]
        e=[]
        for l in g:
            prev=pts[(l['punto']-1)%4][kk]; dirn=np.sign(l[ko]-prev) or 1
            e.append(-(l[k]-l[ko])*dirn)
        ax[j].plot(x,e,'o-',color=col,ms=4,lw=1,label=lab)
    ax[j].axhline(0,color='k',lw=.8)
    ax[j].set_title(f'{tit}: cuánto le falta al llegar (encoder)'); ax[j].set_xlabel('número de llegada (10 repeticiones × 4 puntos)'); ax[j].set_ylabel('+ se queda corto / − se pasa (°)')
ax[0].legend(frameon=False)
fig.tight_layout(); fig.savefig(OUT+'error_por_llegada.png',dpi=200); plt.close()

# --- 3 curvas de un movimiento (rep 3, P1->P2) en ambos modos
S=d['serie']
seg=collections.defaultdict(list)
for r in S:
    if r[1] in ('pid','cnt'): seg[(r[1],r[2],r[3])].append(r)
fig,ax=plt.subplots(2,2,figsize=(11,5.6),sharex='col')
for c,(modo,col,tit) in enumerate([('pid',CP,'Con PID (rampa 40 °/s)'),('cnt',CC,'Sin PID ("contando")')]):
    rows=seg[(modo,3,1)]
    t=np.arange(len(rows))*0.02
    for rr,(ia,io,ip,nom) in enumerate([(4,5,6,'Base'),(7,8,9,'Hombro')]):
        a=ax[rr][c]
        a.plot(t,[r[io] for r in rows],'--',color=GR,lw=1.3,label='objetivo que sigue el control')
        a.axhline(rows[-1][io] if modo=='cnt' else rows[-1][io],color='k',lw=.6,ls=':')
        a.plot(t,[r[ia] for r in rows],color=col,lw=2,label='ángulo real (encoder)')
        a2=a.twinx(); a2.plot(t,[r[ip] for r in rows],color=col,alpha=.25,lw=1); a2.set_ylabel('PWM',color=GR,fontsize=8); a2.tick_params(labelsize=7,colors=GR); a2.set_ylim(-260,260); a2.grid(False)
        a.set_title(f'{tit} · {nom}',fontsize=10); a.set_ylabel('grados')
        if rr==1: a.set_xlabel('tiempo (s)')
        if rr==0 and c==0: a.legend(fontsize=8,frameon=False,loc='center right')
fig.suptitle('Movimiento P1 → P2 (repetición 4), datos reales a 50 Hz. Sombra = PWM aplicado',fontsize=10.5)
fig.tight_layout(); fig.savefig(OUT+'curvas_movimiento.png',dpi=200); plt.close()

# --- 4 resumen barras
st=d['stats']
met=[('error_mm','Error medio de la punta\nal punto mandado (mm)'),('rp_mm','Repetibilidad RP\nISO 9283 (mm)'),('tiempo','Tiempo medio\nde llegada (s)')]
fig,ax=plt.subplots(1,3,figsize=(10,3.2))
for i,(k,t) in enumerate(met):
    v=[st['pid']['total'][k],st['cnt']['total'][k]]
    b=ax[i].bar(['con PID','sin PID'],v,color=[CP,CC],width=.55)
    for bb,vv in zip(b,v): ax[i].text(bb.get_x()+bb.get_width()/2,vv,f'{vv:.2f}',ha='center',va='bottom',fontsize=10,fontweight='bold')
    ax[i].set_title(t,fontsize=10); ax[i].set_ylim(0,max(v)*1.25); ax[i].grid(axis='x')
fig.tight_layout(); fig.savefig(OUT+'resumen_barras.png',dpi=200); plt.close()

# tabla por punto
for m in ('pid','cnt'):
    for i,p in enumerate(st[m]['puntos']):
        print(m,i,{k:round(v,2) for k,v in p.items() if isinstance(v,float)})
# trayectoria total: tiempos
print('t por modo',{m:np.mean([l['t'] for l in L if l['modo']==m]) for m in ('pid','cnt')})
# max pwm
for m in ('pid','cnt'):
    rr=[r for r in S if r[1]==m]; print(m,'pwm max B',max(abs(r[6]) for r in rr),'H',max(abs(r[9]) for r in rr))
# xyz error components
for m in ('pid','cnt'):
    g=[l for l in L if l['modo']==m]; e=np.array([np.subtract(l['xyz'],l['xyz_obj']) for l in g]); print(m,'mean dxyz',e.mean(0).round(2),'abs',np.abs(e).mean(0).round(2))
