"""Deterministic road-frontage layout. Units: Unreal centimetres."""
import math, random
def rectangle(x,y,w,d,a):
    u=(math.cos(a),math.sin(a)); v=(-u[1],u[0])
    return [(x+sx*w/2*u[0]+sy*d/2*v[0],y+sx*w/2*u[1]+sy*d/2*v[1]) for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
def overlap(a,b):
    for poly in [a,b]:
        for i in range(4):
            dx=poly[(i+1)%4][0]-poly[i][0]; dy=poly[(i+1)%4][1]-poly[i][1]
            ax=(-dy,dx)
            aa=[p[0]*ax[0]+p[1]*ax[1] for p in a]; bb=[p[0]*ax[0]+p[1]*ax[1] for p in b]
            if max(aa)<=min(bb) or max(bb)<=min(aa): return False
    return True
def generate(cfg):
    rng=random.Random(cfg['seed']); points=cfg['road']; strips=[]; buildings=[]; rejected=0
    rw=cfg['road_width']; sidewalk=cfg['sidewalk']
    for p,q in zip(points,points[1:]):
        dx=q[0]-p[0];dy=q[1]-p[1];length=math.hypot(dx,dy);a=math.atan2(dy,dx)
        strips.append(rectangle((p[0]+q[0])/2,(p[1]+q[1])/2,length+160,rw+2*sidewalk,a))
    for seg,(p,q) in enumerate(zip(points,points[1:])):
        dx=q[0]-p[0];dy=q[1]-p[1];length=math.hypot(dx,dy);a=math.atan2(dy,dx)
        u=(dx/length,dy/length);v=(-u[1],u[0]);s=480
        while s<length-400:
            for side in [-1,1]:
                width=rng.uniform(420,580); depth=rng.uniform(440,600)
                offset=rw/2+sidewalk+depth/2+100
                x=p[0]+u[0]*s+v[0]*offset*side;y=p[1]+u[1]*s+v[1]*offset*side
                z=p[2]+(q[2]-p[2])*s/length
                poly=rectangle(x,y,width+cfg['gap'],depth+cfg['gap'],a)
                if any(overlap(poly,r) for r in strips) or any(overlap(poly,b['reserved']) for b in buildings):
                    rejected+=1;continue
                buildings.append(dict(id=len(buildings),x=x,y=y,z=z,width=width,depth=depth,height=rng.choice([520,720,900]),angle=a,side=side,reserved=poly,segment=seg))
            s+=740
    return dict(buildings=buildings,rejected=rejected,road_reserved=strips)
def validate(cfg,data):
    errors=[]; b=data['buildings']
    for i,a in enumerate(b):
        if any(overlap(a['reserved'],r) for r in data['road_reserved']): errors.append('road intrusion '+str(i))
        for c in b[i+1:]:
            if overlap(a['reserved'],c['reserved']):errors.append('building overlap')
    if not b:errors.append('empty layout')
    return errors
