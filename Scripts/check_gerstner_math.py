"""Independent finite-difference check of the Gerstner surface derivatives and XY fold budget."""
import math,random,os,json
from tidal_waves import WAVES

def evaluate(x,y,t,scale=1,speed=1,sharp=.65):
    scale=max(0,min(2,scale));sharp=min(max(0,min(.9,sharp)),.9/max(scale,.001))
    outside=[abs(x-1800)-6000,abs(y)-2500];off=max(0,*outside);cell=min(500,40+off*.18)
    grad=[0,0]
    if off>0 and cell<500:
        axis=0 if outside[0]>outside[1] else 1;grad[axis]=math.copysign(.18,(x-1800) if axis==0 else y)
    offset=[0.,0.,0.];tx=[1.,0.,0.];ty=[0.,1.,0.]
    for length,amplitude,angle,phase0 in WAVES:
        k=2*math.pi/length;angle=math.radians(angle);dx,dy=math.cos(angle),math.sin(angle)
        u=max(0,min(1,(cell-length/8)/(length/8)));weight=1-u*u*(3-2*u)
        gw=[-6*u*(1-u)/(length/8)*g for g in grad]
        amp=amplitude*scale*weight;qa=scale*sharp/(6*k)*weight
        ga=[amplitude*scale*g for g in gw];gq=[scale*sharp/(6*k)*g for g in gw]
        phase=k*(dx*x+dy*y)-math.sqrt(980*k)*t*max(0,min(3,speed))+phase0;sn,cs=math.sin(phase),math.cos(phase)
        for j,v in enumerate([qa*dx*cs,qa*dy*cs,amp*sn]):offset[j]+=v
        for j,v in enumerate([gq[0]*dx*cs-qa*k*dx*dx*sn,gq[0]*dy*cs-qa*k*dx*dy*sn,ga[0]*sn+amp*k*dx*cs]):tx[j]+=v
        for j,v in enumerate([gq[1]*dx*cs-qa*k*dx*dy*sn,gq[1]*dy*cs-qa*k*dy*dy*sn,ga[1]*sn+amp*k*dy*cs]):ty[j]+=v
    cross=[tx[1]*ty[2]-tx[2]*ty[1],tx[2]*ty[0]-tx[0]*ty[2],tx[0]*ty[1]-tx[1]*ty[0]];norm=math.sqrt(sum(v*v for v in cross));normal=[v/norm for v in cross]
    return [x+offset[0],y+offset[1],offset[2]],tx,ty,normal,tx[0]*ty[1]-tx[1]*ty[0]

def main():
    rng=random.Random(921);min_jac=1;max_error=0;max_height=0
    for i in range(5000):
        x,y,t=rng.uniform(-13000,16000),rng.uniform(-12000,12000),rng.uniform(0,120)
        scale=1 if i%2 else 2
        p,tx,ty,n,jac=evaluate(x,y,t,scale=scale);min_jac=min(min_jac,jac);max_height=max(max_height,abs(p[2]))
        if i<600:
            eps=.02
            xp=evaluate(x+eps,y,t,scale=scale)[0];xm=evaluate(x-eps,y,t,scale=scale)[0];yp=evaluate(x,y+eps,t,scale=scale)[0];ym=evaluate(x,y-eps,t,scale=scale)[0]
            for j in range(3):max_error=max(max_error,abs((xp[j]-xm[j])/(2*eps)-tx[j]),abs((yp[j]-ym[j])/(2*eps)-ty[j]))
    flat=evaluate(2100,-1000,3,scale=0);assert flat[0][2]==0 and flat[3]==[0,0,1]
    assert evaluate(2100,-1000,2,speed=0)[0]==evaluate(2100,-1000,20,speed=0)[0]
    assert max_error<.002 and min_jac>0
    report=dict(status='passed',samples=5000,finite_difference_samples=600,max_derivative_error=max_error,min_xy_jacobian=min_jac,max_sampled_vertical_offset_cm=max_height,default_height_bound_cm=sum(w[1] for w in WAVES),amplitude_zero_flat=True,speed_zero_freezes=True,waves=WAVES)
    path=os.path.join(os.path.dirname(os.path.dirname(__file__)),'Saved/WavesReview');os.makedirs(path,exist_ok=True)
    with open(os.path.join(path,'math_report.json'),'w') as f:json.dump(report,f,indent=2)
    print(json.dumps(report))
if __name__=='__main__':main()
