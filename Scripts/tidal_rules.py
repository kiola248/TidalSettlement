"""Road and entrance rules, all dimensions in cm."""
import math,random
def rect(x,y,w,d,a):
    u=(math.cos(a),math.sin(a));v=(-u[1],u[0])
    return [(x+sx*w/2*u[0]+sy*d/2*v[0],y+sx*w/2*u[1]+sy*d/2*v[1]) for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
def overlaps(a,b):
    for poly in (a,b):
        for i in range(4):
            p,q=poly[i],poly[(i+1)%4];ax=(p[1]-q[1],q[0]-p[0])
            pa=[x*ax[0]+y*ax[1] for x,y in a];pb=[x*ax[0]+y*ax[1] for x,y in b]
            if max(pa)<=min(pb)+.01 or max(pb)<=min(pa)+.01:return False
    return True
def stairs(rise,run,max_riser=18,min_tread=28):
    if rise<0 or run<=0:raise ValueError('Invalid entrance dimensions')
    count=max(1,math.ceil(rise/max_riser))
    if run/count<min_tread:raise ValueError('Entrance requires longer setback')
    return dict(count=count,riser=rise/count,tread=run/count,rise=rise,run=run)
def layout(samples,at_distance,width=520,sidewalk=110,seed=42,spacing=800,setback=400):
    if width<250 or sidewalk<80 or spacing<650 or setback<350:raise ValueError('Road or lot dimensions outside supported range')
    if len(samples)<2:raise ValueError('Road requires two distinct points')
    rng=random.Random(seed);road=[];houses=[];rejected=0
    for p,q in zip(samples,samples[1:]):
        dx,dy=q[0]-p[0],q[1]-p[1];length=math.hypot(dx,dy)
        if length<.1:raise ValueError('Road has degenerate segment')
        road.append(rect((p[0]+q[0])/2,(p[1]+q[1])/2,length+8,width+2*sidewalk,math.atan2(dy,dx)))
    end=samples[-1][3]
    s=500
    while s<end-500:
        p,t=at_distance(s);a=math.atan2(t[1],t[0]);v=(-math.sin(a),math.cos(a))
        slope=abs(t[2])/max(.01,math.hypot(t[0],t[1]))
        for side in (-1,1):
            w=rng.uniform(440,560);d=rng.uniform(460,580)
            rise=rng.choice((72,108,144));height=rng.choice((520,720,900))
            offset=width/2+sidewalk+setback+d/2
            x,y=p[0]+v[0]*side*offset,p[1]+v[1]*side*offset
            # Lot includes retaining-wall lip, plus the complete door access strip.
            footprint=rect(x,y,w+100,d+100,a)
            corridor_center=width/2+sidewalk+setback/2
            corridor=rect(p[0]+v[0]*side*corridor_center,p[1]+v[1]*side*corridor_center,180,setback-4,a)
            conflict=any(overlaps(footprint,r) for r in road)
            if not conflict:
                for b in houses:
                    if any(overlaps(aa,bb) for aa in (footprint,corridor) for bb in (b['footprint'],b['corridor'])):
                        conflict=True;break
            # Curving streets can cross the future access corridor.
            if not conflict:conflict=any(overlaps(corridor,r) for r in road)
            if slope>.22 or conflict:rejected+=1;continue
            plan=stairs(rise,setback-100)
            houses.append(dict(id=len(houses),x=x,y=y,z=p[2]+rise,road_z=p[2],anchor=p,angle=a,side=side,width=w,depth=d,height=height,stairs=plan,footprint=footprint,corridor=corridor,station=s))
        s+=spacing
    if not houses:raise ValueError('No valid building sites. Reduce curvature or extend road.')
    return dict(houses=houses,road=road,rejected=rejected)
