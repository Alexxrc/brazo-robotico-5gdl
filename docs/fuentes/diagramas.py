import math, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Arc
OUT='../figuras/'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
CP='#0F766E'; CC='#C2410C'; INK='#1f2937'; GR='#6b7280'; LT='#E6F2F1'
def caja(ax,x,y,w,h,txt,fc=LT,ec=CP,fs=9.5,bold=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.02,rounding_size=0.08',fc=fc,ec=ec,lw=1.4))
    ax.text(x+w/2,y+h/2,txt,ha='center',va='center',fontsize=fs,color=INK,fontweight='bold' if bold else 'normal',wrap=True)
def flecha(ax,p,q,txt='',col=INK,off=(0,0.12),fs=8.5,rad=0):
    ax.add_patch(FancyArrowPatch(p,q,arrowstyle='-|>',mutation_scale=13,color=col,lw=1.3,connectionstyle=f'arc3,rad={rad}'))
    if txt: ax.text((p[0]+q[0])/2+off[0],(p[1]+q[1])/2+off[1],txt,ha='center',va='bottom',fontsize=fs,color=GR)

# ---- arquitectura
fig,ax=plt.subplots(figsize=(11.5,5.4)); ax.set_xlim(0,11.8); ax.set_ylim(0,5.4); ax.axis('off')
caja(ax,0.1,3.4,2.9,1.6,'PC · dashboard.py + navegador\nIK, línea recta, rangos,\nensayo de repetibilidad,\ngráficas e informes')
caja(ax,0.1,0.9,2.9,1.2,'Mando PS4\n(Bluetooth, Bluepad32)')
caja(ax,4.6,1.7,2.7,2.4,'ESP32 DevKit\nmando_brazo.ino\n\nPID base y hombro a 200 Hz\nencoders x4 por interrupción\nrangos en NVS · protecciones',fc='#FFF4EC',ec=CC)
caja(ax,8.7,3.9,3.0,1.1,'TB6612FNG (puente H doble)\nPWM a 20 kHz')
caja(ax,8.7,2.1,3.0,1.2,'2 × JGB37-520 12 V\nbase 37 rpm · hombro 20 rpm\nencoder Hall A/B')
caja(ax,8.7,0.4,3.0,1.1,'3 servos (50 Hz)\ncodo · muñeca · pinza (MG90S)')
flecha(ax,(3.0,4.45),(4.6,3.85)); ax.text(3.8,4.55,'órdenes USB\n"b 30", "pid 0"',ha='center',fontsize=8.3,color=GR)
flecha(ax,(4.6,3.35),(3.0,3.6),col=GR); ax.text(3.8,2.95,'telemetría "L,…"\na 50 Hz',ha='center',fontsize=8.3,color=GR)
flecha(ax,(3.0,1.5),(4.6,2.1)); ax.text(3.65,1.25,'joysticks',ha='center',fontsize=8.3,color=GR)
flecha(ax,(7.3,3.8),(8.7,4.35)); ax.text(7.95,4.35,'PWM, IN1, IN2',ha='center',fontsize=8.3,color=GR)
flecha(ax,(10.2,3.9),(10.2,3.3))
flecha(ax,(8.7,2.7),(7.3,2.7)); ax.text(8.0,2.8,'encoder A/B',ha='center',fontsize=8.3,color=GR)
flecha(ax,(7.3,2.0),(8.7,0.95)); ax.text(8.25,1.65,'500–2500 µs',ha='center',fontsize=8.3,color=GR)
ax.text(5.95,0.55,'LiPo 3S 11,1 V → interruptor XT60 → 12 V motores\nUBEC 5/6 V 3 A → servos y lógica · GND común',ha='center',fontsize=8.5,color=INK)
fig.savefig(OUT+'arquitectura.png',dpi=200,bbox_inches='tight'); plt.close()

# ---- bloques PID
fig,ax=plt.subplots(figsize=(11,3.6)); ax.set_xlim(0,11); ax.set_ylim(0,3.6); ax.axis('off')
caja(ax,0.1,1.7,1.5,0.9,'Objetivo final\n(dashboard/\nmando)')
caja(ax,2.0,1.7,1.4,0.9,'Rampa\n40 °/s')
ax.add_patch(plt.Circle((4.0,2.15),0.22,fc='white',ec=INK,lw=1.3)); ax.text(4.0,2.15,'Σ',ha='center',va='center')
caja(ax,4.6,1.5,2.3,1.3,'PID\nu = Kp·e + Ki·∫e − Kd·ω\nanti-windup · zona muerta\nPWM mín. F = 24',fc='#FFF4EC',ec=CC,fs=9)
caja(ax,7.3,1.7,1.2,0.9,'TB6612\n± PWM')
caja(ax,8.9,1.7,1.9,0.9,'Motor + reductora\n+ eslabón')
caja(ax,6.0,0.15,2.6,0.8,'Encoder x4 → ángulo\nθ = cuentas·360/CPR')
flecha(ax,(1.6,2.15),(2.0,2.15)); flecha(ax,(3.4,2.15),(3.78,2.15),'θref',off=(0,0.1))
flecha(ax,(4.22,2.15),(4.6,2.15),'e',off=(0,0.1)); flecha(ax,(6.9,2.15),(7.3,2.15),'u'); flecha(ax,(8.5,2.15),(8.9,2.15))
ax.plot([9.85,9.85,8.6],[1.7,0.55,0.55],color=INK,lw=1.3); flecha(ax,(6.0,0.55),(4.0,0.55)); ax.plot([4.0,4.0],[0.55,1.93],color=INK,lw=1.3)
flecha(ax,(4.0,1.75),(4.0,1.93)); ax.text(3.75,1.6,'−',fontsize=12); ax.text(3.7,2.35,'+',fontsize=11)
ax.text(5.0,0.62,'θ medido',fontsize=8.5,color=GR)
ax.text(5.75,3.05,'Lazo a 200 Hz (DT = 5 ms) en la ESP32, uno por articulación DC',ha='center',fontsize=9,color=GR)
fig.savefig(OUT+'bloques_pid.png',dpi=200,bbox_inches='tight'); plt.close()

# ---- IK
L1=121.99; L2=52.02+90; Z0=77+41.74
h=math.radians(38.68); c=math.radians(55.45)
P0=np.array([0,Z0]); P1=P0+L1*np.array([math.sin(h),math.cos(h)]); P2=P1+L2*np.array([math.sin(h+c),math.cos(h+c)])
fig,ax=plt.subplots(figsize=(7,5.6))
ax.plot([-40,330],[0,0],color=GR,lw=2)
ax.add_patch(plt.Rectangle((-35,0),70,Z0,fc='#e5e7eb',ec=GR))
ax.plot(*zip(P0,P1),color=CP,lw=7,solid_capstyle='round'); ax.plot(*zip(P1,P2),color=CC,lw=6,solid_capstyle='round')
for p in (P0,P1): ax.plot(*p,'o',color='white',mec=INK,ms=10,mew=2)
ax.plot(*P2,'*',color=INK,ms=14)
ax.plot([0,0],[Z0,Z0+150],'--',color=GR,lw=1); ax.plot([P1[0],P1[0]+ (P1-P0)[0]*0.7],[P1[1],P1[1]+(P1-P0)[1]*0.7],'--',color=GR,lw=1)
ax.add_patch(Arc(P0,80,80,theta1=90-math.degrees(h),theta2=90,color=CP,lw=1.5)); ax.text(P0[0]+8,P0[1]+48,'θh',color=CP,fontsize=12)
ax.add_patch(Arc(P1,70,70,theta1=90-math.degrees(h+c),theta2=90-math.degrees(h),color=CC,lw=1.5)); ax.text(P1[0]+30,P1[1]+18,'θc',color=CC,fontsize=12)
ax.text(*(P0+P1)/2+np.array([-115,-10]),'L1 = 122 mm\n(brazo)',fontsize=9,color=CP)
ax.text(*(P1+P2)/2+np.array([8,8]),'L2 = 52 + 90 = 142 mm\n(antebrazo + pinza)',fontsize=9,color=CC)
ax.text(-120,Z0/2,'hombro a\n119 mm\ndel suelo',fontsize=8.5,color=INK)
ax.text(P2[0]-30,P2[1]-28,'punta (r, z)',fontsize=9)
ax.annotate('',xy=(P2[0],25),xytext=(0,25),arrowprops=dict(arrowstyle='<->',color=GR)); ax.text(P2[0]/2+40,30,'r = √(X² + Y²)',ha='center',fontsize=9,color=GR); ax.plot([P2[0],P2[0]],[25,P2[1]],':',color=GR,lw=.8)
ax.set_aspect('equal'); ax.set_xlim(-130,340); ax.set_ylim(-10,330); ax.axis('off')
ax.set_title('Plano vertical del brazo (tras girar la base θb = atan2(Y, X)). Ángulos desde la vertical.',fontsize=9.5)
fig.savefig(OUT+'ik_plano.png',dpi=200,bbox_inches='tight'); plt.close()
print(P2)
